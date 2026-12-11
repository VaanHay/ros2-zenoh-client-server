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

## 6. Getting Started

This section provides instructions for installing, configuring, and running
the client–server communication system.

Both client and server workspaces are included in this repository and can
be deployed separately on different machines.

### 6.1. System Requirements

| Component | Requirement |
|-----------|-------------|
| Operating System | Ubuntu 22.04 |
| ROS Version | ROS 2 Humble |
| Programming Language | Python 3.10 |
| Communication Middleware | Zenoh |
| Network | Network connectivity between client and server |
| AI Agent Framework | OpenClaw |
| AI Model Runtime | Ollama |

OpenClaw and Ollama are required for AI agent functionality on the server side.

### 6.2. Clone the Repository

Clone the complete repository:

```bash
git clone https://github.com/VaanHay/ros2-zenoh-client-server.git
cd ros2-zenoh-client-server
```

The repository contains two independent ROS 2 workspaces:

- `client/`: Client-side workspace.
- `server/`: Server-side workspace.

Follow the installation and configuration instructions below
for each workspace.

### 6.3. Client Setup

The client workspace handles text, image, and video transmission,
speech recognition, graphical user interaction, and responses
from the server.

The following instructions assume that Ubuntu 22.04 and
ROS 2 Humble are already installed.

#### 6.3.1. Install System Dependencies

Install the required system packages:

```bash
sudo apt update

sudo apt install -y \
    python3-pip \
    python3-colcon-common-extensions \
    python3-rosdep \
    python3-pyqt5 \
    python3-pyqt5.qtsvg \
    python3-opencv \
    python3-numpy \
    python3-pyaudio \
    libportaudio2
```

#### 6.3.2. Install Python Dependencies

Install the Python libraries required for communication,
speech recognition, and audio processing:

```bash
python3 -m pip install --user \
    "numpy<2" \
    eclipse-zenoh==1.10.1 \
    SpeechRecognition==3.17.0 \
    onnxruntime==1.23.2 \
    huggingface_hub==2.4.0 \
    transformers==5.20.2
```

The client uses the system Python environment.
A separate Python virtual environment is not required.

#### 6.3.3. Build the Client Workspace

Navigate to the client workspace:

```bash
cd ~/ros2-zenoh-client-server/client
```

Source the ROS 2 environment:

```bash
source /opt/ros/humble/setup.bash
```

Initialize rosdep if it has not been initialized:

```bash
sudo rosdep init
```

Install ROS 2 package dependencies:

```bash
rosdep update
rosdep install --from-paths src --ignore-src -r -y
```

Build the workspace:

```bash
colcon build --symlink-install
```

Source the workspace:

```bash
source install/setup.bash
```

### 6.6. AI Agent Configuration

The AI agent framework integrates OpenClaw and Ollama
with the ROS 2 server workspace.

OpenClaw manages AI agent interactions and request processing,
while Ollama provides local AI model execution.

All configuration steps in this section are performed
on the server machine.

#### 6.6.1. Install Node.js

Install Node.js 24 LTS and npm by following the official
installation instructions:

https://nodejs.org/

Verify the installation:

```bash
node --version
npm --version
```

The reference implementation uses the following versions:

| Component | Version |
|-----------|---------|
| Node.js | 24.22.3 |
| npm | 11.19.1 |

#### 6.6.2. Install Ollama

Install Ollama:

```bash
curl -fsSL https://ollama.com/install.sh | sh
```

Verify the installation:

```bash
ollama --version
```

Enable and start the Ollama service:

```bash
sudo systemctl enable --now ollama
```

Check the service status:

```bash
systemctl status ollama
```

Verify that the local Ollama API is available:

```bash
curl http://127.0.0.1:11434/api/tags
```

The reference implementation uses Ollama version 0.33.1.

#### 6.6.3. Download AI Models

Download an AI model according to the available hardware
resources and application requirements.

The default model used in the reference implementation is:

```bash
ollama pull gemma4:12b-it-q4_K_M
```

List the available local models:

```bash
ollama list
```

Test the selected model:

```bash
ollama run gemma4:12b-it-q4_K_M
```

The following models are available in the reference
server environment:

| Model | Storage Size |
|-------|--------------|
| qwen3.5:0.8b | 1.3 GB |
| qwen3.5:2b | 2.7 GB |
| gemma4:e2b | 7.2 GB |
| gemma4:12b-it-q4_K_M | 8.0 GB |
| gemma4:e4b | 9.6 GB |
| gemma4:31b | 20 GB |

Other compatible models can be used depending on
the server hardware and application requirements.

Installing all listed models is not required.

#### 6.6.4. Install OpenClaw

Install OpenClaw using npm:

```bash
npm install -g openclaw@2026.11.7
```

Verify the installation:

```bash
openclaw --version
```

Initialize the OpenClaw environment:

```bash
openclaw onboard
```

During the initialization process:

- Configure Ollama as the local AI model provider.
- Select an available local AI model.
- Configure a local OpenClaw Gateway.
- Enable Gateway authentication.
- Install and enable the Gateway background service.

The reference implementation uses OpenClaw version 2026.11.7.

#### 6.6.5. Configure the AI Agent

Configure Ollama as the local AI model provider
in OpenClaw.

The reference AI agent configuration is:

| Parameter | Configuration |
|-----------|---------------|
| Model provider | Ollama |
| Ollama API | http://127.0.0.1:11434 |
| Default model | gemma4:12b-it-q4_K_M |
| Gateway address | 127.0.0.1 |
| Gateway port | 18789 |
| Agent | main |
| Session key | agent:main:main |

List the available Ollama models:

