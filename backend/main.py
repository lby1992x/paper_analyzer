"""FastAPI 后端入口：定义路由和启动配置"""

from __future__ import annotations

import json
import logging
import os
import time
import uuid
from datetime import datetime
from pathlib import Path

from fastapi import FastAPI, File, UploadFile, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from config import (
    UPLOAD_DIR,
    OUTPUT_DIR,
    SESSIONS_DIR,
    HOST,
    PORT,
    MAX_UPLOAD_SIZE,
    LOG_LEVEL,
)
from models import (
    AnalyzeRequest,
    AnalyzeResponse,
    UploadResponse,
    ChatRequest,
    ChatResponse,
    TaskNameRequest,
    PaperAnalysis,
)
from pdf_parser import PDFDocument, count_pages
from llm_analyzer import LLMAnalyzer, LLMAnalysisError
from markdown_generator import generate_markdown, save_markdown

# 配置日志
logging.basicConfig(
    level=getattr(logging, LOG_LEVEL),
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)

app = FastAPI(
    title="PaperAnalyzer API",
    description="论文 PDF 解析与 Markdown 笔记生成服务",
    version="3.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

frontend_dir = Path(__file__).resolve().parent.parent / "frontend"
if frontend_dir.exists():
    app.mount("/static", StaticFiles(directory=str(frontend_dir)), name="static")

# 内存索引 + 磁盘持久化
file_index: dict[str, dict] = {}


def _load_sessions():
    """启动时从磁盘恢复历史会话"""
    if not SESSIONS_DIR.exists():
        return
    for f in SESSIONS_DIR.glob("*.json"):
        try:
            data = json.loads(f.read_text(encoding="utf-8"))
            sid = data.get("session_id", f.stem)
            file_index[sid] = {
                "filepath": data.get("filepath", ""),
                "filename": data.get("filename", ""),
                "original_name": data.get("original_name", ""),
                "task_name": data.get("task_name", ""),
                "pages": data.get("pages", 0),
                "paper_text": data.get("paper_text", ""),
                "markdown": data.get("markdown", ""),
                "chat_history": data.get("chat_history", []),
                "analyzed_at": data.get("analyzed_at", ""),
            }
        except Exception as e:
            logger.warning(f"Failed to load session {f.name}: {e}")
    logger.info(f"Loaded {len(file_index)} sessions from disk")


_load_sessions()


def _save_session(file_id: str):
    """将当前会话持久化到磁盘"""
    info = file_index.get(file_id)
    if not info:
        return
    SESSIONS_DIR.mkdir(parents=True, exist_ok=True)
    data = {
        "session_id": file_id,
        "filepath": info.get("filepath", ""),
        "filename": info.get("filename", ""),
        "original_name": info.get("original_name", ""),
        "task_name": info.get("task_name", ""),
        "pages": info.get("pages", 0),
        "paper_text": info.get("paper_text", ""),
        "markdown": info.get("markdown", ""),
        "chat_history": info.get("chat_history", []),
        "analyzed_at": info.get("analyzed_at", datetime.now().isoformat()),
    }
    session_file = SESSIONS_DIR / f"{file_id}.json"
    session_file.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def get_upload_path(file_id: str, original_filename: str) -> Path:
    return UPLOAD_DIR / f"{file_id}_{original_filename}"


def get_output_path(file_id: str, original_filename: str) -> Path:
    stem = Path(original_filename).stem
    return OUTPUT_DIR / f"{file_id}_{stem}_analysis.md"


@app.get("/api/health")
async def health_check():
    return {"status": "ok", "service": "PaperAnalyzer"}


@app.post("/api/upload", response_model=UploadResponse)
async def upload_pdf(file: UploadFile = File(...)):
    """上传 PDF 文件"""
    if not file.filename or not file.filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="仅支持 PDF 文件")

    file_id = uuid.uuid4().hex[:12]
    safe_filename = file.filename.replace("/", "_").replace("\\", "_")
    file_path = get_upload_path(file_id, safe_filename)

    try:
        content = await file.read()
        if len(content) > MAX_UPLOAD_SIZE:
            raise HTTPException(status_code=413, detail=f"文件过大，最大支持 {MAX_UPLOAD_SIZE // 1024 // 1024}MB")
        file_path.write_bytes(content)
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"File save error: {e}")
        raise HTTPException(status_code=500, detail=f"文件保存失败: {e}")

    try:
        pages = count_pages(file_path)
    except Exception as e:
        logger.warning(f"Failed to count pages: {e}")
        pages = 0

    paper_text = ""
    try:
        pdf_doc = PDFDocument(file_path)
        pdf_doc.open()
        paper_text = pdf_doc.extract_clean_text()
        pdf_doc.close()
    except Exception as e:
        logger.warning(f"Failed to extract text during upload: {e}")

    file_index[file_id] = {
        "filepath": str(file_path),
        "filename": safe_filename,
        "original_name": file.filename,
        "task_name": "",
        "pages": pages,
        "paper_text": paper_text,
        "markdown": "",
        "chat_history": [],
        "analyzed_at": "",
    }

    logger.info(f"Uploaded: {file.filename} (id={file_id}, pages={pages})")
    return UploadResponse(
        success=True,
        file_id=file_id,
        filename=file.filename,
        page_count=pages,
    )


