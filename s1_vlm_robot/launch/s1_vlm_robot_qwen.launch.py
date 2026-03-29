#!/usr/bin/env python3
"""
S1 VLM 机器人启动文件 - 行为树版本

架构:
  摄像头 → 障碍物检测 → 行为树 → 底盘控制
     ↓         ↓           ↓
  Qwen VLM → VLM Parser → /behavior_task
     ↓
  语音交互 (Audio Node)

优先级: 避障 > 任务执行 > 自主行为

前置要求:
1. API 代理服务运行中 (localhost:8080)
2. 安装依赖: pip install py-trees ultralytics
"""

import os
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch_ros.actions import Node
from launch.actions import DeclareLaunchArgument, OpaqueFunction
from launch.substitutions import LaunchConfiguration


def launch_setup(context, *args, **kwargs):
    """动态启动配置"""
    
    camera_type = LaunchConfiguration('camera_type').perform(context)
    use_nvmm = LaunchConfiguration('use_nvmm').perform(context).lower() == 'true'
    use_gst_camera = LaunchConfiguration('use_gst_camera').perform(context).lower() == 'true'
    use_behavior_tree = LaunchConfiguration('use_behavior_tree').perform(context).lower() == 'true'
    use_obstacle_detection = LaunchConfiguration('use_obstacle_detection').perform(context).lower() == 'true'
    
    nodes = []

    # 1. 摄像头节点
    if use_gst_camera:
        camera_node = Node(
            package='s1_vlm_robot',
            executable='gst_camera_node',
            name='gst_camera_node',
            output='screen',
            parameters=[{
                'camera_type': camera_type,
                'width': 640,
                'height': 480,
                'framerate': 30,
                'use_nvmm': use_nvmm,
            }],
        )
        nodes.append(camera_node)
    
    # 2. 障碍物检测节点 (YOLO)
    if use_obstacle_detection:
        obstacle_node = Node(
            package='s1_vlm_robot',
            executable='obstacle_detector',
            name='obstacle_detector',
            output='screen',
            parameters=[{
                'model': 'yolov8n.pt',
                'confidence_threshold': 0.5,
                'distance_threshold': 0.5,
                'use_gpu': True,
            }],
        )
        nodes.append(obstacle_node)
    
    # 3. 行为树节点
    if use_behavior_tree:
        behavior_tree_node = Node(
            package='s1_vlm_robot',
            executable='behavior_tree_node',
            name='behavior_tree_node',
            output='screen',
            parameters=[{
                'tick_rate': 10.0,
                'obstacle_distance_threshold': 0.5,
            }],
        )
        nodes.append(behavior_tree_node)
    
    # 4. Qwen VLM 节点
    qwen_node = Node(
        package='s1_vlm_robot',
        executable='qwen_vlm_node',
        name='qwen_vlm_node',
        output='screen',
        parameters=[{
            'model': 'qwen3.5-plus',
            'image_quality': 70,
            'api_endpoint': 'http://localhost:8080/v1/chat/completions',
        }],
    )
    nodes.append(qwen_node)
    
    # 5. Audio 节点
    audio_node = Node(
        package='s1_vlm_robot',
        executable='audio_node',
        name='audio_node',
        output='screen',
        parameters=[{
            'wake_words': ['sounda', 'songda', 'sangda', '桑打', '桑大', '桑达', '桑答', '丧打', '丧达', '丧答'],
            'audio_device': 33,
            'sample_rate': 16000,
            'channels': 2,
            'enable_interrupt': True,
            'wait_timeout': 10.0,
        }],
    )
    nodes.append(audio_node)
    
    # 7. VLM Parser 节点
    parser_node = Node(
        package='s1_vlm_robot',
        executable='vlm_parser_node',
        name='vlm_parser_node',
        output='screen',
    )
    nodes.append(parser_node)
    
    # 8. S1 Control 节点 (CAN 驱动)
    control_node = Node(
        package='s1_vlm_robot',
        executable='s1_control_node',
        name='s1_control_node',
        output='screen',
    )
    nodes.append(control_node)
    
    return nodes


def generate_launch_description():
    return LaunchDescription([
        DeclareLaunchArgument(
            'camera_type',
            default_value='csi',
            description='摄像头类型：csi 或 usb'
        ),
        DeclareLaunchArgument(
            'use_nvmm',
            default_value='true',
            description='是否使用 NVMM 硬件加速'
        ),
        DeclareLaunchArgument(
            'use_gst_camera',
            default_value='true',
            description='是否使用 GStreamer 摄像头'
        ),
        DeclareLaunchArgument(
            'use_behavior_tree',
            default_value='true',
            description='是否启用行为树'
        ),
        DeclareLaunchArgument(
            'use_obstacle_detection',
            default_value='true',
            description='是否启用障碍物检测'
        ),
        OpaqueFunction(function=launch_setup),
    ])