```bash
openclaw models list --provider ollama
```

Set the default AI model:

```bash
openclaw models set ollama/gemma4:12b-it-q4_K_M
```

Verify the model configuration:

```bash
openclaw models status
```

The OpenClaw Gateway uses the following local interfaces:

| Interface | Address |
|-----------|---------|
| WebSocket Gateway | ws://127.0.0.1:18789 |
| Web Dashboard | http://127.0.0.1:18789/ |

Keep the Gateway bound to the loopback interface
and enable authentication.

Authentication tokens and passwords must not be stored
directly in the project source code or Git repository.

#### 6.6.6. ROS 2 Integration

To enable AI agent interaction with ROS 2, the OpenClaw
Gateway must have access to the ROS 2 environment when
executing ROS 2 commands.

The server uses the following ROS 2 configuration:

| Parameter | Value |
|-----------|-------|
| ROS Distribution | Humble |
| ROS_DOMAIN_ID | 73 |
| ROS_LOCALHOST_ONLY | 1 |

**Step 1: Create the Gateway Startup Script**

Identify the Node.js and OpenClaw executables:

```bash
command -v node
command -v openclaw
```

Create a directory for the startup script:

```bash
mkdir -p ~/.local/bin
```

Create the startup script:

```bash
nano ~/.local/bin/openclaw-gateway-with-ros.sh
```

Add the following content:

```bash
#!/usr/bin/env bash

set -e

source /opt/ros/humble/setup.bash

if [ -f "$HOME/ros2-zenoh-client-server/server/install/setup.bash" ]; then
    source "$HOME/ros2-zenoh-client-server/server/install/setup.bash"
fi

export ROS_DOMAIN_ID=73
export ROS_LOCALHOST_ONLY=1

exec openclaw gateway --port 18789
```

Save the script and make it executable:

```bash
chmod +x ~/.local/bin/openclaw-gateway-with-ros.sh
```

Ensure that Node.js and OpenClaw are available in the
PATH of the Gateway service.

If Node.js is installed through NVM, include the
corresponding Node.js binary directory in the service PATH.

**Step 2: Configure the Gateway Service**

Create a systemd user service override:

```bash
systemctl --user edit openclaw-gateway.service
```

Add the following configuration:

```ini
[Service]
ExecStart=
ExecStart=%h/.local/bin/openclaw-gateway-with-ros.sh
```

If the existing service PATH does not include the Node.js
installation directory, add it using the actual path
identified in Step 1.

Reload the systemd configuration:

```bash
systemctl --user daemon-reload
```

Enable and restart the Gateway service:

```bash
systemctl --user enable openclaw-gateway.service
systemctl --user restart openclaw-gateway.service
```

Check the service status:

```bash
systemctl --user status openclaw-gateway.service
```

Verify the Gateway connection:

```bash
openclaw gateway status
```

If the service fails to start, inspect its logs:

```bash
journalctl --user -u openclaw-gateway.service -n 50
```

**Step 3: Configure ROS 2 Communication**

The AI agent integration consists of the following
ROS 2 packages:

| Package | Function |
|---------|----------|
| ai_request_node | Forward AI requests to OpenClaw |
| ai_response | Receive AI responses from OpenClaw |
| server_send_client | Send AI responses to the client through Zenoh |

Both AI request and response nodes use the same session:

```text
agent:main:main
```

The AI response node connects to the local OpenClaw
Gateway through WebSocket:

```text
ws://127.0.0.1:18789
```

The corresponding configuration is defined in:

```text
server/src/ai_request_node/ai_request_node/request_node.py

server/src/ai_response/ai_response/ai_response.py
```

Ensure that the session key and Gateway address are
consistent with the OpenClaw configuration.

The Gateway authentication settings must also be
compatible with the AI request and response nodes.

ROS 2 command execution requires the appropriate
OpenClaw tool permissions.

This configuration provides a foundation for AI agent
interaction with ROS 2 topics and robotic applications.

#### 6.6.7. Verify AI Agent Integration

Verify the Ollama service:

```bash
systemctl is-active ollama
```

Verify the installed AI models:

```bash
ollama list
```

Verify the OpenClaw model configuration:

```bash
openclaw models status
```

Check the OpenClaw Gateway status:

```bash
openclaw gateway status
```

Ensure that the Gateway service is running and
the connectivity check is successful.

Open the OpenClaw web dashboard:

```bash
openclaw dashboard
```

Alternatively, open the terminal user interface:

```bash
openclaw tui# ROS 2 Zenoh Client–Server Communication System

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

## 6. Getting Started

This section provides instructions for installing, configuring, and running
the client–server communication system.

Both client and server workspaces are included in this repository and can
be deployed separately on different machines.

### 6.1. System Requirements

| Component | Requirement |
|-----------|-------------|
| Operating System | Ubuntu 22.04 |
| ROS Version | ROS 2 Humble |
| Programming Language | Python 3.10 |
| Communication Middleware | Zenoh |
| Network | Network connectivity between client and server |
| AI Agent Framework | OpenClaw |
| AI Model Runtime | Ollama |

OpenClaw and Ollama are required for AI agent functionality on the server side.

### 6.2. Clone the Repository

Clone the complete repository:

```bash
git clone https://github.com/VaanHay/ros2-zenoh-client-server.git
cd ros2-zenoh-client-server
```

The repository contains two independent ROS 2 workspaces:

- `client/`: Client-side workspace.
- `server/`: Server-side workspace.

Follow the installation and configuration instructions below
for each workspace.

### 6.3. Client Setup

The client workspace handles text, image, and video transmission,
speech recognition, graphical user interaction, and responses
from the server.

The following instructions assume that Ubuntu 22.04 and
ROS 2 Humble are already installed.

#### 6.3.1. Install System Dependencies

Install the required system packages:

```bash
sudo apt update

