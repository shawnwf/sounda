#!/usr/bin/env bash
# 一键下载所有 AI 模型的脚本
# 包括: Sherpa-ONNX 音频 + VILA VLM

set -e

PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

echo "============================================================================"
echo "🔥 RoboMaster S1 所有模型下载器"
echo "============================================================================"
echo "项目路径: $PROJECT_ROOT"
echo ""

# 检查网络连接
echo "⚙️  检查网络连接..."
if ! ping -c 1 huggingface.co &> /dev/null; then
    echo "⚠️  警告: 无法连接到 HuggingFace"
    echo "   请检查网络连接，确保能访问 huggingface.co"
    echo "   如果网络很慢，可以使用镜像:"
    echo "   export HF_ENDPOINT=https://hf-mirror.com"
    exit 1
fi

echo "✅ 网络连接正常"
echo ""

# 下载 Sherpa-ONNX 模型
echo "📥 第一步: 下载 Sherpa-ONNX 音频模型..."
python3 "$PROJECT_ROOT/s1_vlm_robot/scripts/download_audio_models.py"

if [ $? -ne 0 ]; then
    echo "❌ 音频模型下载失败，请检查网络连接"
    exit 1
fi

echo ""

# 下载 VILA VLM 模型
echo "📥 第二步: 下载 VILA VLM 视觉语言模型..."
python3 "$PROJECT_ROOT/s1_vlm_robot/scripts/download_vila_models.py"

if [ $? -ne 0 ]; then
    echo "❌ VLM 模型下载失败"
    exit 1
fi

echo ""
echo "============================================================================"
echo "✅ 所有模型下载完成！"
echo "============================================================================"
du -sh "$PROJECT_ROOT/models"
echo ""
echo "📂 模型目录:"
tree "$PROJECT_ROOT/models" -L 2 -h 2>/dev/null || find "$PROJECT_ROOT/models" -type d -o -type f | head -20
echo ""
echo "💡 下一步:"
echo "   1. 编译 RoboMaster 驱动:"
echo "      cd $PROJECT_ROOT/robomaster_sdk_can && bash build.sh"
echo "   2. 在 Jetson 上启动系统:"
echo "      ros2 launch s1_vlm_robot s1_vlm_robot.launch.py"
echo "============================================================================"
