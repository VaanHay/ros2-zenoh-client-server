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