sudo apt install -y \
    python3-pip \
    python3-colcon-common-extensions \
    python3-rosdep \
    python3-pyqt5 \
    python3-pyqt5.qtsvg \
    python3-opencv \
    python3-numpy \
    python3-pyaudio \
    libportaudio2
```

#### 6.3.2. Install Python Dependencies

Install the Python libraries required for communication,
speech recognition, and audio processing:

```bash
python3 -m pip install --user \
    "numpy<2" \
    eclipse-zenoh==1.10.1 \
    SpeechRecognition==3.17.0 \
    onnxruntime==1.23.2 \
    huggingface_hub==2.4.0 \
    transformers==5.20.2
```

The client uses the system Python environment.
A separate Python virtual environment is not required.

#### 6.3.3. Build the Client Workspace

Navigate to the client workspace:

```bash
cd ~/ros2-zenoh-client-server/client
```

Source the ROS 2 environment:

```bash
source /opt/ros/humble/setup.bash
```

Initialize rosdep if it has not been initialized:

```bash
sudo rosdep init
```

Install ROS 2 package dependencies:

```bash
rosdep update
rosdep install --from-paths src --ignore-src -r -y
```

Build the workspace:

```bash
colcon build --symlink-install
```

Source the workspace:

```bash
source install/setup.bash
```

#### 6.3.4. Verify the Installation

Verify the required Python libraries:

```bash
python3 -c "import zenoh, cv2, numpy, PyQt5, pyaudio, speech_recognition, onnxruntime, huggingface_hub, transformers; print('Dependencies OK')"
```

Verify the installed ROS 2 packages:

```bash
ros2 pkg list | grep -E 'ros2_zenoh_.*_client|client_receive_server'
```

The following packages should be available:

- `ros2_zenoh_text_client`
- `ros2_zenoh_image_client`
- `ros2_zenoh_video_client`
- `ros2_zenoh_voice_client`
- `ros2_zenoh_command_client`
- `client_receive_server`

Before running the client, complete the network configuration
described in Section 6.5.

### 6.4. Server Setup

The server workspace handles text, image, and video reception,
data processing, graphical user interaction, and AI agent integration.

The following instructions assume that Ubuntu 22.04 and
ROS 2 Humble are already installed.

#### 6.4.1. Install System Dependencies

Install the required system packages:

```bash
sudo apt update

sudo apt install -y \
    python3-pip \
    python3-colcon-common-extensions \
    python3-rosdep \
    python3-pyqt5 \
    python3-pyqt5.qtsvg \
    python3-pyqt5.qtwebchannel \
    python3-pyqt5.qtwebengine \
    python3-opencv \
    python3-numpy \
    gnome-terminal \
    curl \
    gnupg
```

#### 6.4.2. Install Python Dependencies

Install the Python library required for Zenoh communication:

```bash
python3 -m pip install --user eclipse-zenoh==1.10.1
```

The server uses the system Python environment.
A separate Python virtual environment is not required.

#### 6.4.3. Install Zenoh Router

Add the official Eclipse Zenoh repository:

```bash
sudo mkdir -p /etc/apt/keyrings

curl -fsSL https://download.eclipse.org/zenoh/debian-repo/zenoh-public-key \
    | sudo gpg --dearmor --yes \
    -o /etc/apt/keyrings/zenoh-public-key.gpg
```

```bash
echo "deb [signed-by=/etc/apt/keyrings/zenoh-public-key.gpg] https://download.eclipse.org/zenoh/debian-repo/ /" \
    | sudo tee /etc/apt/sources.list.d/zenoh.list
