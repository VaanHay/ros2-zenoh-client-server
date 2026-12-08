from setuptools import setup

package_name = 'client_receive_server'

setup(
    name=package_name,
    version='0.0.1',
    packages=[package_name],
    data_files=[
        ('share/ament_index/resource_index/packages', ['resource/' + package_name]),
        ('share/' + package_name, ['package.xml']),
    ],
    install_requires=['setuptools'],
    zip_safe=True,
    maintainer='henry',
    maintainer_email='henry@example.com',
    description='Receive text from server over Zenoh and publish to ROS 2',
    license='Apache-2.0',
    entry_points={
        'console_scripts': [
            'client_receive_text = client_receive_server.client_receive_text:main',
        ],
    },
)
