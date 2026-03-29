#!/usr/bin/env bash
# 项目结构验证脚本

set -e

PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

echo "============================================================================"
echo "📋 RoboMaster S1 项目结构验证"
echo "============================================================================"
echo "项目路径: $PROJECT_ROOT"
echo ""

# 颜色定义
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

check_file() {
    if [ -f "$1" ]; then
        echo -e "${GREEN}✅${NC} $1"
        return 0
    else
        echo -e "${RED}❌${NC} $1"
        return 1
    fi
}

check_dir() {
    if [ -d "$1" ]; then
        echo -e "${GREEN}✅${NC} $1/"
        return 0
    else
        echo -e "${RED}❌${NC} $1/" 
        return 1
    fi
}

echo -e "${YELLOW}📂 核心项目文件${NC}"
check_dir "$PROJECT_ROOT/s1_vlm_robot"
check_dir "$PROJECT_ROOT/robomaster_sdk_can"
check_dir "$PROJECT_ROOT/models"

echo ""
echo -e "${YELLOW}📦 s1_vlm_robot 项目文件${NC}"
check_file "$PROJECT_ROOT/s1_vlm_robot/setup.py"
check_file "$PROJECT_ROOT/s1_vlm_robot/package.xml"
check_file "$PROJECT_ROOT/s1_vlm_robot/CMakeLists.txt"

echo ""
echo -e "${YELLOW}🐍 Python 节点文件${NC}"
check_file "$PROJECT_ROOT/s1_vlm_robot/s1_vlm_robot/nodes/audio_node.py"
check_file "$PROJECT_ROOT/s1_vlm_robot/s1_vlm_robot/nodes/vlm_parser_node.py"
check_file "$PROJECT_ROOT/s1_vlm_robot/s1_vlm_robot/nodes/s1_control_node.py"
check_file "$PROJECT_ROOT/s1_vlm_robot/s1_vlm_robot/__init__.py"
check_file "$PROJECT_ROOT/s1_vlm_robot/s1_vlm_robot/nodes/__init__.py"

echo ""
echo -e "${YELLOW}🚀 启动和配置文件${NC}"
check_file "$PROJECT_ROOT/s1_vlm_robot/launch/s1_vlm_robot.launch.py"
check_file "$PROJECT_ROOT/s1_vlm_robot/config/vlm_prompt.yaml"

echo ""
echo -e "${YELLOW}📥 模型下载脚本${NC}"
check_file "$PROJECT_ROOT/s1_vlm_robot/scripts/download_audio_models.py"
check_file "$PROJECT_ROOT/s1_vlm_robot/scripts/download_vila_models.py"
check_file "$PROJECT_ROOT/download_all_models.sh"

echo ""
echo -e "${YELLOW}🔧 编译和部署${NC}"
check_file "$PROJECT_ROOT/robomaster_sdk_can/build.sh"
check_file "$PROJECT_ROOT/robomaster_sdk_can/build.bat"
check_file "$PROJECT_ROOT/BUILD_AND_DEPLOY_GUIDE.md"
check_file "$PROJECT_ROOT/QUICK_START.md"

echo ""
echo -e "${YELLOW}📂 RoboMaster SDK 文件${NC}"
check_dir "$PROJECT_ROOT/robomaster_sdk_can/src"
check_dir "$PROJECT_ROOT/robomaster_sdk_can/include"
check_dir "$PROJECT_ROOT/robomaster_sdk_can/examples"
check_file "$PROJECT_ROOT/robomaster_sdk_can/CMakeLists.txt"
check_file "$PROJECT_ROOT/robomaster_sdk_can/examples/s1_move.cpp"
check_file "$PROJECT_ROOT/robomaster_sdk_can/examples/run_vel.cpp"

echo ""
echo -e "${YELLOW}⚙️ 黑盒驱动存放位置${NC}"
check_dir "$PROJECT_ROOT/s1_vlm_robot/blackbox"
echo -e "${YELLOW}   (编译后的黑盒驱动将存放在此处)${NC}"

echo ""
echo "============================================================================"
echo -e "${GREEN}✅ 项目结构基本完整！${NC}"
echo "============================================================================"

echo ""
echo "📊 项目统计:"
echo "  Python 文件数: $(find "$PROJECT_ROOT/s1_vlm_robot" -name "*.py" | wc -l)"
echo "  C++ 文件数: $(find "$PROJECT_ROOT/robomaster_sdk_can" -name "*.cpp" -o -name "*.hpp" | wc -l)"
echo "  文档文件数: $(find "$PROJECT_ROOT" -maxdepth 1 -name "*.md" | wc -l)"

echo ""
echo "🎯 后续步骤:"
echo ""
echo "1️⃣  编译 RoboMaster 驱动 (选择一个):"
echo ""
echo "    Linux/Jetson:"
echo "    cd '$PROJECT_ROOT/robomaster_sdk_can' && bash build.sh"
echo ""
echo "    Windows:"
echo "    cd '$PROJECT_ROOT\robomaster_sdk_can' && build.bat"
echo ""
echo "2️⃣ 下载所有 AI 模型:"
echo ""
echo "    bash '$PROJECT_ROOT/download_all_models.sh'"
echo ""
echo "3️⃣  在 Jetson 上启动系统:"
echo ""
echo "    ros2 launch s1_vlm_robot s1_vlm_robot.launch.py"
echo ""
echo "============================================================================"
echo "📖 详细文档:"
echo "   - BUILD_AND_DEPLOY_GUIDE.md (完整部署指南)"
echo "   - QUICK_START.md (快速开始)"
echo "   - 声波.md (架构设计文档)"
echo "============================================================================"