```

Update the package list and install the Zenoh Router:

```bash
sudo apt update
sudo apt install -y zenohd=1.10.1
```

Verify the installed version:

```bash
zenohd --version
```

The reference implementation uses Zenoh Router version 1.10.1.

The router is configured to use TCP port 7447 and is
automatically started by the server launch file.

#### 6.4.4. Build the Server Workspace

Navigate to the server workspace:

```bash
cd ~/ros2-zenoh-client-server/server
```

Source the ROS 2 environment:

```bash
source /opt/ros/humble/setup.bash
```

Initialize rosdep if it has not been initialized:

```bash
sudo rosdep init
```

Install ROS 2 package dependencies:

```bash
rosdep update
rosdep install --from-paths src --ignore-src -r -y
```

Build the workspace:

```bash
colcon build --symlink-install
```

Source the workspace:

```bash
source install/setup.bash
```

#### 6.4.5. Verify the Installation

Verify the required Python libraries:

```bash
python3 -c "import zenoh, cv2, numpy, PyQt5; from PyQt5 import QtWebEngineWidgets; print('Dependencies OK')"
```

Verify the Zenoh Router:

```bash
zenohd --version
```

Verify the installed ROS 2 packages:

```bash
ros2 pkg list | grep -E 'ros2_zenoh_.*_server|ai_request_node|ai_response|server_send_client'
```

The following packages should be available:

- `ros2_zenoh_text_server`
- `ros2_zenoh_image_server`
- `ros2_zenoh_video_server`
- `ai_request_node`
- `ai_response`
- `server_send_client`

Before running the server, complete the network configuration
described in Section 6.5 and the AI agent configuration
described in Section 6.6.

### 6.5. Network Configuration

The system uses Zenoh for communication between the client
and server, while ROS 2 manages local communication on each
machine.

The client and server can communicate through a local area
network (LAN) or a Tailscale network.

#### 6.5.1. Network Setup

**Option A: Local Area Network (LAN)**

Connect both machines to the same local network.

On the server machine, determine its IP address:

```bash
hostname -I
```

Identify the server's LAN IP address and use it for the
Zenoh endpoint configuration.

**Option B: Tailscale Network**

Tailscale enables communication between machines connected
to different networks.

Install Tailscale on both the client and server:

```bash
curl -fsSL https://tailscale.com/install.sh | sh
```

Connect both machines to an authorized Tailscale network:

```bash
sudo tailscale up
```

Check the connection status:

```bash
tailscale status
```

On the server machine, obtain its Tailscale IPv4 address:

```bash
tailscale ip -4
```

Use this IP address for the client-side Zenoh endpoint.

#### 6.5.2. Zenoh Endpoint Configuration

The default communication configuration is:

| Parameter | Value |
|-----------|-------|
| Transport protocol | TCP |
| Router port | 7447 |
| Router listen address | 0.0.0.0 |
| Client endpoint | tcp/SERVER_IP:7447 |
| Local server endpoint | tcp/127.0.0.1:7447 |

Replace `SERVER_IP` with the actual LAN or Tailscale
IP address of the server.

**Client Configuration**

Navigate to the client workspace:

```bash
cd ~/ros2-zenoh-client-server/client
```

Locate the existing Zenoh endpoint configurations:

```bash
grep -rnI '7447' src/ UI/ launch/ --include="*.py"
```

Update the Zenoh endpoint in the following files:

| File | Function |
|------|----------|
| image_sender_node.py | Image transmission |
| video_sender_node.py | Video transmission |
| text_sender_node.py | Text transmission |
| client_receive_text.py | Server response reception |
| voice_image_sender_node.py | Voice-based image transmission |
| voice_text_sender_node.py | Voice-based text transmission |
| voice_video_sender_node.py | Voice-based video transmission |
| UI/main.py | Client connection configuration |

Replace the existing server IP address with the new
server IP address while retaining TCP port 7447.

**Server Configuration**

Navigate to the server workspace:

```bash
cd ~/ros2-zenoh-client-server/server
```

Locate the existing Zenoh endpoint configurations:

```bash
grep -rnI '7447' src/ UI/ launch/ --include="*.py"
```

Configure the following receiver nodes to connect to
the local Zenoh Router:

| File | Endpoint |
|------|----------|
| text_receiver_node.py | tcp/127.0.0.1:7447 |
| image_receiver_node.py | tcp/127.0.0.1:7447 |
| video_receiver_node.py | tcp/127.0.0.1:7447 |
| server_send_text.py | tcp/127.0.0.1:7447 |

The server launch file starts the Zenoh Router with
the following listen address:

```text
tcp/0.0.0.0:7447
```

Ensure that TCP port 7447 is accessible from the client
through the selected network. Restrict access to trusted
devices or networks.

#### 6.5.3. ROS 2 Domain Configuration

The client and server use separate ROS 2 domains to
isolate their local ROS 2 communication.

| Environment Variable | Client | Server |
|----------------------|--------|--------|
| ROS_DOMAIN_ID | 42 | 73 |
| ROS_LOCALHOST_ONLY | 1 | 1 |

On the client machine:

```bash
export ROS_DOMAIN_ID=42
export ROS_LOCALHOST_ONLY=1
```

On the server machine:

```bash
export ROS_DOMAIN_ID=73
export ROS_LOCALHOST_ONLY=1
```

Apply the corresponding environment variables in each
terminal used to run the ROS 2 nodes and graphical interface.

Communication between the two machines is handled by Zenoh
rather than direct ROS 2 DDS communication.

#### 6.5.4. Data Directory Configuration

Update the image directory paths according to the
location of the cloned repository.

**Client Image Directory**

```text
~/ros2-zenoh-client-server/client/images/
```

Update the `image_dir` parameter in:

```text
client/src/ros2_zenoh_image_client/
ros2_zenoh_image_client/image_sender_node.py
```

Replace the original workspace directory name with:

```python
Path.home() / 'ros2-zenoh-client-server' / 'client' / 'images'
```

**Server Image Directory**

Create the directory for received images:

```bash
mkdir -p ~/ros2-zenoh-client-server/server/received_images
```

Update the default received-image directory in:

```text
server/src/ros2_zenoh_image_server/
ros2_zenoh_image_server/image_receiver_node.py
```

Use the following directory path:

```python
Path.home() / 'ros2-zenoh-client-server' / 'server' / 'received_images'
```

If the repository is cloned into a different location,
adjust these paths accordingly.

#### 6.5.5. Verify Network Connectivity

From the client machine, check connectivity to the server:

```bash
ping -c 4 SERVER_IP
```

For Tailscale connections, connectivity can also be
verified using:

```bash
tailscale ping SERVER_IP
```

Replace `SERVER_IP` with the actual IP address.

After starting the server as described in Section 6.7,
verify that the Zenoh Router is listening on TCP port 7447:

```bash
ss -ltnp | grep ':7447'
```

From the client machine, verify access to the router:

```bash
nc -vz SERVER_IP 7447
```

If netcat is not installed:

```bash
sudo apt install -y netcat-openbsd
```

Rebuild the corresponding ROS 2 workspace if necessary
after modifying its source code.

Complete the AI agent configuration described in
Section 6.6 before running the complete system.

### 6.6. AI Agent Configuration

The AI agent framework integrates OpenClaw and Ollama
with the ROS 2 server workspace.

OpenClaw manages AI agent interactions and request processing,
while Ollama provides local AI model execution.

All configuration steps in this section are performed
on the server machine.

#### 6.6.1. Install Node.js

Install Node.js 24 LTS and npm by following the official
installation instructions:

https://nodejs.org/

Verify the installation:

```bash
node --version
npm --version
```

The reference implementation uses the following versions:

| Component | Version |
|-----------|---------|
| Node.js | 24.22.3 |
| npm | 11.19.1 |

#### 6.6.2. Install Ollama

Install Ollama:

```bash
curl -fsSL https://ollama.com/install.sh | sh
```

Verify the installation:

```bash
ollama --version
```

Enable and start the Ollama service:

```bash
sudo systemctl enable --now ollama
```

Check the service status:

```bash
systemctl status ollama
```

Verify that the local Ollama API is available:

```bash
curl http://127.0.0.1:11434/api/tags
```

The reference implementation uses Ollama version 0.33.1.

#### 6.6.3. Download AI Models

Download an AI model according to the available hardware
resources and application requirements.

The default model used in the reference implementation is:

```bash
ollama pull gemma4:12b-it-q4_K_M
```

List the available local models:

```bash
ollama list
```

Test the selected model:

```bash
ollama run gemma4:12b-it-q4_K_M
```

The following models are available in the reference
server environment:

| Model | Storage Size |
|-------|--------------|
| qwen3.5:0.8b | 1.3 GB |
| qwen3.5:2b | 2.7 GB |
| gemma4:e2b | 7.2 GB |
| gemma4:12b-it-q4_K_M | 8.0 GB |
| gemma4:e4b | 9.6 GB |
| gemma4:31b | 20 GB |

Other compatible models can be used depending on
the server hardware and application requirements.

Installing all listed models is not required.

#### 6.6.4. Install OpenClaw

Install OpenClaw using npm:

```bash
npm install -g openclaw@2026.11.7
```

Verify the installation:

```bash
openclaw --version
```

Initialize the OpenClaw environment:

```bash
openclaw onboard
```

During the initialization process:

- Configure Ollama as the local AI model provider.
- Select an available local AI model.
- Configure a local OpenClaw Gateway.
- Enable Gateway authentication.
- Install and enable the Gateway background service.

The reference implementation uses OpenClaw version 2026.11.7.

#### 6.6.5. Configure the AI Agent

Configure Ollama as the local AI model provider
in OpenClaw.

The reference AI agent configuration is:

| Parameter | Configuration |
|-----------|---------------|
| Model provider | Ollama |
| Ollama API | http://127.0.0.1:11434 |
| Default model | gemma4:12b-it-q4_K_M |
| Gateway address | 127.0.0.1 |
| Gateway port | 18789 |
| Agent | main |
| Session key | agent:main:main |

List the available Ollama models:

```bash
openclaw models list --provider ollama
```

Set the default AI model:

```bash
openclaw models set ollama/gemma4:12b-it-q4_K_M
```

Verify the model configuration:

```bash
openclaw models status
```

The OpenClaw Gateway uses the following local interfaces:

| Interface | Address |
|-----------|---------|
| WebSocket Gateway | ws://127.0.0.1:18789 |
| Web Dashboard | http://127.0.0.1:18789/ |

Keep the Gateway bound to the loopback interface
and enable authentication.

Authentication tokens and passwords must not be stored
directly in the project source code or Git repository.

#### 6.6.6. ROS 2 Integration

To enable AI agent interaction with ROS 2, the OpenClaw
Gateway must have access to the ROS 2 environment when
executing ROS 2 commands.

The server uses the following ROS 2 configuration:

| Parameter | Value |
|-----------|-------|
| ROS Distribution | Humble |
| ROS_DOMAIN_ID | 73 |
| ROS_LOCALHOST_ONLY | 1 |

**Step 1: Create the Gateway Startup Script**

Identify the Node.js and OpenClaw executables:

```bash
command -v node
command -v openclaw
```

Create a directory for the startup script:

```bash
mkdir -p ~/.local/bin
```

Create the startup script:

```bash
nano ~/.local/bin/openclaw-gateway-with-ros.sh
```

Add the following content:

```bash
#!/usr/bin/env bash

