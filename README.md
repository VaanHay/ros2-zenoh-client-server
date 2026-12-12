# ROS 2 Zenoh Client–Server Communication System

## 1. Project Information

- **Program:** TEEP Internship Program 2026
- **Institution:** National Sun Yat-sen University (NSYSU), Taiwan
- **Developer:** Doan Van Hay

## 2. Project Overview

An integrated client–server communication framework developed using ROS 2 and Zenoh for robotic applications.

The system supports bidirectional multimodal data exchange, remote monitoring, and AI agent integration between distributed devices.

This project was developed during the TEEP Internship Program 2026 at National Sun Yat-sen University (NSYSU), Taiwan.

## 3. Main Features

- Bidirectional text communication
- Image transmission
- Video streaming
- Multilingual speech recognition
- Voice-based interaction
- Client and server graphical user interfaces
- Connection status and latency monitoring
- AI agent integration

## 4. Technologies

| Technology       | Purpose                         |
|------------------|---------------------------------|
| **Ubuntu 22.04** | Operating system                |
| **ROS 2 Humble** | Robotics middleware             |
| **Zenoh**        | Distributed communication       |
| **Python**       | Software development            |
| **PyQt5**        | Graphical user interface        |
| **OpenCV**       | Image and video processing      |
| **OpenClaw**     | AI agent framework              |
| **Ollama**       | Local AI model execution        |

## 5. Repository Structure

```text
ros2-zenoh-client-server/
├── client/
│   ├── src/
│   ├── UI/
│   ├── launch/
│   ├── images/
│   ├── README_CLIENT.txt
│   └── requirements_backup.txt
│
├── server/
│   ├── src/
│   ├── UI/
│   ├── launch/
│   ├── README_SERVER.txt
│   ├── start_router.sh
│   └── test_tui.py
│
├── .gitignore
└── README.md
```

- `client/`: Client-side communication, data transmission, voice interaction, and graphical user interface.
- `server/`: Server-side communication, data reception, AI agent integration, and graphical user interface.
- `.gitignore`: Shared Git exclusion rules for both workspaces.
- `README.md`: General project documentation.

## 6. Quick Start — Run the System

Use this section if both machines are already installed and configured. For a new machine, complete Sections 7–9 before running these commands.

### Handover configuration (2026-12-12)

| Setting | Server (PC) | Client (Jetson) |
|---|---|---|
| Hostname | `being2` | `being2jetson` |
| Tailscale IPv4 | `100.70.7.100` | `100.93.59.82` |
| Workspace | `~/nvidia_communication_ros2_server` | `~/ros2-zenoh-client-server/client` |
| `ROS_DOMAIN_ID` | `73` | `99` |
| `ROS_LOCALHOST_ONLY` | `1` | `0` |
| Zenoh connection endpoint | `tcp/127.0.0.1:7447` | `tcp/100.70.7.100:7447` |

The server endpoint above is the intended local-router configuration; verify the installed source as described in Section 7.3. The IP addresses are the handover reference, not permanent defaults for every installation. Both devices use the new authorized lab tailnet. The commands in Section 6 use the existing handover workspace paths. For a fresh repository installation (Section 8), use `~/ros2-zenoh-client-server/server` instead of `~/nvidia_communication_ros2_server` on the server.

**Startup order:** Server AI services → Server backend → Server GUI → Client backend → Client GUI.

### 6.1. Run the Server

**Server — Terminal 1 (backend)**

```bash
cd ~/nvidia_communication_ros2_server
source /opt/ros/humble/setup.bash
source install/setup.bash
export ROS_DOMAIN_ID=73
export ROS_LOCALHOST_ONLY=1

sudo systemctl start ollama
systemctl --user start openclaw-gateway.service
ros2 launch launch/server.launch.py
```

The launch file starts the Zenoh Router (TCP port 7447), text/image/video receivers, OpenClaw TUI, AI request/response nodes and the AI text sender. Do not run `start_router.sh` or launch the same backend again.

**Server — Terminal 2 (GUI)**

