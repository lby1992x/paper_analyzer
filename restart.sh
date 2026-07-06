#!/bin/bash
# PaperAnalyzer 一键重启脚本

set -e

PROJECT_DIR="$(cd "$(dirname "$0")" && pwd)"

echo "========================================="
echo "  PaperAnalyzer - 一键重启"
echo "========================================="
echo ""

# 1. 停止旧服务
PORT=8000
if lsof -ti :$PORT &>/dev/null; then
    echo "[INFO] 正在停止旧服务..."
    kill $(lsof -ti :$PORT) 2>/dev/null
    sleep 2
    echo "[INFO] 旧服务已停止"
else
    echo "[INFO] 无需停止（端口 $PORT 空闲）"
fi

# 2. 启动
echo ""
exec "$PROJECT_DIR/run.sh"
