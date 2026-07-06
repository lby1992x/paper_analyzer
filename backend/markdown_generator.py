"""Markdown 生成器：统一模板渲染输出结构化分析笔记"""

from __future__ import annotations

from datetime import datetime

from models import PaperAnalysis


def _list_to_md(items: list[str], prefix: str = "- ") -> str:
    """列表转 Markdown 项目符号"""
    if not items:
        return "_（未找到）_\n"
    return "\n".join(f"{prefix}{item}" for item in items) + "\n"


def _clean_field(value: str, default: str = "_（未找到）_") -> str:
    """清理字段值"""
    if not value or not value.strip():
        return default
    return value.strip()


def generate_markdown(
    analysis: PaperAnalysis,
    filename: str = "paper",
    elapsed: float = 0.0,
) -> str:
    """生成结构化 Markdown 分析笔记"""

    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    md = f"""# {_clean_field(analysis.title, '未命名论文')}

> **分析模式**：LLM 智能分析  
> **源文件**：`{filename}`  
> **生成时间**：{now}  
> **分析耗时**：{elapsed:.1f} 秒

---

## 📝 基本信息

| 项目 | 内容 |
|------|------|
| **标题** | {_clean_field(analysis.title)} |
| **作者** | {', '.join(analysis.authors) if analysis.authors else '_（未找到）_'} |
| **关键词** | {', '.join(f'`{k}`' for k in analysis.keywords) if analysis.keywords else '_（未找到）_'} |

---

## 📄 摘要

{_clean_field(analysis.abstract)}

---

## 💡 核心观点

{_list_to_md(analysis.core_ideas)}

---

## 🔬 研究方法

{_clean_field(analysis.methodology)}

---

## ✨ 创新点

{_list_to_md(analysis.innovations)}

---

## ⚠️ 局限性

{_list_to_md(analysis.limitations)}

---

## 🏁 结论

{_clean_field(analysis.conclusion)}

---

## 📖 详细解析

{_clean_field(analysis.detailed_analysis)}

---

> 本文档由 **PaperAnalyzer** 自动生成  |  [查看源码](https://github.com)
"""
    return md


def save_markdown(markdown: str, output_path) -> None:
    """保存 Markdown 文件"""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(markdown, encoding="utf-8")