set -e

source /opt/ros/humble/setup.bash

if [ -f "$HOME/ros2-zenoh-client-server/server/install/setup.bash" ]; then
    source "$HOME/ros2-zenoh-client-server/server/install/setup.bash"
fi

export ROS_DOMAIN_ID=73
export ROS_LOCALHOST_ONLY=1

exec openclaw gateway --port 18789
```

Save the script and make it executable:

```bash
chmod +x ~/.local/bin/openclaw-gateway-with-ros.sh
```

Ensure that Node.js and OpenClaw are available in the
PATH of the Gateway service.

If Node.js is installed through NVM, include the
corresponding Node.js binary directory in the service PATH.

**Step 2: Configure the Gateway Service**

Create a systemd user service override:

```bash
systemctl --user edit openclaw-gateway.service
```

Add the following configuration:

```ini
[Service]
ExecStart=
ExecStart=%h/.local/bin/openclaw-gateway-with-ros.sh
```

If the existing service PATH does not include the Node.js
installation directory, add it using the actual path
identified in Step 1.

Reload the systemd configuration:

```bash
systemctl --user daemon-reload
```

Enable and restart the Gateway service:

```bash
systemctl --user enable openclaw-gateway.service
systemctl --user restart openclaw-gateway.service
```

Check the service status:

```bash
systemctl --user status openclaw-gateway.service
```

Verify the Gateway connection:

```bash
openclaw gateway status
```

If the service fails to start, inspect its logs:

```bash
journalctl --user -u openclaw-gateway.service -n 50
```

**Step 3: Configure ROS 2 Communication**

The AI agent integration consists of the following
ROS 2 packages:

| Package | Function |
|---------|----------|
| ai_request_node | Forward AI requests to OpenClaw |
| ai_response | Receive AI responses from OpenClaw |
| server_send_client | Send AI responses to the client through Zenoh |

Both AI request and response nodes use the same session:

```text
agent:main:main
```

The AI response node connects to the local OpenClaw
Gateway through WebSocket:

```text
ws://127.0.0.1:18789
```

The corresponding configuration is defined in:

```text
server/src/ai_request_node/ai_request_node/request_node.py

