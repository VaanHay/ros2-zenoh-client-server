from setuptools import setup

package_name = 'ros2_zenoh_video_client'
setup(
    name=package_name,
    version='0.1.0',
    packages=[package_name],
    data_files=[
        ('share/ament_index/resource_index/packages', ['resource/' + package_name]),
        ('share/' + package_name, ['package.xml']),
    ],
    install_requires=['setuptools'],
    zip_safe=True,
    maintainer='Research team',
    maintainer_email='research@example.org',
    description='ROS 2 Node with zenoh-python to transfer JPEG video',
    license='Apache-2.0',
    entry_points={
        'console_scripts': [
            'video_sender = ros2_zenoh_video_client.video_sender_node:main',
        ],
    },
)
