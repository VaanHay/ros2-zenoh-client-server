from setuptools import setup

package_name = 'ros2_zenoh_command_client'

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
    maintainer='client',
    maintainer_email='client@example.com',
    description='Interactive ROS 2 command CLI for Text, Image and Video sender nodes.',
    license='Apache-2.0',
    tests_require=['pytest'],
    entry_points={
        'console_scripts': [
            'command_cli = ros2_zenoh_command_client.command_cli:main',
        ],
    },
)