server/src/ai_response/ai_response/ai_response.py
```

Ensure that the session key and Gateway address are
consistent with the OpenClaw configuration.

The Gateway authentication settings must also be
compatible with the AI request and response nodes.

ROS 2 command execution requires the appropriate
OpenClaw tool permissions.

This configuration provides a foundation for AI agent
interaction with ROS 2 topics and robotic applications.

#### 6.6.7. Verify AI Agent Integration

Verify the Ollama service:

```bash
systemctl is-active ollama
```

Verify the installed AI models:

```bash
ollama list
```

Verify the OpenClaw model configuration:

```bash
openclaw models status
```

Check the OpenClaw Gateway status:

```bash
openclaw gateway status
```

Ensure that the Gateway service is running and
the connectivity check is successful.

Open the OpenClaw web dashboard:

```bash
openclaw dashboard
```

Alternatively, open the terminal user interface:

```bash
openclaw tui
```

Send a test message to verify that the AI agent
can communicate with the selected Ollama model.

To verify basic ROS 2 interaction, request the AI agent
to list the available ROS 2 topics using:

```bash
ros2 topic list
```

This test requires the ROS 2 environment and appropriate
command execution permissions.

The complete integration between ROS 2, Zenoh,
OpenClaw, and Ollama will be verified after starting
the system as described in Sections 6.7 and 6.8.
```

Send a test message to verify that the AI agent
can communicate with the selected Ollama model.

To verify basic ROS 2 interaction, request the AI agent
to list the available ROS 2 topics using:

```bash
ros2 topic list
```

This test requires the ROS 2 environment and appropriate
command execution permissions.

The complete integration between ROS 2, Zenoh,
OpenClaw, and Ollama will be verified after starting
the system as described in Sections 6.7 and 6.8.

### 6.7. Running the System

After completing the installation and configuration steps,
the client–server communication system can be started.

Start the server before starting the client to ensure
that the Zenoh Router and server-side services are available.

The client and server backends and graphical user interfaces
are executed in separate terminals.

#### 6.7.1. Start AI Services

Perform the following steps on the server machine.

Start the Ollama service:

```bash
sudo systemctl start ollama
```

Start the OpenClaw Gateway service:

```bash
systemctl --user start openclaw-gateway.service
```

Verify that the Ollama service is running:

```bash
systemctl is-active ollama
```

Verify the OpenClaw Gateway:

```bash
openclaw gateway status
```

Ensure that both services are running before starting
the server backend.

#### 6.7.2. Start the Server Backend

On the server machine, open Terminal 1.

Navigate to the server workspace:

```bash
cd ~/ros2-zenoh-client-server/server
```

Source the ROS 2 environment and server workspace:

```bash
source /opt/ros/humble/setup.bash
source install/setup.bash
```

Configure the ROS 2 environment:

```bash
export ROS_DOMAIN_ID=73
export ROS_LOCALHOST_ONLY=1
```

Start the server backend:

```bash
ros2 launch launch/server.launch.py
```

The server launch file automatically starts the following
components:

| Component | Function |
|-----------|----------|
| Zenoh Router | Client–server communication |
| Text Receiver | Receive text data |
| Image Receiver | Receive image data |
| Video Receiver | Receive video data |
| OpenClaw TUI | AI agent interaction |
| AI Request Node | Forward requests to OpenClaw |
| AI Response Node | Receive AI-generated responses |
| Server Send Text | Send responses to the client |

The Zenoh Router listens on TCP port 7447.

The receiver nodes and OpenClaw TUI are started after
a configured delay of 3 seconds.

The AI communication nodes are started after
a configured delay of 5 seconds.

Keep this terminal running during system operation.

Do not start `start_router.sh` separately when using
the server launch file, as this may cause a port conflict.

#### 6.7.3. Start the Server GUI

On the server machine, open Terminal 2.

Navigate to the server workspace:

```bash
cd ~/ros2-zenoh-client-server/server
```

Source the ROS 2 environment and server workspace:

```bash
source /opt/ros/humble/setup.bash
source install/setup.bash
```

Configure the ROS 2 environment:

```bash
export ROS_DOMAIN_ID=73
export ROS_LOCALHOST_ONLY=1
```

Start the server graphical user interface:

```bash
python3 UI/main.py
```

The server GUI provides an interface for:

- Receiving and displaying text messages.
- Receiving and displaying images.
- Monitoring real-time video streams.
- Monitoring connection status.
- Interacting with the AI agent.

Keep the server GUI running during system operation.

#### 6.7.4. Start the Client Backend

On the client machine, open Terminal 1.

Navigate to the client workspace:

```bash
cd ~/ros2-zenoh-client-server/client
```

Source the ROS 2 environment and client workspace:

```bash
source /opt/ros/humble/setup.bash
source install/setup.bash
```

Configure the ROS 2 environment:

```bash
export ROS_DOMAIN_ID=42
export ROS_LOCALHOST_ONLY=1
```

Start the client backend:

```bash
ros2 launch launch/client.launch.py
```

The client launch file automatically starts the following
ROS 2 nodes:

