"""规则提取模块：通过正则和启发式规则提取论文结构化信息"""

from __future__ import annotations

import logging
import re
from typing import Optional

from pdf_parser import PDFDocument
from models import PaperAnalysis

logger = logging.getLogger(__name__)

# 常见的论文章节标题模式
SECTION_PATTERNS = {
    "abstract": re.compile(
        r"(?i)^\s*(abstract|a\s*b\s*s\s*t\s*r\s*a\s*c\s*t)[\s:：]*$",
        re.MULTILINE,
    ),
    "introduction": re.compile(
        r"(?i)^\s*(introduction|i\s*n\s*t\s*r\s*o\s*d\s*u\s*c\s*t\s*i\s*o\s*n)[\s:：]*$",
        re.MULTILINE,
    ),
    "method": re.compile(
        r"(?i)^\s*(method|methodology|methods|approach|experiment|experimental\s*setup)[\s:：]*$",
        re.MULTILINE,
    ),
    "result": re.compile(
        r"(?i)^\s*(result|results|experimental\s*results|findings)[\s:：]*$",
        re.MULTILINE,
    ),
    "discussion": re.compile(
        r"(?i)^\s*(discussion|discussions|analysis)[\s:：]*$",
        re.MULTILINE,
    ),
    "conclusion": re.compile(
        r"(?i)^\s*(conclusion|conclusions|summary|concluding\s*remarks)[\s:：]*$",
        re.MULTILINE,
    ),
    "related_work": re.compile(
        r"(?i)^\s*(related\s*work|literature\s*review|background|previous\s*work)[\s:：]*$",
        re.MULTILINE,
    ),
    "references": re.compile(
        r"(?i)^\s*(references|bibliography|reference)[\s:：]*$",
        re.MULTILINE,
    ),
}


def _find_section(text: str, start_pattern, end_patterns: list) -> str:
    """提取两个章节标记之间的文本"""
    match = start_pattern.search(text)
    if not match:
        return ""
    start = match.end()
    # 找下一个章节的起始位置
    end = len(text)
    for end_pat in end_patterns:
        end_match = end_pat.search(text, start)
        if end_match and end_match.start() < end:
            end = end_match.start()
    return text[start:end].strip()


def _find_section_by_name(text: str, name: str, exclude: list = None) -> str:
    """根据章节名提取内容"""
    if name not in SECTION_PATTERNS:
        return ""
    start_pat = SECTION_PATTERNS[name]
    exclude = exclude or []
    end_pats = [SECTION_PATTERNS[k] for k in SECTION_PATTERNS if k != name and k not in exclude]
    return _find_section(text, start_pat, end_pats)


def _clean_academic_text(text: str) -> str:
    """清理学术文本中的 LaTeX 和特殊字符"""
    # 移除常见 LaTeX 引用
    text = re.sub(r'\\cite\{[^}]*\}', '', text)
    text = re.sub(r'\\ref\{[^}]*\}', '', text)
    # 移除多余空白
    text = re.sub(r'\s+', ' ', text)
    return text.strip()


def extract_keywords(text: str) -> list[str]:
    """从文本中提取关键词"""
    # 匹配 "Keywords: xxx, xxx" 或 "关键词：xxx；xxx"
    kw_patterns = [
        re.compile(r'(?i)keywords?[\s:：]*\n?(.*?)(?:\n\n|\n(?=[A-Z])|$)', re.DOTALL),
        re.compile(r'关键词[\s:：]*\n?(.*?)(?:\n\n|\n(?=[A-Z\u4e00-\u9fff]\S)|$)', re.DOTALL),
        re.compile(r'(?i)index\s*terms?[\s:：-]*\n?(.*?)(?:\n\n|\n(?=[A-Z])|$)', re.DOTALL),
    ]

    for pat in kw_patterns:
        match = pat.search(text)
        if match:
            kw_text = match.group(1).strip()
            # 按常见分隔符拆分
            keywords = re.split(r'[,;；，、\n•·⋅]+', kw_text)
            keywords = [k.strip().rstrip('.。') for k in keywords if k.strip()]
            # 过滤太短的项
            keywords = [k for k in keywords if len(k) > 1]
            if keywords:
                return keywords[:20]  # 最多 20 个关键词
    return []


def extract_figure_descriptions(text: str) -> list[str]:
    """提取图表描述"""
    fig_patterns = [
        re.compile(r'(?i)(?:Figure|Fig\.?|Table)\s*\d+\.?\s*(.*?)(?:\.\s|\.$|\n)', re.MULTILINE),
        re.compile(r'图\s*\d+[\.\s]*(.*?)(?:[。\n])', re.MULTILINE),
    ]

    descriptions = []
    for pat in fig_patterns:
        matches = pat.findall(text)
        for m in matches:
            desc = m.strip()
            if len(desc) > 10 and len(desc) < 500:
                descriptions.append(desc)

    # 去重并限制数量
    seen = set()
    unique = []
    for d in descriptions:
        if d not in seen:
            seen.add(d)
            unique.append(d)
    return unique[:15]


