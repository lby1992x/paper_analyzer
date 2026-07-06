"""PDF 解析模块：使用 PyMuPDF 提取文本和元数据"""

from __future__ import annotations

import logging
import re
from pathlib import Path
from typing import Optional

import fitz  # PyMuPDF

from config import MAX_PDF_PAGES

logger = logging.getLogger(__name__)


class PDFDocument:
    """PDF 文档封装"""

    def __init__(self, filepath: Path):
        self.filepath = filepath
        self.doc: Optional[fitz.Document] = None
        self._text: Optional[str] = None
        self._page_count: int = 0
        self._metadata: dict = {}

    def open(self):
        """打开 PDF 文档"""
        self.doc = fitz.open(str(self.filepath))
        self._page_count = min(len(self.doc), MAX_PDF_PAGES)
        self._metadata = dict(self.doc.metadata or {})
        return self

    def close(self):
        """关闭 PDF 文档"""
        if self.doc:
            self.doc.close()
            self.doc = None

    def __enter__(self):
        return self.open()

    def __exit__(self, *args):
        self.close()

    @property
    def page_count(self) -> int:
        return self._page_count

    @property
    def metadata(self) -> dict:
        return self._metadata

    def extract_text(self, max_pages: Optional[int] = None) -> str:
        """提取全文，按页组织"""
        if self._text is not None:
            return self._text

        if self.doc is None:
            self.open()

        limit = max_pages or MAX_PDF_PAGES
        pages = min(len(self.doc), limit)
        texts = []

        for i in range(pages):
            try:
                page = self.doc[i]
                page_text = page.get_text("text")
                if page_text.strip():
                    texts.append(f"\n--- Page {i + 1} ---\n{page_text}")
            except Exception as e:
                logger.warning(f"Failed to extract text from page {i + 1}: {e}")

        self._text = "\n".join(texts)
        return self._text

    def extract_clean_text(self, max_pages: Optional[int] = None) -> str:
        """提取文本并清理（去除页标记、多余空行等）"""
        raw = self.extract_text(max_pages)
        # 移除页标记
        cleaned = re.sub(r'\n--- Page \d+ ---\n', '\n', raw)
        # 合并连续空行为双空行
        cleaned = re.sub(r'\n{3,}', '\n\n', cleaned)
        # 移除行首行尾空白
        cleaned = cleaned.strip()
        return cleaned

    def get_title_from_metadata(self) -> str:
        """从 PDF 元数据中尝试获取标题"""
        meta = self.metadata
        title = meta.get("title", "")
        if title and title.strip():
            return title.strip()
        return ""

    def get_author_from_metadata(self) -> str:
        """从 PDF 元数据中尝试获取作者"""
        meta = self.metadata
        author = meta.get("author", "")
        if author and author.strip():
            return author.strip()
        return ""


def parse_pdf(filepath: Path) -> PDFDocument:
    """解析 PDF 文件的快捷入口"""
    pdf = PDFDocument(filepath)
    pdf.open()
    return pdf


def count_pages(filepath: Path) -> int:
    """快速统计 PDF 页数（不提取文本）"""
    with fitz.open(str(filepath)) as doc:
        return len(doc)
