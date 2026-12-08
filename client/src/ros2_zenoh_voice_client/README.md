# ROS 2 English Push-to-Talk for existing Zenoh TextSender

- **PTT button** publishes `/robot_01/voice/record` (`std_msgs/Bool`).
- **Speech-to-Text** records only while True; on False, Faster-Whisper transcribes and publishes `/robot_01/text/send` (`std_msgs/String`).
- Existing **TextSender** subscribes to `/robot_01/text/send` and sends to Server A.
- No VAD, no WAV saved. Model is `base.en` on CPU INT8 by default.

## Setup (on machine B)

```bash
cd ~/nvidia_communication_ros2_client
source /opt/ros/humble/setup.bash
source .venv/bin/activate
python -m pip install sounddevice faster-whisper "numpy<2"
sudo apt install -y libportaudio2 python3-tk
# Copy folder ros2_zenoh_voice_client into ~/nvidia_communication_ros2_client/src
colcon build --symlink-install --packages-select ros2_zenoh_voice_client
source install/setup.bash
```

The previous workspace had `ros2 run` launch with `/usr/bin/python3`, not the `.venv` interpreter. To reliably use `.venv`, run the executable with `python` explicitly.

Terminal 1:

```bash
python "$(ros2 pkg prefix ros2_zenoh_voice_client)/lib/ros2_zenoh_voice_client/speech_to_text"
```

Terminal 2 (new shell, source same three setup files):

```bash
python "$(ros2 pkg prefix ros2_zenoh_voice_client)/lib/ros2_zenoh_voice_client/ptt_button"
```

Terminal 3 (if Server A has Zenoh Router and Text Receiver running):

```bash
python "$(ros2 pkg prefix ros2_zenoh_text_client)/lib/ros2_zenoh_text_client/text_sender" --ros-args -p interactive:=false
```

Check the topic from another terminal:

```bash
ros2 topic echo /robot_01/text/send
```

To select microphone or ASR model, add ROS args to Terminal 1:

```bash
python "$(ros2 pkg prefix ros2_zenoh_voice_client)/lib/ros2_zenoh_voice_client/speech_to_text" --ros-args -p microphone:=2 -p model:=base.en
```

List microphones:

```bash
python -m sounddevice
```

If you change Python imports while using `--symlink-install`, there is usually no need to rebuild; changes to entry points or package metadata do require rebuild.
