from launch import LaunchDescription
from launch.actions import ExecuteProcess, TimerAction, DeclareLaunchArgument
from launch.conditions import IfCondition
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node


def generate_launch_description():

    # ==========================================
    # CONFIGURATION
    # ==========================================

    enable_viewer = LaunchConfiguration("viewer")

    viewer_arg = DeclareLaunchArgument(
        "viewer",
        default_value="true",
        description="Enable OpenCV video viewer"
    )

    # ==========================================
    # 1. ZENOH ROUTER
    # ==========================================

    zenoh_router = ExecuteProcess(
        cmd=[
            "zenohd",
            "-l",
            "tcp/0.0.0.0:7447"
        ],
        output="screen"
    )

    # ==========================================
    # 2. TEXT RECEIVER
    # ==========================================

    text_receiver = Node(
        package="ros2_zenoh_text_server",
        executable="text_receiver",
        name="text_receiver",
        output="screen"
    )

    # ==========================================
    # 3. IMAGE RECEIVER
    # ==========================================

    image_receiver = Node(
        package="ros2_zenoh_image_server",
        executable="image_receiver",
        output="screen",
        parameters=[
            {"display": False}
        ]
    )

    # ==========================================
    # 4. VIDEO RECEIVER
    # ==========================================

    video_receiver = Node(
        package="ros2_zenoh_video_server",
        executable="video_receiver",
        output="screen"
    )

    # ==========================================
    # 5. VIDEO VIEWER (OPTIONAL)
    # ==========================================

    # video_viewer = Node(
    #     package="ros2_zenoh_video_server",
    #     executable="video_viewer",
    #     output="screen",
    #     condition=IfCondition(enable_viewer)
    # )

    # ==========================================
    # 6. OPENCLAW TUI
    # ==========================================

    openclaw_tui = ExecuteProcess(
        cmd=[
            "gnome-terminal",
            "--",
            "openclaw",
            "tui"
        ],
        output="screen"
    )

    # ==========================================
    # 7. AI REQUEST NODE
    # ==========================================

    ai_request_node = Node(
        package="ai_request_node",
        executable="ai_request_node",
        name="ai_request_node",
        output="screen"
    )

    # ==========================================
    # 8. AI RESPONSE NODE
    # ==========================================

    ai_response = Node(
        package="ai_response",
        executable="ai_response",
        name="ai_response",
        output="screen"
    )

    # ==========================================
    # 9. SERVER SEND TEXT
    # ==========================================

    server_send_text = Node(
        package="server_send_client",
        executable="server_send_text",
        name="server_send_text",
        output="screen"
    )

    # ==========================================
    # START RECEIVERS AFTER ROUTER
    # ==========================================

    start_receivers = TimerAction(
        period=3.0,
        actions=[
            text_receiver,
            image_receiver,
            video_receiver,
            # video_viewer
        ]
    )

    # ==========================================
    # START OPENCLAW TUI
    # ==========================================

    start_openclaw = TimerAction(
        period=3.0,
        actions=[
            openclaw_tui
        ]
    )

    # ==========================================
    # START AI NODES
    # ==========================================

    start_ai = TimerAction(
        period=5.0,
        actions=[
            ai_request_node,
            ai_response,
            server_send_text
        ]
    )

    # ==========================================
    # LAUNCH DESCRIPTION
    # ==========================================

    return LaunchDescription([
        viewer_arg,
        zenoh_router,
        start_receivers,
        start_openclaw,
        start_ai
    ])