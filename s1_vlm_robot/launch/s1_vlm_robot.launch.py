import os
from launch import LaunchDescription
from launch_ros.actions import Node
from launch.actions import IncludeLaunchDescription
from launch.launch_description_sources import PythonLaunchDescriptionSource
from ament_index_python.packages import get_package_share_directory

def generate_launch_description():
    # 💡 GPU 优化配置
    audio_node = Node(
        package='s1_vlm_robot', 
        executable='audio_node', 
        output='screen',
        # 环境变量优化
        env={
            'OMP_NUM_THREADS': '6',      # OpenMP 线程数 (ASR 用)
            'CUDA_LAUNCH_BLOCKING': '1'  # GPU 同步执行
        }
    )
    
    parser_node = Node(package='s1_vlm_robot', executable='vlm_parser_node', output='screen')
    control_node = Node(package='s1_vlm_robot', executable='s1_control_node', output='screen')

    return LaunchDescription([
        audio_node,
        parser_node,
        control_node
    ])
