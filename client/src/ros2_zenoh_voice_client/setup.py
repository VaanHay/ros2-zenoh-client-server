from setuptools import find_packages, setup

package_name = 'ros2_zenoh_voice_client'

setup(
    name=package_name,
    version='0.0.0',
    packages=find_packages(exclude=['test']),
    data_files=[
        ('share/ament_index/resource_index/packages', ['resource/' + package_name]),
        ('share/' + package_name, ['package.xml']),
    ],
    install_requires=['setuptools'],
    zip_safe=True,
    maintainer='maintainer',
    maintainer_email='maintainer@example.com',
    description='ROS 2 voice command and Zenoh communication nodes',
    license='TODO',
    tests_require=['pytest'],
    entry_points={
        'console_scripts': [

            # Existing Nodes
            'ptt_button = ros2_zenoh_voice_client.ptt_button_node:main',
            'speech_to_text = ros2_zenoh_voice_client.speech_to_text_node:main',
            'voice_command = ros2_zenoh_voice_client.voice_command_node:main',

            # Zenoh Sender Nodes
            'voice_text_sender = ros2_zenoh_voice_client.voice_text_sender_node:main',
            'voice_image_sender = ros2_zenoh_voice_client.voice_image_sender_node:main',
            'voice_video_sender = ros2_zenoh_voice_client.voice_video_sender_node:main',

            # Automatic Speech-to-Text
            'wake_word_stt = ros2_zenoh_voice_client.wake_word_stt_node:main',
            'auto_speech_to_text_medium_3lang = ros2_zenoh_voice_client.auto_speech_to_text_medium_3lang:main',


            'google_speech_node = ros2_zenoh_voice_client.google_speech_node:main',
            # NEW NODE 1: Voice Command Recognition (VI + EN)
            'voice_command_recognition = ros2_zenoh_voice_client.voice_command_recognition_node:main',

            # NEW NODE 2: Command Manager
            'command_manager = ros2_zenoh_voice_client.command_manager_node:main',

        ],
    },
)