| Node | Function |
|------|----------|
| zenoh_text_sender | Text transmission |
| zenoh_image_sender | Image transmission |
| zenoh_video_sender | Video transmission |
| google_speech_node | Speech recognition |
| client_receive_text | Receive responses from the server |

The default speech recognition language is Vietnamese (`vi`).

The text sender operates in non-interactive mode,
allowing text messages to be submitted through the
graphical user interface.

Ensure that the microphone and camera are available
when using speech recognition and video streaming.

Keep this terminal running during system operation.

#### 6.7.5. Start the Client GUI

On the client machine, open Terminal 2.

Navigate to the client workspace:

```bash
cd ~/ros2-zenoh-client-server/client
```

Source the ROS 2 environment and client workspace:

```bash
source /opt/ros/humble/setup.bash
source install/setup.bash
```

Configure the ROS 2 environment:

```bash
export ROS_DOMAIN_ID=42
export ROS_LOCALHOST_ONLY=1
```

Start the client graphical user interface:

```bash
python3 UI/main.py
```

The client GUI provides an interface for:

- Sending text messages.
- Sending images.
- Starting and stopping video streaming.
- Voice-based interaction.
- Monitoring connection status and communication latency.
- Receiving responses from the server and AI agent.

Ensure that the Zenoh endpoint is configured according
to Section 6.5.

#### 6.7.6. System Startup Summary

The complete system startup sequence is summarized below:

| Order | Machine | Component | Command |
|-------|---------|-----------|---------|
| 1 | Server | Ollama | `sudo systemctl start ollama` |
| 2 | Server | OpenClaw Gateway | `systemctl --user start openclaw-gateway.service` |
| 3 | Server | Server Backend | `ros2 launch launch/server.launch.py` |
| 4 | Server | Server GUI | `python3 UI/main.py` |
| 5 | Client | Client Backend | `ros2 launch launch/client.launch.py` |
| 6 | Client | Client GUI | `python3 UI/main.py` |

The overall system operation is organized as follows:

```text
Server Machine
├── Ollama Service
├── OpenClaw Gateway
├── Terminal 1: Server Backend
│   ├── Zenoh Router
│   ├── Text Receiver
│   ├── Image Receiver
│   ├── Video Receiver
│   ├── OpenClaw TUI
│   ├── AI Request Node
│   ├── AI Response Node
│   └── Server Send Text
│
└── Terminal 2: Server GUI
                │
                │ Zenoh TCP/IP
                │ Port 7447
                │
Client Machine
├── Terminal 1: Client Backend
│   ├── Text Sender
│   ├── Image Sender
│   ├── Video Sender
│   ├── Speech Recognition
│   └── Client Receive Text
│
└── Terminal 2: Client GUI
```

#### 6.7.7. Stop the System

To stop the communication system:

1. Close the client graphical user interface.
2. Stop the client backend using `Ctrl+C`.
3. Close the server graphical user interface.
4. Stop the server backend using `Ctrl+C`.

Stopping the server backend also stops the Zenoh Router
and the ROS 2 nodes managed by the server launch file.

Close the OpenClaw TUI terminal if it remains open.

If the AI services are no longer required, stop them
on the server machine:

```bash
systemctl --user stop openclaw-gateway.service
sudo systemctl stop ollama
```

The AI services can remain running for future use.

After starting the complete system, follow Section 6.8
to verify communication and AI agent functionality.

### 6.8. System Verification

After starting the complete system, perform the following
tests to verify communication, graphical user interfaces,
speech recognition, and AI agent integration.

Ensure that both the client and server backends and
graphical user interfaces are running.

#### 6.8.1. System Status Verification

Verify the active ROS 2 nodes on each machine.

On the server machine:

```bash
cd ~/ros2-zenoh-client-server/server

source /opt/ros/humble/setup.bash
source install/setup.bash

export ROS_DOMAIN_ID=73
export ROS_LOCALHOST_ONLY=1

ros2 node list
ros2 topic list
```

On the client machine:

```bash
cd ~/ros2-zenoh-client-server/client

source /opt/ros/humble/setup.bash
source install/setup.bash

export ROS_DOMAIN_ID=42
export ROS_LOCALHOST_ONLY=1

ros2 node list
ros2 topic list
```

Verify that the required ROS 2 nodes and topics
are available on each machine.

Check the Zenoh Router on the server:

```bash
ss -ltnp | grep ':7447'
```

Check the connection status using the graphical
user interfaces.

#### 6.8.2. Text Communication

Perform the following steps:

1. Open the client GUI.
2. Enter a text message.
3. Send the message to the server.
4. Verify that the message appears in the server GUI.
5. Verify the acknowledgement or response on the client.

Example test message:

```text
Hello, Server!
```

The corresponding ROS 2 topics include:

| Topic | Function |
|-------|----------|
| /robot_01/text/send | Client text transmission |
| /robot_01/text/received | Server text reception |
| /robot_01/text/response | Communication response |

Expected result:

- The server successfully receives the text message.
- The client receives the corresponding acknowledgement
  or response.
- The communication status and latency are updated.

#### 6.8.3. Image Transmission

Perform the following steps:

1. Open the client GUI.
2. Select an image from the configured image directory.
3. Send the image to the server.
4. Verify that the image is received successfully.
5. Check the received-image directory on the server.

The image communication topic is:

```text
/robot_01/camera/image/compressed
```

Check the received images:

```bash
ls -lh ~/ros2-zenoh-client-server/server/received_images/
```

Expected result:

- The selected image is successfully transmitted.
- The server receives and processes the image.
- The received image is displayed or saved according
  to the configured receiver settings.

#### 6.8.4. Video Streaming