```bash
cd ~/nvidia_communication_ros2_server
source /opt/ros/humble/setup.bash
source install/setup.bash
export ROS_DOMAIN_ID=73
export ROS_LOCALHOST_ONLY=1
python3 UI/main.py
```

The GUI displays incoming text, images, video and receiver status.

### 6.2. Run the Client

**Client — Terminal 1 (backend)**

```bash
cd ~/ros2-zenoh-client-server/client
source /opt/ros/humble/setup.bash
source install/setup.bash
export ROS_DOMAIN_ID=99
export ROS_LOCALHOST_ONLY=0
ros2 launch launch/client.launch.py
```

The launch file starts the text, image, video and speech recognition nodes, plus the AI response receiver.

**Client — Terminal 2 (GUI)**

```bash
cd ~/ros2-zenoh-client-server/client
source /opt/ros/humble/setup.bash
source install/setup.bash
export ROS_DOMAIN_ID=99
export ROS_LOCALHOST_ONLY=0
python3 UI/main.py
```

Use the GUI to send text/images, control video and voice, and read AI responses. Keep both terminals open on each machine. The GUI does not start the backend.

> Start each backend only once. To stop the system, close the client GUI and press `Ctrl+C` in its backend terminal, then do the same on the server. Close any remaining OpenClaw TUI window. AI services may remain running.

## 7. Network Configuration (Tailscale / LAN)

ROS 2 handles communication within each machine. Zenoh transfers data between machines over TCP. Only the client needs the server's reachable network IP; server-side nodes can use the local router at `127.0.0.1`.

### 7.1. Connect the machines using Tailscale (recommended for remote access)

On **both** machines:

```bash
curl -fsSL https://tailscale.com/install.sh | sh
sudo tailscale up
tailscale status
```

Open the authentication URL shown in the terminal and sign in. Both devices must be in the same authorized tailnet or explicitly shared with the appropriate access permissions. If moving to a different account, sign out with `sudo tailscale logout` (only if authorized to change that machine and not relying on its Tailscale connection for remote access), then run `sudo tailscale up` again and authenticate with the new authorized lab account. No account credentials are required in this README.

On the **server**, get its Tailscale IPv4 address:

```bash
tailscale ip -4
```

Handover server IP: `100.70.7.100`. The client endpoint is `tcp/100.70.7.100:7447`. The Jetson client IP is `100.93.59.82`; do not use the Jetson IP as the router endpoint. If the account, tailnet or server changes again, obtain the current server IP before editing the client.

On the **client**, test the connection (replace the handover IP if it changes):

```bash
SERVER_IP=100.70.7.100
tailscale ping "$SERVER_IP"
```

Use the actual server IP, not the client's IP. When using a different server or tailnet, obtain the address again.

### 7.2. Alternative: Local Area Network (LAN)

Connect both machines to the same LAN. On the server, run `hostname -I` and identify its LAN IPv4 address (not a Docker or Tailscale address). On the client, use that address in `tcp/SERVER_IP:7447`. Tailscale is not required for LAN operation.

### 7.3. Configure Zenoh endpoints

| Component | Required value |
|---|---|
| Client sender/receiver nodes and GUI | `tcp/100.70.7.100:7447` (replace with current server IP if changed) |
| Server text/image/video receivers and AI text sender | `tcp/127.0.0.1:7447` |
| Server GUI (`ROUTER_HOST`) | `127.0.0.1` |
| Server router listen address | `tcp/0.0.0.0:7447` |

**Client:** Find all existing endpoints before editing:

```bash
cd ~/ros2-zenoh-client-server/client
grep -rnI --include='*.py' '7447' src/ UI/ launch/
```

For the handover deployment, set all active client connection endpoints to `tcp/100.70.7.100:7447`. Update the endpoint defaults in the following files under `src/` (use the search results for their full paths):

| File | Setting / purpose |
|---|---|
| `text_sender_node.py` | `DEFAULT_ENDPOINT` — text and speech transcript |
| `image_sender_node.py` | `endpoint` — image transmission |
| `video_sender_node.py` | `endpoint` — video streaming |
| `client_receive_text.py` | `endpoint` — AI response reception |
| `UI/main.py` | `DEFAULT_ENDPOINT` — GUI connection test |

