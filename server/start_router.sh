#!/bin/bash

# ==========================================
# NVIDIA COMMUNICATION SERVER
# Start Zenoh Router
# ==========================================

set -e

SERVER_IP=$(tailscale ip -4)

if [ -z "$SERVER_IP" ]; then
    echo "ERROR: Tailscale is not connected!"
    exit 1
fi

echo "=================================="
echo " NVIDIA COMMUNICATION SERVER"
echo "=================================="
echo "Server IP : $SERVER_IP"
echo "Port      : 7447"
echo "Protocol  : Zenoh TCP"
echo "=================================="

exec zenohd \
    -l "tcp/${SERVER_IP}:7447" \
    --no-multicast-scouting \
    --rest-http-port none