@app.post("/api/analyze/{file_id}", response_model=AnalyzeResponse)
async def analyze_pdf(file_id: str, request: AnalyzeRequest = None):
    """LLM 分析 PDF 文件"""
    if request is None:
        request = AnalyzeRequest()

    info = file_index.get(file_id)
    if not info:
        raise HTTPException(status_code=404, detail="文件未找到，请先上传")

    file_path = Path(info["filepath"])
    if not file_path.exists():
        raise HTTPException(status_code=404, detail="文件已被清理，请重新上传")

    start_time = time.time()

    try:
        pdf_doc = PDFDocument(file_path)
        pdf_doc.open()
        text = pdf_doc.extract_clean_text()
        title_hint = pdf_doc.get_title_from_metadata()
        author_hint = pdf_doc.get_author_from_metadata()
        pdf_doc.close()

        if not text.strip():
            return AnalyzeResponse(
                success=False,
                filename=info["original_name"],
                error="PDF 无法提取文本内容，可能是扫描件或加密文件",
            )

        info["paper_text"] = text

        llm_config = request.llm_config
        analyzer = LLMAnalyzer(config=llm_config if llm_config else None)
        analysis = await analyzer.analyze(text, title_hint, author_hint)

        elapsed = time.time() - start_time

        markdown = generate_markdown(
            analysis=analysis,
            filename=info["original_name"],
            elapsed=elapsed,
        )

        output_path = get_output_path(file_id, info["original_name"])
        save_markdown(markdown, output_path)

        info["markdown"] = markdown
        info["analyzed_at"] = datetime.now().isoformat()
        _save_session(file_id)

        logger.info(
            f"Analyzed: {info['original_name']} "
            f"(mode=llm, elapsed={elapsed:.2f}s)"
        )

        return AnalyzeResponse(
            success=True,
            filename=info["original_name"],
            markdown=markdown,
            analysis=analysis,
            elapsed_seconds=round(elapsed, 2),
        )

    except LLMAnalysisError as e:
        elapsed = time.time() - start_time
        logger.error(f"LLM analysis error: {e}")
        return AnalyzeResponse(
            success=False,
            filename=info.get("original_name", ""),
            error=f"LLM 分析失败：{e}",
            elapsed_seconds=round(elapsed, 2),
        )
    except Exception as e:
        elapsed = time.time() - start_time
        logger.exception(f"Analysis error: {e}")
        return AnalyzeResponse(
            success=False,
            filename=info.get("original_name", ""),
            error=str(e),
            elapsed_seconds=round(elapsed, 2),
        )


@app.post("/api/chat/{file_id}", response_model=ChatResponse)
async def chat_about_paper(file_id: str, request: ChatRequest):
    """基于论文内容进行问答"""
    info = file_index.get(file_id)
    if not info:
        raise HTTPException(status_code=404, detail="文件未找到，请先上传并分析")

    paper_text = info.get("paper_text", "")
    if not paper_text:
        file_path = Path(info["filepath"])
        if file_path.exists():
            try:
                pdf_doc = PDFDocument(file_path)
                pdf_doc.open()
                paper_text = pdf_doc.extract_clean_text()
                pdf_doc.close()
                info["paper_text"] = paper_text
            except Exception as e:
                logger.error(f"Failed to re-extract text: {e}")

    if not paper_text:
        return ChatResponse(success=False, error="无法读取论文文本，请重新上传文件")

    try:
        llm_config = request.llm_config
        analyzer = LLMAnalyzer(config=llm_config if llm_config else None)
        answer = await analyzer.chat(paper_text, request.question)

        # 记录问答历史
        chat_entry = {
            "question": request.question,
            "answer": answer,
            "timestamp": datetime.now().isoformat(),
        }
        if "chat_history" not in info:
            info["chat_history"] = []
        info["chat_history"].append(chat_entry)
        _save_session(file_id)

        logger.info(f"Chat for file={file_id}, question='{request.question[:50]}...'")

        return ChatResponse(success=True, answer=answer)
    except LLMAnalysisError as e:
        logger.error(f"Chat error: {e}")
        return ChatResponse(success=False, error=f"问答失败：{e}")
    except Exception as e:
        logger.exception(f"Chat error: {e}")
        return ChatResponse(success=False, error=str(e))


