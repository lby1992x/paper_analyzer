# PaperAnalyzer - 论文 PDF 分析笔记生成器

上传论文 PDF，自动解析核心内容，生成结构化的 Markdown 分析笔记。

## 功能

- 📄 **PDF 上传解析**：支持拖拽上传，自动提取全文和元数据
- 🧠 **双模式分析**：
  - **规则提取**：纯本地分析，无需联网，通过正则和启发式规则提取论文结构
  - **LLM 分析**：调用大模型 API 进行智能分析总结，支持 OpenAI / Ollama 等
- 📝 **结构化输出**：包含标题、作者、摘要、核心观点、方法、图表、创新点、局限性、结论
- 👀 **实时预览**：在线预览渲染后的 Markdown，支持源码/预览切换
- 💾 **下载导出**：一键下载 .md 文件，复制到剪贴板

## 快速开始

### 环境要求

- Python 3.7+
- pip

### 一键启动

```bash
cd paper_analyzer
chmod +x run.sh
./run.sh
```

然后访问 **http://localhost:8000**

### 手动启动

```bash
cd paper_analyzer/backend
pip install -r requirements.txt
python main.py
```

## 使用说明

1. **上传论文**：拖拽或点击上传 PDF 文件
2. **选择模式**：
   - 规则提取：点击「开始分析」即可
   - LLM 分析：切换模式 → 配置 API Key/BaseURL/模型 → 点击分析
3. **查看结果**：分析完成后预览 Markdown 笔记
4. **导出**：点击「下载 .md」或「复制」按钮

### 重启服务

如果 8000 端口被占用，先释放端口再重新启动：

```bash
# 停止当前服务（终端按 Ctrl+C，或直接 kill）
lsof -i :8000          # 查看占用端口的进程
kill <PID>             # 停止占用进程

# 重新启动
./run.sh
```

## 项目结构

```
paper_analyzer/
├── backend/
│   ├── main.py              # FastAPI 入口
│   ├── pdf_parser.py        # PDF 文本提取
│   ├── rule_extractor.py    # 规则提取引擎
│   ├── llm_analyzer.py      # LLM 分析模块
│   ├── markdown_generator.py # Markdown 生成器
│   ├── models.py            # 数据模型
│   ├── config.py            # 配置管理
│   └── requirements.txt     # Python 依赖
├── frontend/
│   ├── index.html           # 前端页面
│   ├── style.css            # 样式
│   └── app.js               # 前端逻辑
├── uploads/                 # PDF 上传目录
├── outputs/                 # Markdown 输出目录
├── run.sh                   # 启动脚本
└── README.md
```

## API 接口

| 方法 | 路径 | 说明 |
|------|------|------|
| POST | `/api/upload` | 上传 PDF |
| POST | `/api/analyze/{file_id}` | 分析论文 |
| GET  | `/api/download/{file_id}` | 下载 Markdown |
| GET  | `/api/health` | 健康检查 |

## License

MIT