def extract_by_rules(pdf_doc: PDFDocument) -> PaperAnalysis:
    """使用规则提取论文结构化信息"""
    text = pdf_doc.extract_clean_text()
    metadata = pdf_doc.metadata

    # 获取全文前 2000 字符用于标题/作者提取
    first_page_text = pdf_doc.extract_clean_text(max_pages=2)[:3000]

    # --- 标题 ---
    title = pdf_doc.get_title_from_metadata()
    if not title:
        # 尝试取 PDF 第一页第一行作为标题
        lines = [l.strip() for l in first_page_text.split("\n") if l.strip() and len(l.strip()) > 5]
        if lines:
            # 跳过明显不是标题的行（如版权声明、DOI 等）
            skip_patterns = [r'©', r'DOI', r'http', r'All rights', r'Published', r'Copyright']
            for line in lines[:5]:
                if not any(re.search(p, line, re.I) for p in skip_patterns):
                    title = line[:200]
                    break

    # --- 作者 ---
    author_text = pdf_doc.get_author_from_metadata()
    if not author_text:
        # 在文本前部查找可能的作者行
        author_patterns = [
            re.compile(r'(?m)^([A-Z][a-z]+(?:\s+[A-Z][a-z]+)+(?:,\s*[A-Z][a-z]+(?:\s+[A-Z][a-z]+)+)*)$'),
            re.compile(r'(?m)^([A-Z][a-z]+\s+[A-Z]\.(?:\s+[A-Z]\.)*(?:,\s*[A-Z][a-z]+\s+[A-Z]\.(?:\s+[A-Z]\.)*)*)$'),
        ]
        for pat in author_patterns:
            matches = pat.findall(first_page_text[:2000])
            if matches and len(matches) <= 20:
                author_text = matches[0]
                break

    authors = _split_authors(author_text) if author_text else []
    if not authors:
        # 尝试提取中文作者
        cn_author = re.findall(r'[\u4e00-\u9fff]{2,4}(?:[\s·][\u4e00-\u9fff]{2,4})*', first_page_text[:1500])
        if cn_author and len(cn_author) <= 10:
            authors = [a.strip() for a in cn_author if 2 <= len(a.strip()) <= 8][:6]

    # --- 关键词 ---
    keywords = extract_keywords(first_page_text)

    # --- 摘要 ---
    abstract = _find_section_by_name(text, "abstract", exclude=["references"])
    if not abstract:
        # 退而求其次：从第一页取一大段
        abstract = _clean_academic_text(first_page_text)[:2000]

    # --- 方法 ---
    methodology_parts = []
    method_text = _find_section_by_name(text, "method", exclude=["references"])
    if method_text:
        methodology_parts.append(method_text)
    # 也收集实验设置部分
    experiment_text = _find_section_by_name(text, "result", exclude=["references"])
    if experiment_text and len(methodology_parts) == 0:
        methodology_parts.append(experiment_text)
    methodology = "\n\n".join(methodology_parts)
    methodology = _clean_academic_text(methodology)[:3000] if methodology else ""

    # --- 核心观点 ---
    core_ideas = _extract_core_ideas(text, abstract)

    # --- 结论 ---
    conclusion = _find_section_by_name(text, "conclusion", exclude=["references"])
    conclusion = _clean_academic_text(conclusion)[:2000] if conclusion else ""

    # --- 创新点 ---
    innovations = _extract_innovations(text)

    # --- 局限性 ---
    limitations = _extract_limitations(text)

    # --- 图表描述 ---
    figures = extract_figure_descriptions(text)

    return PaperAnalysis(
        title=title,
        authors=authors,
        keywords=keywords,
        abstract=abstract[:2000] if abstract else "",
        core_ideas=core_ideas,
        methodology=methodology,
        figures_descriptions=figures,
        innovations=innovations,
        limitations=limitations,
        conclusion=conclusion,
    )


def _split_authors(author_text: str) -> list[str]:
    """拆分作者字符串"""
    if not author_text:
        return []
    # 按逗号、and、分号拆分
    parts = re.split(r',|\band\b|;', author_text)
    return [p.strip() for p in parts if p.strip() and len(p.strip()) > 2][:10]


def _extract_core_ideas(text: str, abstract: str) -> list[str]:
    """提取核心观点"""
    ideas = []

    # 从摘要中提取句子
    source = abstract if abstract else text[:3000]
    sentences = re.split(r'(?<=[.。!！?？])\s+', source)
    ideas = [s.strip() for s in sentences if len(s.strip()) > 30 and len(s.strip()) < 500]
    ideas = ideas[:8]

    # 如果没有提取到，尝试匹配 "contribution" 相关句子
    if not ideas:
        contrib_pattern = re.compile(
            r'(?i)(?:contribution|contribut|propose|propos|novel|main\s*idea|key\s*point)',
        )
        all_sentences = re.split(r'(?<=[.。!！?？])\s+', text[:5000])
        ideas = [s.strip() for s in all_sentences
                 if contrib_pattern.search(s) and 30 < len(s) < 500]
        ideas = ideas[:8]

    return ideas


def _extract_innovations(text: str) -> list[str]:
    """提取创新点"""
    patterns = [
        re.compile(r'(?i)(?:contribution|novel|innovation|propose|first|new\s+(?:method|approach|framework|model|technique|algorithm))'),
    ]
    sentences = re.split(r'(?<=[.。!！?？])\s+', text[:10000])
    innovations = []
    for s in sentences:
        if any(p.search(s) for p in patterns):
            clean = _clean_academic_text(s)
            if 20 < len(clean) < 500:
                innovations.append(clean)
    return innovations[:8]


def _extract_limitations(text: str) -> list[str]:
    """提取局限性"""
    lim_patterns = [
        re.compile(r'(?i)(?:limitation|limit|drawback|weakness|shortcoming|future\s*work|not\s*yet|however|although)'),
    ]
    # 优先从讨论和结论部分找
    discussion = _find_section_by_name(text, "discussion", exclude=["references"])
    conclusion = _find_section_by_name(text, "conclusion", exclude=["references"])
    search_text = discussion + "\n" + conclusion if discussion or conclusion else text[:10000]

    sentences = re.split(r'(?<=[.。!！?？])\s+', search_text)
    limitations = []
    for s in sentences:
        if any(p.search(s) for p in lim_patterns):
            clean = _clean_academic_text(s)
            if 20 < len(clean) < 500:
                limitations.append(clean)
    return limitations[:6]
