#!/bin/bash
# S1 VLM 机器人启动脚本
# 使用 Bailian Coding Plan API

echo "========================================"
echo "S1 VLM 机器人启动脚本"
echo "========================================"

# 检查 API 代理服务
echo ""
echo "检查 API 代理服务 (localhost:8080)..."

if curl -s http://localhost:8080/health > /dev/null 2>&1; then
    echo "✅ API 代理服务运行中"
else
    echo "❌ API 代理服务未运行"
    echo "   请先启动 Bailian Coding Plan API 代理服务"
    exit 1
fi

echo ""
echo "========================================"
echo "启动 ROS2 机器人..."
echo "========================================"

# 启动ROS2
cd /home/shawn/Documents/sounda/ros2_ws
source install/setup.bash
ros2 launch s1_vlm_robot s1_vlm_robot_qwen.launch.py