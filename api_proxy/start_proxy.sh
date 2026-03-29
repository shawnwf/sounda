#!/bin/bash
# Bailian Coding Plan API 代理服务启动脚本

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

echo "========================================"
echo "Bailian Coding Plan API 代理服务"
echo "========================================"

# 加载.env文件
if [ -f "$SCRIPT_DIR/.env" ]; then
    export $(grep -v '^#' "$SCRIPT_DIR/.env" | xargs)
    echo "配置已从 .env 文件加载"
fi

check_api_key() {
    if [ -n "$BAILIAN_API_KEY" ] && [ "$BAILIAN_API_KEY" != "your-api-key-here" ]; then
        echo "API Key: 已配置"
        return 0
    else
        echo ""
        echo "ERROR: API Key 未配置!"
        echo ""
        echo "请编辑 api_proxy/.env 文件，设置你的 API Key:"
        echo "  BAILIAN_API_KEY=your-actual-api-key"
        echo ""
        return 1
    fi
}

check_port() {
    if lsof -i:8080 > /dev/null 2>&1; then
        echo "ERROR: 端口 8080 已被占用"
        lsof -i:8080
        return 1
    fi
    return 0
}

if ! check_api_key; then
    exit 1
fi

if ! check_port; then
    exit 1
fi

echo ""
echo "启动 API 代理服务..."
echo ""

python3 bailian_proxy.py "$@"