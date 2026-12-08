from launch import LaunchDescription
from launch_ros.actions import Node


def generate_launch_description():

    # ==========================================
    # 1. TEXT SENDER
    # ==========================================

    text_sender = Node(
        package='ros2_zenoh_text_client',
        executable='text_sender',
        name='zenoh_text_sender',
        output='screen',
        parameters=[
            {'interactive': False}
        ]
    )

    # ==========================================
    # 2. IMAGE SENDER
    # ==========================================

    image_sender = Node(
        package='ros2_zenoh_image_client',
        executable='image_sender',
        name='zenoh_image_sender',
        output='screen'
    )

    # ==========================================
    # 3. VIDEO SENDER
    # ==========================================

    video_sender = Node(
        package='ros2_zenoh_video_client',
        executable='video_sender',
        name='zenoh_video_sender',
        output='screen'
    )

    # ==========================================
    # 4. VOICE RECOGNITION
    # ==========================================

    voice_node = Node(
        package='ros2_zenoh_voice_client',
        executable='google_speech_node',
        name='google_speech_node',
        output='screen',
        parameters=[
            {'language': 'vi'}
        ]
    )

    # ==========================================
    # 5. TEXT RECEIVER FROM SERVER
    # ==========================================

    client_receive_text = Node(
        package='client_receive_server',
        executable='client_receive_text',
        name='client_receive_text',
        output='screen'
    )

    # ==========================================
    # LAUNCH ALL CLIENT NODES
    # ==========================================

    return LaunchDescription([

        text_sender,

        image_sender,

        video_sender,

        voice_node,

        client_receive_text

    ])