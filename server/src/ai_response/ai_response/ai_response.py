#!/usr/bin/env python3
"""ROS 2 text-only response bridge: OpenClaw Gateway -> ROS 2.
One source file. Requires rclpy, std_msgs, and Node.js with native WebSocket.
No additional pip/npm dependencies. Run with the same OS user as OpenClaw.
"""
import json
import os
import queue
import subprocess
import threading
from collections import OrderedDict

import rclpy
from rclpy.node import Node
from std_msgs.msg import String

# Embedded JavaScript uses the Node.js runtime already used by OpenClaw.
# Only the Gateway event stream crosses the local subprocess pipe.
GATEWAY_LISTENER = r'''
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const crypto = require('node:crypto');
const [url, sessionKey] = process.argv.slice(1);
const emit = (type, data) => console.log(JSON.stringify({type, ...data}));
if (typeof WebSocket !== 'function') {
  emit('fatal', {message: 'Node.js native WebSocket unavailable (need Node.js 22+).'});
  process.exit(1);
}
const target = new URL(url);
if (target.protocol !== 'ws:' || !['127.0.0.1', 'localhost', '[::1]'].includes(target.hostname)) {
  emit('fatal', {message: 'Only local loopback Gateway is allowed.'}); process.exit(1);
}
const home = os.homedir();
const configPath = process.env.OPENCLAW_CONFIG_PATH || path.join(
  process.env.OPENCLAW_STATE_DIR || path.join(home, '.openclaw'), 'openclaw.json');
let authConfig = {};
try { authConfig = JSON.parse(fs.readFileSync(configPath, 'utf8')).gateway?.auth || {}; } catch {}
const token = process.env.OPENCLAW_GATEWAY_TOKEN ||
  (typeof authConfig.token === 'string' ? authConfig.token : '');
const password = process.env.OPENCLAW_GATEWAY_PASSWORD ||
  (typeof authConfig.password === 'string' ? authConfig.password : '');
const isPassword = authConfig.mode === 'password' || (!token && !!password);
const auth = isPassword ? (password ? {password} : {}) : (token ? {token} : {});
// Separate, persistent device identity. Never read or copy another client's private key.
const dir = path.join(home, '.ros');
fs.mkdirSync(dir, {recursive: true, mode: 0o700});
// Reuse the previous bridge identity if it already exists.
const previousIdentity = path.join(dir, 'ai_manager_device.json');
const identityPath = fs.existsSync(previousIdentity) ? previousIdentity : path.join(dir, 'ai_response_device.json');
let privateKey;
try { privateKey = JSON.parse(fs.readFileSync(identityPath, 'utf8')).privateKey; }
catch (e) {
  if (e.code !== 'ENOENT') throw e;
  privateKey = crypto.generateKeyPairSync('ed25519').privateKey.export({type:'pkcs8',format:'pem'});
  fs.writeFileSync(identityPath, JSON.stringify({privateKey}), {mode:0o600, flag:'wx'});
}
const publicDer = crypto.createPublicKey(privateKey).export({type:'spki',format:'der'});
const publicRaw = publicDer.subarray(-32);
const deviceId = crypto.createHash('sha256').update(publicRaw).digest('hex');
const scopes = ['operator.read'];
let delay = 1000;
function connect() {
  const ws = new WebSocket(url);
  const connectId = crypto.randomUUID();
  const subscribeId = crypto.randomUUID();
  let ready = false, closed = false;
  const timer = setTimeout(() => ws.close(), 35000);
  ws.addEventListener('message', ({data}) => {
    let f; try { f = JSON.parse(data); } catch { return; }
    if (f.type === 'event' && f.event === 'connect.challenge') {
      const {nonce, ts} = f.payload || {};
      if (typeof nonce !== 'string' || !Number.isInteger(ts)) { ws.close(); return; }
      const client = {id:'cli', version:'ai-response-1.0', platform:process.platform, mode:'cli'};
      const proof = ['v3',deviceId,client.id,client.mode,'operator',scopes.join(','),
        String(ts),auth.token || '',nonce,client.platform,''].join('|');
      const signature = crypto.sign(null, Buffer.from(proof), privateKey).toString('base64url');
      ws.send(JSON.stringify({type:'req',id:connectId,method:'connect',params:{
        minProtocol:4,maxProtocol:4,client,role:'operator',scopes,auth,
        device:{id:deviceId,publicKey:publicRaw.toString('base64url'),signature,signedAt:ts,nonce}
      }}));
    } else if (f.type === 'res' && f.id === connectId) {
      clearTimeout(timer);
      if (!f.ok) {
        const reason = JSON.stringify(f.error || {});
        emit('fatal',{message:'Gateway authentication failed: '+reason+'. Check local credentials/device pairing.'});
        process.exit(2);
      }
      const granted = f.payload?.auth?.scopes || [];
      if (!granted.includes('operator.read') && !granted.includes('operator.admin')) {
        emit('fatal',{message:'Gateway did not grant operator.read.'}); process.exit(2);
      }
      ready = true; delay = 1000;
      emit('connected',{});
      // Explicit session subscription when the running Gateway supports it.
      if (f.payload?.features?.methods?.includes('sessions.messages.subscribe')) {
        ws.send(JSON.stringify({type:'req',id:subscribeId,method:'sessions.messages.subscribe',params:{sessionKey}}));
      }
    } else if (f.type === 'res' && f.id === subscribeId && !f.ok) {
      emit('warning',{message:'Session subscription rejected; checking broad chat events.'});
    } else if (ready && f.type === 'event' && f.event === 'chat' && f.payload?.sessionKey === sessionKey) {
      emit('chat',{payload:f.payload});
    }
  });
  ws.addEventListener('error', () => emit('warning',{message:'Gateway WebSocket error.'}));
  ws.addEventListener('close', () => {
    if (closed) return; closed = true; clearTimeout(timer);
    emit('disconnected',{}); setTimeout(connect,delay); delay = Math.min(delay*2,15000);
  });
}
connect();
'''