If present and used, also update the endpoints in `voice_image_sender_node.py`, `voice_text_sender_node.py`, `voice_video_sender_node.py`, and any launch overrides found by `grep`. The standard client launch does not start these optional voice sender nodes.

**Server (existing Being2 workspace; use the new clone path if applicable):**

```bash
cd ~/nvidia_communication_ros2_server
grep -rnI --include='*.py' '7447' src/ UI/ launch/
```

Set `endpoint` (or `DEFAULT_ENDPOINT`) in `text_receiver_node.py`, `image_receiver_node.py`, `video_receiver_node.py`, and `server_send_text.py` to `tcp/127.0.0.1:7447`. Set `ROUTER_HOST = "127.0.0.1"` in `server/UI/main.py` (relative to the repository root). Keep `ROUTER_PORT = 7447` and the router's listen address unchanged.

> Check for stale network IP defaults, including the previous server address `100.102.129.71`. Editing only the IP displayed in the client GUI does not reconfigure the running sender/receiver nodes. Update the actual node configuration, rebuild and restart. Restrict TCP 7447 to trusted LAN or authorized Tailscale devices; do not expose it to the public Internet.

### 7.4. ROS 2 domain configuration

| Variable | Client | Server |
|---|---|---|
| `ROS_DOMAIN_ID` | `99` | `73` |
| `ROS_LOCALHOST_ONLY` | `0` | `1` |

The GUI, backend and diagnostic terminals on the same machine must use matching values. The server's AI Gateway must also use the server values if it executes ROS 2 commands. Client and server do not need the same domain ID because Zenoh provides the remote connection.

Jetson keeps domain `99` and `ROS_LOCALHOST_ONLY=0` to match its existing robot ROS graph and allow DDS discovery on its network. Being2 keeps domain `73` and `ROS_LOCALHOST_ONLY=1`. Do not change unrelated robot nodes just to match the communication system. Confirm the environment on each machine with `printenv ROS_DOMAIN_ID ROS_LOCALHOST_ONLY`. Changing the Tailscale account does not require changing either ROS domain.

### 7.5. Test network access

After starting the server backend (Section 6.1), run:

```bash
# Server: check that the router is listening
ss -ltnp | grep ':7447'
```

```bash
# Client: use the current server IP (handover value below)
SERVER_IP=100.70.7.100
nc -vz -w 3 "$SERVER_IP" 7447
```

Install `netcat-openbsd` if `nc` is missing. TCP success confirms that the port is reachable, not that data is being exchanged. Verify actual ROS 2 messages and ACKs in Section 11.

## 8. Installation on New Machines

### 8.1. Requirements and common setup (both machines)

Reference environment: Ubuntu 22.04, ROS 2 Humble, system Python 3.10, Zenoh 1.10.1 and a graphical desktop. A camera and microphone are required for the corresponding client features. AI services are installed on the server only.

