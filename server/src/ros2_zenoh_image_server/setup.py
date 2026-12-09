from setuptools import setup

package_name = 'ros2_zenoh_image_server'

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
    maintainer='knn',
    maintainer_email='knn@example.com',
    description='ROS 2 Zenoh JPEG image receiver with ACK and ROS 2 publishing.',
    license='Apache-2.0',
    tests_require=['pytest'],
    entry_points={
        'console_scripts': [
            'image_receiver = ros2_zenoh_image_server.image_receiver_node:main',
        ],
    },
)