class AIResponse(Node):
    def __init__(self):
        super().__init__('ai_response')
        self.declare_parameter('gateway_url', 'ws://127.0.0.1:18789')
        self.declare_parameter('session_key', 'agent:main:main')
        self.declare_parameter('robot_id', 'robot_01')
        self.url = self.get_parameter('gateway_url').value
        self.session_key = self.get_parameter('session_key').value
        self.robot_id = self.get_parameter('robot_id').value
        self.text_topic = f'/{self.robot_id}/ai/text'
        self.text_publisher = self.create_publisher(String, self.text_topic, 10)
        self.events = queue.Queue()
        self.finished = OrderedDict()
        self.process = None
        self.reader = None
        self.create_timer(0.02, self.process_events)
        try:
            self.process = subprocess.Popen(
                ['node', '-e', GATEWAY_LISTENER, self.url, self.session_key],
                stdout=subprocess.PIPE, text=True, bufsize=1,
                encoding='utf-8', errors='replace', env=os.environ.copy())
            self.reader = threading.Thread(target=self.read_events, daemon=True)
            self.reader.start()
        except OSError as exc:
            self.get_logger().error(f'Cannot start Node.js: {exc}')
        self.get_logger().info(f'Listening for final responses: {self.session_key}')

    def read_events(self):
        for line in self.process.stdout:
            try:
                self.events.put(json.loads(line))
            except json.JSONDecodeError:
                continue
        self.events.put({'type': 'exited'})

    def process_events(self):
        for _ in range(100):
            try:
                event = self.events.get_nowait()
            except queue.Empty:
                return
            kind = event.get('type')
            if kind == 'chat':
                self.handle_chat(event['payload'])
            elif kind == 'connected':
                self.get_logger().info('OpenClaw Gateway connected.')
            elif kind == 'disconnected':
                self.get_logger().warning('Gateway disconnected; reconnecting.')
            elif kind == 'fatal':
                self.get_logger().error(event['message'])
            elif kind == 'warning':
                self.get_logger().warning(event['message'])
            elif kind == 'exited':
                self.get_logger().warning('Gateway listener exited. Check the logs.')

    @staticmethod
    def extract_text(message):
        if not isinstance(message, dict) or message.get('role', 'assistant') != 'assistant':
            return ''
        content = message.get('content', '')
        if isinstance(content, str):
            return content
        if isinstance(content, list):
            return '\n'.join(block['text'] for block in content
                             if isinstance(block, dict) and block.get('type') == 'text'
                             and isinstance(block.get('text'), str))
        return ''

    def handle_chat(self, payload):
        if payload.get('sessionKey') != self.session_key:
            return
        state = payload.get('state')
        run_id = payload.get('runId')
        if not isinstance(run_id, str) or not run_id or run_id in self.finished:
            return
        if state not in ('final', 'error', 'aborted'):
            return  # Never send partial/delta output.
        self.finished[run_id] = None
        if len(self.finished) > 1024:
            self.finished.popitem(last=False)
        if state != 'final':
            self.get_logger().warning(f'AI run ended with state: {state}')
            return
        text = self.extract_text(payload.get('message')).strip()
        if not text:
            self.get_logger().warning('Final event has no assistant text; nothing published.')
            return
        msg = String()
        msg.data = text
        self.text_publisher.publish(msg)
        self.get_logger().info(f'Published AI text -> {self.text_topic}')

    def stop(self):
        if self.process is not None and self.process.poll() is None:
            self.process.terminate()
            try:
                self.process.wait(timeout=3)
            except subprocess.TimeoutExpired:
                self.process.kill()
                self.process.wait()
        if self.reader is not None:
            self.reader.join(timeout=1)


def main(args=None):
    rclpy.init(args=args)
    node = AIResponse()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.stop()
        node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()


if __name__ == '__main__':
    main()
