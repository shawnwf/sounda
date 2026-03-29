from setuptools import setup, find_packages
import os
from glob import glob

package_name = 's1_vlm_robot'

setup(
    name=package_name,
    version='2.0.0',
    packages=find_packages(),
    package_data={
        's1_vlm_robot': ['blackbox/*'],
    },
    data_files=[
        ('share/ament_index/resource_index/packages', ['resource/' + package_name]),
        ('share/' + package_name, ['package.xml']),
        (os.path.join('share', package_name, 'launch'), glob('launch/*.launch.py')),
        (os.path.join('share', package_name, 'config'), glob('config/*.yaml')),
    ],
    install_requires=['setuptools'],
    zip_safe=True,
    maintainer='Jetson Developer',
    description='DJI S1 + VLA + SherpaONNX GPU 加速版 + 行为树',
    license='MIT',
    entry_points={
        'console_scripts':[
            # 核心节点
            'audio_node = s1_vlm_robot.nodes.audio_node:main',
            'vlm_parser_node = s1_vlm_robot.nodes.vlm_parser_node:main',
            's1_control_node = s1_vlm_robot.nodes.s1_control_node:main',
            # Qwen VLM 节点 (在线 API)
            'qwen_vlm_node = s1_vlm_robot.nodes.qwen_vlm_node:main',
            # Jetson 优化节点
            'gst_camera_node = s1_vlm_robot.nodes.gst_camera_node:main',
            'zero_copy_image = s1_vlm_robot.nodes.zero_copy_image:main',
            # 行为树节点 (新增)
            'behavior_tree_node = s1_vlm_robot.nodes.behavior_tree_node:main',
            'obstacle_detector = s1_vlm_robot.nodes.obstacle_detector:main',
        ],
    },
)