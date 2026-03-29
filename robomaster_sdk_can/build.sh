#!/bin/bash
# Robomaster SDK CAN 编译脚本 - Linux/Jetson 平台

set -e

PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
BUILD_DIR="$PROJECT_ROOT/build"
OUTPUT_DIR="$PROJECT_ROOT/s1_vlm_robot/blackbox"

echo "============================================================================"
echo "🔧 RoboMaster CAN SDK 编译脚本"
echo "============================================================================"
echo "📂 项目路径: $PROJECT_ROOT"
echo "📂 输出路径: $OUTPUT_DIR"

# 创建编译目录
mkdir -p "$BUILD_DIR"
cd "$BUILD_DIR"

# CMake 配置
echo ""
echo "🔨 执行 CMake 配置..."
cmake -DCMAKE_BUILD_TYPE=Release ..

# 编译
echo ""
echo "⚙️  编译项目..."
make -j$(nproc)

# 创建输出目录
mkdir -p "$OUTPUT_DIR"

# 复制黑盒二进制文件
echo ""
echo "📦 复制编译产物..."
cp examples/s1_move "$OUTPUT_DIR/s1_move"
chmod +x "$OUTPUT_DIR/s1_move"

# 可选：复制其他示例程序
cp examples/run_vel "$OUTPUT_DIR/run_vel" 2>/dev/null || true
cp examples/read_enc "$OUTPUT_DIR/read_enc" 2>/dev/null || true
cp examples/move_gimbal "$OUTPUT_DIR/move_gimbal" 2>/dev/null || true
cp examples/threading "$OUTPUT_DIR/threading" 2>/dev/null || true

echo ""
echo "============================================================================"
echo "✅ 编译完成！"
echo "============================================================================"
echo "📂 黑盒驱动已放入: $OUTPUT_DIR/"
echo "   - s1_move (主控制程序)"
echo "   - run_vel, read_enc, move_gimbal (示例程序)"
echo ""
echo "💡 使用方法:"
echo "   ./s1_vlm_robot/blackbox/s1_move can1 --vx 0.5 --omega 0.2"
echo "============================================================================"
