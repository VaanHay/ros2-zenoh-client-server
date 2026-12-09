from setuptools import setup

package_name = 'server_send_client'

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
    maintainer='knn',
    maintainer_email='knn@example.com',
    description='Forward server ROS 2 data to clients using Zenoh.',
    license='Apache-2.0',
    entry_points={
        'console_scripts': [
            'server_send_text = server_send_client.server_send_text:main',
        ],
    },
)
