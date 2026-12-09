from setuptools import setup

package_name = 'ai_response'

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
    description='Receive OpenClaw text responses and publish to ROS 2',
    license='Apache-2.0',
    entry_points={
        'console_scripts': [
            'ai_response = ai_response.ai_response:main',
        ],
    },
)