Perform the following steps:

1. Connect an available camera to the client machine.
2. Open the client GUI.
3. Enable video streaming.
4. Observe the video stream on the server GUI.
5. Disable video streaming after completing the test.

The video communication topic is:

```text
/robot_01/camera/video/compressed
```

The video topic frequency can be monitored on the
corresponding ROS 2 workspace where the topic is published:

```bash
ros2 topic hz /robot_01/camera/video/compressed
```

The reference video configuration is:

| Parameter | Value |
|-----------|-------|
| Resolution | 640 × 480 pixels |
| Frame rate | Approximately 30 FPS |
| Compression | JPEG |
| Communication middleware | Zenoh |

Expected result:

- The client captures and transmits video frames.
- The server displays the incoming video stream.
- Video transmission operates continuously under
  suitable network conditions.

#### 6.8.5. Speech Recognition

Ensure that a microphone is available on the client
machine and that Internet access is available for
the online speech recognition service.

Perform the following steps:

1. Open the client GUI.
2. Select the available speech recognition language.
3. Enable voice interaction.
4. Speak a short sentence into the microphone.
5. Verify the recognized text.
6. Verify that the recognized text can be transmitted
   to the server.

The supported recognition languages include:

| Language | Language Code |
|----------|---------------|
| Vietnamese | vi-VN |
| English | en-US |
| Traditional Chinese (Taiwan) | zh-TW |

The default language configured in the client launch
file is Vietnamese.

Expected result:

- The microphone captures the user's voice.
- Speech is converted into text.
- The recognized text is processed and transmitted
  through the communication system.

Speech recognition performance depends on microphone
quality, environmental noise, and network conditions.

#### 6.8.6. AI Agent Interaction

Ensure that Ollama and the OpenClaw Gateway are running
on the server machine.

Verify the AI services:

```bash
systemctl is-active ollama
openclaw gateway status
openclaw models status
```

Perform the following steps:

1. Enter an AI request through the client GUI.
2. Send the request to the server.
3. Verify that the AI request node forwards the request
   to OpenClaw.
4. Observe the AI agent processing the request.
5. Verify that the AI-generated response is received
   by the client.

Example AI request:

```text
Introduce yourself and explain your role in this system.
```

The corresponding ROS 2 topics include:

| Topic | Function |
|-------|----------|
| /robot_01/text/received | Incoming request on the server |
| /robot_01/ai/text | AI response on the server |
| /robot_01/ai/text/received | AI response on the client |

Monitor the AI response on the server:

```bash
ros2 topic echo /robot_01/ai/text
```

Monitor the AI response on the client:

```bash
ros2 topic echo /robot_01/ai/text/received
```

To verify basic ROS 2 interaction, submit the following
request to the AI agent:

```text
List the available ROS 2 topics on the server.
```

This test requires the ROS 2 environment and appropriate
OpenClaw command execution permissions.

Expected result:

- The AI request is successfully forwarded to OpenClaw.
- Ollama processes the request using the selected model.
- The AI-generated response is published to ROS 2.
- The response is transmitted to the client through Zenoh.
- The client GUI displays the received response.

#### 6.8.7. Communication Performance

Communication performance can be evaluated using
the graphical user interfaces and ROS 2 monitoring tools.

The following parameters can be monitored:

| Parameter | Description |
|-----------|-------------|
| Connection Status | Availability of the communication connection |
| Text RTT | Text communication round-trip time |
| Image RTT | Image communication round-trip time |
| Video Frame Rate | Number of video frames received per second |
| AI Response Time | Time required to process and return an AI response |

The reference experimental results obtained during
project development include:

| Test | Reference Result |
|------|------------------|
| Text communication RTT | Approximately 2–3 ms under LAN conditions |
| Video resolution | 640 × 480 pixels |
| Video frame rate | Approximately 30 FPS |

These results represent measurements obtained under
the tested hardware and network conditions.

Actual performance may vary depending on:

- Network bandwidth and latency.
- Client and server hardware resources.
- Image resolution and video compression.
- AI model size and computational requirements.
- Concurrent system workloads.

#### 6.8.8. Troubleshooting

If a function does not operate as expected,
check the corresponding configuration and terminal logs.

| Problem | Possible Solution |
|---------|-------------------|
| Client cannot connect to server | Verify the server IP address, network connection, and TCP port 7447. |
| Zenoh Router fails to start | Check whether port 7447 is already in use. |
| ROS 2 package not found | Build the workspace and source install/setup.bash. |
| ROS 2 topics are unavailable | Verify ROS_DOMAIN_ID and ROS_LOCALHOST_ONLY. |
| GUI fails to start | Verify Python dependencies and the graphical desktop environment. |
| Image transmission fails | Check image paths, directory permissions, and receiver logs. |
| Video streaming fails | Check camera availability and network connectivity. |
| Speech recognition fails | Check the microphone, language configuration, and Internet connection. |
| AI agent does not respond | Verify Ollama, OpenClaw Gateway, and model configuration. |
| AI response is not received | Check Gateway authentication, session key, ROS 2 topics, and Zenoh connection. |

Useful diagnostic commands:

```bash
ros2 node list
ros2 topic list
ros2 doctor --report
```

Check the Zenoh Router:

```bash
ss -ltnp | grep ':7447'
```

Check the Ollama service:

```bash
systemctl status ollama
```

Check the OpenClaw Gateway:

```bash
openclaw gateway status
```

Inspect Gateway service logs:

```bash
journalctl --user -u openclaw-gateway.service -n 50
```

Successful completion of the verification tests confirms
the functionality of the tested client–server communication
and AI agent integration features.
