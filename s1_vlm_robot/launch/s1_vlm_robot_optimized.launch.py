#!/usr/bin/env python3
"""
S1 VLM 机器人启动文件 - Jetson 优化版
包含所有 5 项硬件加速优化:
1. TensorRT 模型加速
2. DLA 深度学习加速器
3. 动态线程配置
4. GStreamer 硬件编解码
5. Zero-Copy 共享内存

使用方法:
    ros2 launch s1_vlm_robot s1_vlm_robot_optimized.launch.py
"""

import os
from launch import LaunchDescription
from launch_ros.actions import Node
from launch.actions import DeclareLaunchArgument, OpaqueFunction
from launch.substitutions import LaunchConfiguration
from ament_index_python.packages import get_package_share_directory


def launch_setup(context, *args, **kwargs):
    """动态启动配置"""
    
    # 获取启动参数
    use_optimized = LaunchConfiguration('use_optimized').perform(context)
    use_optimized = use_optimized.lower() == 'true'
    
    camera_type = LaunchConfiguration('camera_type').perform(context)
    use_nvmm = LaunchConfiguration('use_nvmm').perform(context).lower() == 'true'
    
    # 环境变量优化
    optimized_env = {
        # CUDA 优化
        'CUDA_VISIBLE_DEVICES': '0',
        'CUDA_LAUNCH_BLOCKING': '0',  # 异步执行提高吞吐量
        'CUDA_MAX_ACTIVE_REGIONS': '32',
        
        # TensorRT 优化
        'TENSORRT_MAX_WORKSPACE_SIZE': '2147483648',  # 2GB
        
        # OpenMP 优化
        'OMP_NUM_THREADS': '6',
        'OMP_SCHEDULE': 'dynamic',
        
        # Jetson 特定优化
        'NVBUF_MEM_TYPE': 'NVBUF_MEM_CUDA_DEVICE',
    }
    
    nodes = []
    
    # 1. GStreamer 摄像头节点 (优化 4: GStreamer 硬件编解码)
    if use_optimized:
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
            env=optimized_env if use_optimized else None,
        )
        nodes.append(camera_node)
    else:
        # 使用标准摄像头节点 (如果 ros2_nanollm 提供)
        pass
    
    # 2. Audio 节点 (优化 1, 2, 3: TensorRT + DLA + 动态线程)
    audio_node = Node(
        package='s1_vlm_robot',
        executable='audio_node',
        name='audio_node',
        output='screen',
        env=optimized_env if use_optimized else None,
    )
    nodes.append(audio_node)
    
    # 3. VLM Parser 节点
    parser_node = Node(
        package='s1_vlm_robot',
        executable='vlm_parser_node',
        name='vlm_parser_node',
        output='screen',
    )
    nodes.append(parser_node)
    
    # 4. S1 Control 节点
    control_node = Node(
        package='s1_vlm_robot',
        executable='s1_control_node',
        name='s1_control_node',
        output='screen',
    )
    nodes.append(control_node)
    
    # 5. Zero-Copy 图像桥接器 (优化 5: Zero-Copy 共享内存)
    if use_optimized:
        zero_copy_node = Node(
            package='s1_vlm_robot',
            executable='zero_copy_image',
            name='zero_copy_image',
            output='screen',
            parameters=[{
                'node_name': 'camera_bridge',
                'shm_name': 'camera_raw',
                'width': 640,
                'height': 480,
            }],
        )
        nodes.append(zero_copy_node)
    
    return nodes


def generate_launch_description():
    return LaunchDescription([
        # 启动参数声明
        DeclareLaunchArgument(
            'use_optimized',
            default_value='true',
            description='是否使用 Jetson 优化模式'
        ),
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
        
        # 动态启动
        OpaqueFunction(function=launch_setup),
    ])