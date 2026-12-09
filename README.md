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