# ===== 历史记录 API =====

@app.get("/api/sessions")
async def list_sessions():
    """列出所有历史会话"""
    sessions = []
    for sid, info in file_index.items():
        sessions.append({
            "session_id": sid,
            "original_name": info.get("original_name", ""),
            "task_name": info.get("task_name", ""),
            "pages": info.get("pages", 0),
            "analyzed_at": info.get("analyzed_at", ""),
            "has_markdown": bool(info.get("markdown")),
            "chat_count": len(info.get("chat_history", [])),
        })
    # 按时间倒序
    sessions.sort(key=lambda s: s.get("analyzed_at", ""), reverse=True)
    return {"success": True, "sessions": sessions}


@app.get("/api/sessions/{session_id}")
async def get_session(session_id: str):
    """加载某个历史会话的完整数据"""
    info = file_index.get(session_id)
    if not info:
        raise HTTPException(status_code=404, detail="会话未找到")

    return {
        "success": True,
        "session_id": session_id,
        "original_name": info.get("original_name", ""),
        "task_name": info.get("task_name", ""),
        "pages": info.get("pages", 0),
        "analyzed_at": info.get("analyzed_at", ""),
        "markdown": info.get("markdown", ""),
        "chat_history": info.get("chat_history", []),
    }


@app.patch("/api/sessions/{session_id}")
async def rename_session(session_id: str, request: TaskNameRequest):
    """重命名会话任务名"""
    info = file_index.get(session_id)
    if not info:
        raise HTTPException(status_code=404, detail="会话未找到")
    info["task_name"] = request.task_name.strip()
    _save_session(session_id)
    logger.info(f"Renamed session {session_id}: {info['task_name']}")
    return {"success": True, "task_name": info["task_name"]}


@app.post("/api/sessions/{session_id}/chat", response_model=ChatResponse)
async def chat_session(session_id: str, request: ChatRequest):
    """对历史会话中的论文继续问答"""
    info = file_index.get(session_id)
    if not info:
        raise HTTPException(status_code=404, detail="会话未找到")

    paper_text = info.get("paper_text", "")
    if not paper_text:
        file_path = Path(info["filepath"])
        if file_path.exists():
            try:
                pdf_doc = PDFDocument(file_path)
                pdf_doc.open()
                paper_text = pdf_doc.extract_clean_text()
                pdf_doc.close()
                info["paper_text"] = paper_text
            except Exception as e:
                logger.error(f"Failed to re-extract text: {e}")

    if not paper_text:
        return ChatResponse(success=False, error="无法读取论文文本")

    try:
        llm_config = request.llm_config
        analyzer = LLMAnalyzer(config=llm_config if llm_config else None)
        answer = await analyzer.chat(paper_text, request.question)

        chat_entry = {
            "question": request.question,
            "answer": answer,
            "timestamp": datetime.now().isoformat(),
        }
        if "chat_history" not in info:
            info["chat_history"] = []
        info["chat_history"].append(chat_entry)
        _save_session(session_id)

        return ChatResponse(success=True, answer=answer)
    except LLMAnalysisError as e:
        return ChatResponse(success=False, error=f"问答失败：{e}")
    except Exception as e:
        return ChatResponse(success=False, error=str(e))


# ===== 下载 & 前端 =====

@app.get("/api/download/{file_id}")
async def download_markdown(file_id: str):
    info = file_index.get(file_id)
    if not info:
        raise HTTPException(status_code=404, detail="文件未找到")
    output_path = get_output_path(file_id, info["original_name"])
    if not output_path.exists():
        raise HTTPException(status_code=404, detail="分析结果未找到，请先进行分析")
    return FileResponse(
        path=str(output_path),
        filename=output_path.name,
        media_type="text/markdown; charset=utf-8",
    )


@app.get("/")
async def serve_frontend():
    index_path = frontend_dir / "index.html"
    if index_path.exists():
        return FileResponse(index_path)
    return JSONResponse({"message": "PaperAnalyzer API is running."})


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host=HOST, port=PORT, reload=True)
