from setuptools import setup

package_name = "ros2_zenoh_text_server"

setup(
    name=package_name,
    version="0.1.0",
    packages=[package_name],
    data_files=[
        ("share/ament_index/resource_index/packages", ["resource/" + package_name]),
        ("share/" + package_name, ["package.xml"]),
    ],
    install_requires=["setuptools"],
    zip_safe=True,
    maintainer="NVIDIA Communication",
    maintainer_email="user@example.com",
    description="ROS 2 Zenoh text demo (server)",
    license="Apache-2.0",
    entry_points={
        "console_scripts": [
            "text_receiver = ros2_zenoh_text_server.text_receiver_node:main",
        ],
    },
)