Install [ROS 2 Humble](https://docs.ros.org/en/humble/Installation/Ubuntu-Install-Debs.html) first if it is not already available. Other OS, Python and hardware architectures may need dependency adjustments.

Run on each new machine:

```bash
sudo apt update
sudo apt install -y git curl gnupg netcat-openbsd \
    python3-pip python3-colcon-common-extensions python3-rosdep \
    python3-pyqt5 python3-pyqt5.qtsvg python3-opencv python3-numpy
python3 -m pip install --user "numpy<2" eclipse-zenoh==1.10.1

cd ~
git clone https://github.com/VaanHay/ros2-zenoh-client-server.git
source /opt/ros/humble/setup.bash
```

Run `sudo rosdep init` once if rosdep has not been initialized, then run `rosdep update`. Use the system Python environment rather than an unrelated virtual environment.

### 8.2. Install the Server

Install server-specific dependencies:

```bash
sudo apt install -y python3-pyqt5.qtwebchannel \
    python3-pyqt5.qtwebengine gnome-terminal x11-utils
```

Install the Zenoh Router:

```bash
sudo mkdir -p /etc/apt/keyrings
curl -fsSL https://download.eclipse.org/zenoh/debian-repo/zenoh-public-key \
    | sudo gpg --dearmor --yes -o /etc/apt/keyrings/zenoh-public-key.gpg
echo 'deb [signed-by=/etc/apt/keyrings/zenoh-public-key.gpg] https://download.eclipse.org/zenoh/debian-repo/ /' \
    | sudo tee /etc/apt/sources.list.d/zenoh.list
sudo apt update
sudo apt install -y zenohd=1.10.1
zenohd --version
```

Configure server endpoints (Section 7.3). In `image_receiver_node.py`, set the default `save_dir` to:

```python
str(Path.home() / 'ros2-zenoh-client-server' / 'server' / 'received_images')
```

Build and verify:

```bash
cd ~/ros2-zenoh-client-server/server
mkdir -p received_images
source /opt/ros/humble/setup.bash
rosdep install --from-paths src --ignore-src -r -y
colcon build --symlink-install
source install/setup.bash
python3 -c "import zenoh, cv2, numpy, PyQt5; print('Dependencies OK')"
```

Complete the AI setup in Section 9 for the full server launch. The server GUI's embedded browser feature may additionally require a compatible browser and X11 session.

### 8.3. Install the Client

```bash
sudo apt install -y python3-pyaudio libportaudio2 v4l-utils
python3 -m pip install --user \
    SpeechRecognition==3.17.0 onnxruntime==1.23.2 \
    huggingface_hub==2.4.0 transformers==5.20.2
```

Configure client endpoints (Section 7.3). In `image_sender_node.py`, set the default `image_dir` to:

```python
str(Path.home() / 'ros2-zenoh-client-server' / 'client' / 'images')
```

Check available camera devices:

```bash
v4l2-ctl --list-devices
```

In `video_sender_node.py`, update the `camera` parameter to the correct OpenCV camera index (the reference code uses `4`; other machines may use `0` or another index). Verify the microphone in the system audio settings. Voice recognition needs Internet access for Google speech recognition and may download a Smart Turn model on first use.

Build and verify:

```bash
cd ~/ros2-zenoh-client-server/client
mkdir -p images
source /opt/ros/humble/setup.bash
rosdep install --from-paths src --ignore-src -r -y
colcon build --symlink-install
source install/setup.bash
python3 -c "import zenoh, cv2, numpy, PyQt5, pyaudio, speech_recognition, onnxruntime, huggingface_hub, transformers; print('Dependencies OK')"
```

### 8.4. Checklist when moving to another machine

| Check | Client | Server |
|---|---|---|
| Install dependencies and build workspace | Yes | Yes |
| Tailscale account / network access | Yes | Yes |
| Zenoh IP | New server IP | Local loopback |
| GUI connection IP | New server IP | Local loopback |
| ROS 2 environment | Domain `99`, localhost-only `0` | Domain `73`, localhost-only `1` |
| Image directory | `images/` | `received_images/` |
| Camera and microphone | Verify | Not required for receiving |
| AI model, Gateway and authentication | Not required | Verify |

Search for old workspace paths and endpoints (`grep -rnI` in `src/`, `UI/`, `launch/`); adjust them if needed. Do not change topic names or Zenoh keys unless the matching publishers and subscribers are also updated. After changing source or launch configuration, stop the old processes, rebuild the affected workspace and restart the backend and GUI.

The dependency versions above are from the reference environment. If a pinned version cannot be installed on a new architecture, resolve compatibility before starting the system; do not assume an arbitrary replacement is equivalent.

## 9. AI Agent Setup (Server Only)

The standard server launch starts the AI integration nodes. Complete this section for the full system. Running without AI requires adapting the server launch; the current launch file does not provide a disable-AI argument.

### 9.1. Install Ollama and OpenClaw

Install Node.js 24 and npm using [the official instructions](https://nodejs.org/). Reference OpenClaw version: `2026.11.7`.

```bash
node --version
npm --version
curl -fsSL https://ollama.com/install.sh | sh
sudo systemctl enable --now ollama
ollama pull gemma4:12b-it-q4_K_M
ollama list
npm install -g openclaw@2026.11.7
openclaw onboard
```

During onboarding, select Ollama, choose an installed model, configure the local Gateway with authentication and install its user service. Choose a smaller compatible model if server resources are limited.

| Setting | Reference value |
|---|---|
| Ollama API | `http://127.0.0.1:11434` |
| Default model | `gemma4:12b-it-q4_K_M` |
| Gateway / Dashboard | `127.0.0.1:18789` |
| Gateway WebSocket | `ws://127.0.0.1:18789` |
| Agent / session | `main` / `agent:main:main` |

```bash
openclaw models list --provider ollama
openclaw models set ollama/gemma4:12b-it-q4_K_M
openclaw models status
openclaw gateway status
```

Keep the Gateway local and authenticated. Never commit authentication tokens or passwords. Check that `server/src/ai_request_node/ai_request_node/request_node.py` and `server/src/ai_response/ai_response/ai_response.py` use the correct session, Gateway address and authentication mechanism for the installed version.

<details>
<summary>9.2. Advanced: allow the OpenClaw Gateway to access the server ROS 2 environment</summary>

Create `~/.local/bin/openclaw-gateway-with-ros.sh` after building the server workspace. The script below uses the existing Being2 workspace; change the path to `$HOME/ros2-zenoh-client-server/server/install/setup.bash` for a fresh clone. Do not replace a working Gateway configuration unnecessarily:

```bash
mkdir -p ~/.local/bin
nano ~/.local/bin/openclaw-gateway-with-ros.sh
```

Script content:

```bash
#!/usr/bin/env bash
set -e
source /opt/ros/humble/setup.bash
source "$HOME/nvidia_communication_ros2_server/install/setup.bash"
export ROS_DOMAIN_ID=73
export ROS_LOCALHOST_ONLY=1
exec openclaw gateway --port 18789
```

Make the script executable and edit the Gateway service:

```bash
chmod +x ~/.local/bin/openclaw-gateway-with-ros.sh
systemctl --user edit openclaw-gateway.service
```

Add this override (preserve any required authentication settings and environment from onboarding):

```ini
[Service]
ExecStart=
ExecStart=%h/.local/bin/openclaw-gateway-with-ros.sh
```

Ensure the service PATH includes the real Node.js and OpenClaw executable directories, especially when using NVM. Use `command -v node` and `command -v openclaw` to locate them. Match the ROS domain and workspace path to the server configuration.

```bash
systemctl --user daemon-reload
systemctl --user enable openclaw-gateway.service
systemctl --user restart openclaw-gateway.service
openclaw gateway status
```

Only grant required ROS 2 tool permissions. Test with read-only commands such as `ros2 topic list` before allowing robot control.

</details>

### 9.3. Verify AI services

```bash
systemctl is-active ollama
curl http://127.0.0.1:11434/api/tags
openclaw gateway status
openclaw dashboard
```

Send a test message in the dashboard first. Then test the ROS 2/Zenoh response path in Section 11. A working dashboard alone does not verify the bridge.

## 10. ROS 2 Topics and Data Flow

### 10.1. System architecture

```text
JETSON CLIENT (ROS 2 domain 99)          BEING2 SERVER (ROS 2 domain 73)
GUI / Camera / Microphone               GUI / AI Agent
          |                                    ^  |
     Local ROS 2                           Local ROS 2
          |                                    ^  |
 Sender / AI Receiver <-- Zenoh TCP --> Router / Receivers / AI Sender
                           port 7447
```

For this application, ROS 2 topics connect nodes on each side; the Jetson also permits DDS network discovery (`ROS_LOCALHOST_ONLY=0`). Zenoh keys are the remote transport channels between the client and server. A ROS 2 topic with the same name on both machines does not automatically exchange messages across the network.

### 10.2. Client topics

| ROS 2 topic | Message type | Publisher → Subscriber / purpose |
|---|---|---|
| `/robot_01/request` | `std_msgs/msg/String` | Client GUI or external ROS node → text/image/video/voice nodes; JSON commands |
| `/robot_01/text/send` | `std_msgs/msg/String` | Speech recognition → text sender and GUI; plain transcript, automatically transmitted |
| `/robot_01/text/response` | `std_msgs/msg/String` | Text sender → GUI; JSON acknowledgement and RTT |
| `/robot_01/image/ack` | `std_msgs/msg/String` | Image sender → GUI; JSON acknowledgement and RTT |
| `/robot_01/ai/text/received` | `std_msgs/msg/String` | AI response receiver → GUI or external node; returned AI text |
| `/robot_01/voice/audio_level` | `std_msgs/msg/Float32` | Speech node → GUI; local microphone level |
| `/robot_01/camera/local/compressed` | `sensor_msgs/msg/CompressedImage` | Video sender → GUI; local JPEG preview |
| `/robot_01/camera/image/compressed` | `sensor_msgs/msg/CompressedImage` | External image publisher → image sender, only when configured in `topic` mode |

The default image sender uses `file` mode. The video sender uses a local camera by default; its optional `input_topic` parameter allows an external compressed-image stream.

### 10.3. Server topics

| ROS 2 topic | Message type | Publisher → Subscriber / purpose |
|---|---|---|
| `/robot_01/text/received` | `std_msgs/msg/String` | Text receiver → GUI and AI request node; incoming plain text |
| `/robot_01/camera/image/compressed` | `sensor_msgs/msg/CompressedImage` | Image receiver → GUI or robot application; received image |
| `/robot_01/camera/video/compressed` | `sensor_msgs/msg/CompressedImage` | Video receiver → GUI or robot application; live JPEG frames |
| `/robot_01/ai/text` | `std_msgs/msg/String` | AI response node → server AI text sender; AI output for the client |

Compressed-image publishers use best-effort QoS. Configure external subscribers accordingly.

### 10.4. Zenoh keys (between machines)

| Zenoh key | Direction | Data |
|---|---|---|
| `nvidia/nodes/server/inbox/text` | Client → Server | Text request (JSON) |
| `nvidia/nodes/client/inbox/response` | Server → Client | Text acknowledgement (JSON) |
| `nvidia/nodes/server/inbox/image` | Client → Server | Image metadata and binary image |
| `nvidia/nodes/client/inbox/image_ack` | Server → Client | Image acknowledgement (JSON) |
| `nvidia/robot_01/ros2_native/video/jpeg` | Client → Server | JPEG video frames with header |
| `nvidia/nodes/client/inbox/ai_text` | Server → Client | AI-generated UTF-8 text |

### 10.5. Control commands (Client)

Publish JSON as `std_msgs/msg/String` to `/robot_01/request`:

| JSON payload | Action |
|---|---|
| `{"command":"SEND_TEXT","text":"Hello Server"}` | Send a text message |
| `{"command":"SEND_IMAGE"}` | Send the selected/configured image (newest file in default file mode) |
| `{"command":"VIDEO_ON"}` | Start video streaming |
| `{"command":"VIDEO_OFF"}` | Stop video streaming |
| `{"command":"VOICE_ON","language":"en"}` | Start speech recognition |
| `{"command":"VOICE_OFF"}` | Stop speech recognition |
| `{"command":"VOICE_LANGUAGE","language":"vi"}` | Change language while voice is off |

Voice language values: `vi` (Vietnamese), `en` (English), `tw` (Traditional Chinese, Taiwan). The video sender in the reference code starts with streaming enabled; use `VIDEO_OFF` to stop it.

For example, send text without the GUI from a correctly sourced client terminal while the backend is running:

```bash
ros2 topic pub --once /robot_01/request std_msgs/msg/String \
  "{data: '{\"command\":\"SEND_TEXT\",\"text\":\"Hello Server\"}'}"
```

### 10.6. How data travels

| Function | Data flow |
|---|---|
| Text | Client GUI → `/robot_01/request` → text sender → Zenoh → server text receiver → `/robot_01/text/received` → server GUI |
| Text ACK | Server text receiver → Zenoh → client text sender → `/robot_01/text/response` → client GUI |
| Image | `SEND_IMAGE` → client image sender → Zenoh → server image receiver → saved file and image topic; ACK returns to `/robot_01/image/ack` |
| Video | Client camera or configured ROS input → video sender → Zenoh → server video receiver → `/robot_01/camera/video/compressed` → server GUI |
| Voice | Microphone → speech recognition → `/robot_01/text/send` → text sender → same text transport path |
| AI | Server `/robot_01/text/received` → AI request node → OpenClaw/Ollama → AI response node → `/robot_01/ai/text` → Zenoh → client `/robot_01/ai/text/received` |

A text ACK confirms receipt of a text request; it is not the AI-generated reply. Voice transcripts are already sent automatically by the text sender; do not publish the same transcript again from the GUI.

## 11. System Verification

Start both backends and GUIs using Section 6. In each diagnostic terminal, source the corresponding workspace and set the same ROS environment as its backend: Jetson `99/0`, Being2 `73/1` (domain/localhost-only). If switching ROS domains in an existing terminal, stop any stale ROS 2 CLI daemon if necessary with `ros2 daemon stop`, then check the graph again.

```bash
ros2 node list
ros2 topic list
```

| Function | Test | Expected result |
|---|---|---|
| Network | Client GUI connection test and `nc` (Section 7.5) | Server router reachable |
| Text | Send `Hello Server` from client | Server displays text; client receives ACK/RTT |
| Image | Put a JPG/PNG into configured client image folder and send | Server displays/saves image; client receives ACK |
| Video | Start streaming with camera connected | Server displays live frames |
| Voice | Select language and start listening | Transcript appears and is transmitted |
| AI | Send a simple question | AI response arrives on client AI topic |

**Useful monitoring commands — Client:**

```bash
ros2 topic echo /robot_01/text/response
ros2 topic echo /robot_01/image/ack
ros2 topic echo /robot_01/ai/text/received
```

**Useful monitoring commands — Server:**

```bash
ros2 topic echo /robot_01/text/received
ros2 topic hz /robot_01/camera/video/compressed
ros2 topic echo /robot_01/ai/text
ls -lh ~/nvidia_communication_ros2_server/received_images/  # or the configured save_dir
```

Run each monitoring command in its own terminal or stop it with `Ctrl+C` before running another. Use `ros2 topic info -v TOPIC_NAME` (replace `TOPIC_NAME`) to inspect publishers, subscribers and QoS. The reference LAN tests reported text RTT of 2–3 ms and 640 × 480 video at approximately 30 FPS; performance depends on the network and hardware.

## 12. Troubleshooting

| Problem | What to check |
|---|---|
| Client cannot connect | Actual server IP, tailnet access, firewall and TCP port 7447 |
| Client GUI connected but server GUI disconnected | Old `ROUTER_HOST` in server GUI; use loopback and restart GUI |
| TCP connected but no data | Actual endpoints in all sender/receiver nodes, matching Zenoh keys, ROS domain, node logs and ACK topics |
| Duplicate messages or requests | Run each backend only once; on Jetson use domain 99 to check duplicate nodes and extra publisher processes |
| Router cannot start | Check existing listener with `ss -ltnp`; do not start a second router |
| ROS package not found | Build and source the correct workspace |
| GUI starts but no local topics | Match `ROS_DOMAIN_ID` and `ROS_LOCALHOST_ONLY` across local terminals |
| Image sender stops or cannot find files | Correct `image_dir`, JPG/PNG files and access permissions |
| Video fails | Correct camera index/device permissions; check camera use by other programs |
| Voice fails | Microphone, Internet access, model download, dependencies and selected language |
| AI ACK arrives but no AI response | Check Ollama, Gateway authentication/session, request/response node logs and AI topics separately |

Useful diagnostics:

```bash
ros2 node list | sort | uniq -c
ros2 topic list
ros2 doctor --report
```

On the server:

```bash
ss -ltnp | grep ':7447'
openclaw gateway status
journalctl --user -u openclaw-gateway.service -n 50
```

For a fresh deployment, validate text first, then image/video/voice, and finally AI. A GUI status indicator or successful TCP connection alone is not proof of end-to-end communication.
