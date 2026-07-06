"""应用配置文件"""

import os
from pathlib import Path

# 项目根目录
BASE_DIR = Path(__file__).resolve().parent.parent

# 上传目录
UPLOAD_DIR = BASE_DIR / "uploads"
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

# 输出目录
OUTPUT_DIR = BASE_DIR / "outputs"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

# 会话持久化目录
SESSIONS_DIR = BASE_DIR / "sessions"
SESSIONS_DIR.mkdir(parents=True, exist_ok=True)

# 服务配置
HOST = os.getenv("HOST", "0.0.0.0")
PORT = int(os.getenv("PORT", "8000"))

# 文件上传限制 (32MB)
MAX_UPLOAD_SIZE = 32 * 1024 * 1024

# LLM 默认配置 (DeepSeek)
DEFAULT_LLM_CONFIG = {
    "api_key": os.getenv("DEEPSEEK_API_KEY", os.getenv("OPENAI_API_KEY", "")),
    "base_url": os.getenv("DEEPSEEK_BASE_URL", "https://api.deepseek.com/v1"),
    "model": os.getenv("DEEPSEEK_MODEL", "deepseek-chat"),
    "temperature": 0.3,
    "max_tokens": 4096,
}

# LLM 请求超时 (秒) — DeepSeek 生成大 JSON 可能很慢
LLM_TIMEOUT = 300

# PDF 最大处理页数 (超过则截断，LLM 模式下限制上下文长度)
MAX_PDF_PAGES = 100

# 日志级别
LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO")
