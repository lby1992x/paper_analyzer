#!/bin/bash
# PaperAnalyzer 一键启动脚本

set -e

PROJECT_DIR="$(cd "$(dirname "$0")" && pwd)"
BACKEND_DIR="$PROJECT_DIR/backend"

echo "========================================="
echo "  PaperAnalyzer - 论文 PDF 分析笔记生成器"
echo "========================================="
echo ""

# 检查 Python
if ! command -v python3 &> /dev/null; then
    echo "[ERROR] 未找到 python3，请先安装 Python 3.10+"
    exit 1
fi

echo "[INFO] Python: $(python3 --version)"

# 创建虚拟环境
if [ ! -d "$PROJECT_DIR/venv" ]; then
    echo "[INFO] 创建虚拟环境..."
    python3 -m venv "$PROJECT_DIR/venv"
fi

# 激活虚拟环境
source "$PROJECT_DIR/venv/bin/activate"

# 安装依赖
echo "[INFO] 安装依赖..."
pip install -r "$BACKEND_DIR/requirements.txt" -q

# 创建必要目录
mkdir -p "$PROJECT_DIR/uploads" "$PROJECT_DIR/outputs"

echo ""
echo "[INFO] 启动服务..."
echo "[INFO] 访问地址: http://localhost:8000"
echo "[INFO] API 文档: http://localhost:8000/docs"
echo ""

# 启动 FastAPI
cd "$BACKEND_DIR"
python3 main.py
