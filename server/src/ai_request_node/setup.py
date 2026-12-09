from setuptools import find_packages, setup

package_name = 'ai_request_node'

setup(
    name=package_name,
    version='0.0.1',

    packages=find_packages(exclude=['test']),

    data_files=[
        (
            'share/ament_index/resource_index/packages',
            ['resource/' + package_name]
        ),
        (
            'share/' + package_name,
            ['package.xml']
        ),
    ],

    install_requires=['setuptools'],

    zip_safe=True,

    maintainer='knn',
    maintainer_email='knn@example.com',

    description='ROS 2 request interface for OpenClaw',

    license='Apache-2.0',

    entry_points={
        'console_scripts': [
            'ai_request_node = ai_request_node.request_node:main',
        ],
    },
)