"""LLM 分析模块：调用 OpenAI 兼容 API 进行论文分析与问答"""

from __future__ import annotations

import json
import logging
import time
from typing import Optional

import httpx

from config import LLM_TIMEOUT, DEFAULT_LLM_CONFIG
from models import PaperAnalysis, LLMConfig

logger = logging.getLogger(__name__)

ANALYSIS_SYSTEM_PROMPT = """你是一位学术论文分析专家。给定一篇研究论文的全文，请提取结构化信息并撰写详细解析。

仅输出合法的 JSON（不要 markdown、不要代码块），严格按以下 schema：

{
  "title": "论文标题（原文标题）",
  "authors": ["作者1", "作者2"],
  "keywords": ["关键词1", "关键词2"],
  "abstract": "摘要的详细中文概括（150-300字）",
  "core_ideas": ["核心观点1", "核心观点2"],
  "methodology": "研究方法的详细中文描述（200-500字）",
  "figures_descriptions": ["图1：详细描述", "表1：详细描述"],
  "innovations": ["创新点1", "创新点2"],
  "limitations": ["局限性1", "局限性2"],
  "conclusion": "结论的详细中文总结（150-300字）",
  "detailed_analysis": "逐章节详细解析（见下方格式）"
}

detailed_analysis 格式要求（这是最重要的字段，请务必详细输出）：

按论文实际章节顺序，用 Markdown 逐段解析。注意：外部已将 detailed_analysis 放在 ## 级标题下，所以你的内容从 ### 开始。格式如下：

### 章节名（如 Introduction / 引言）

#### 段落1
该段落的详细总结（2-5句话，说清段落核心内容）。
> 如果该段落在论文中提到了图表，在这里注明图表内容和含义。

#### 段落2
该段落的详细总结。
> 图表说明（如有）。

### 下一章节名（如 Related Work / 相关工作）

#### 段落1
...

以此类推，覆盖论文每一个主要章节和段落。遇到图表（Figure/Table）时，在对应段落下方用 blockquote（> ）注明图表内容。

规则：
1. 只提取论文中实际存在的内容，不要编造。
2. 某字段找不到时，用空字符串 "" 或空列表 []。
3. authors 是作者姓名的列表，保持原文格式。
4. title 保持原文语言，不要翻译。
5. core_ideas 列出 5-10 条核心论点，每条用 1-2 句话表达。
6. innovations 列出本文的新颖之处，每条用 1-2 句话说明。
7. limitations 列出论文承认的不足或未来工作方向。
8. abstract、methodology、conclusion 要写得详细充实，不要一两个句子敷衍。
9. detailed_analysis 是最重要的部分，把全文每个段落覆盖到，用中文撰写。
10. detailed_analysis 中不要包含「结论 / Conclusion」「参考文献 / References」「附录 / Appendix」章节——这些内容已单独在 conclusion 字段处理。
11. 论文中的图、表请在 detailed_analysis 对应段落处用引用格式注明，而不是集中放在其他地方。
12. 所有描述性内容务必使用简体中文。
"""

CHAT_SYSTEM_PROMPT = """你是一位学术论文解读助手。用户会上传一篇论文的全文，然后针对论文内容提问。

请根据论文内容回答用户的问题。回答要求：
1. 用简体中文回答，清晰易懂。
2. 如果答案在论文中能找到，请引用论文中的原文内容或数据。
3. 如果论文中找不到答案，诚实告知"论文中未涉及此内容"。
4. 回答要详实，不要过于简短敷衍。
5. 适当使用分点、加粗等格式让回答更清晰。
"""


def build_analysis_prompt(text: str, title_hint: str = "", author_hint: str = "") -> str:
    """构建分析提示"""
    hints = []
    if title_hint:
        hints.append(f"元数据标题：{title_hint}")
    if author_hint:
        hints.append(f"元数据作者：{author_hint}")
    hint_text = "\n".join(hints) if hints else "无可用元数据。"

    return f"""论文元数据提示：
{hint_text}

论文全文：
{text[:40000]}

请提取这篇论文的结构化信息并撰写详细解析，以 JSON 格式返回。所有描述性内容用简体中文，detailed_analysis 部分要覆盖每个章节的每个段落。"""


def build_chat_prompt(paper_text: str, question: str) -> str:
    """构建问答提示"""
    return f"""以下是论文全文：

---
{paper_text[:40000]}
---

请根据以上论文内容回答用户的提问。如果论文中没有相关信息，请诚实指出。

用户提问：{question}"""


class LLMAnalyzer:
    """LLM 分析器"""

    def __init__(self, config: Optional[LLMConfig] = None):
        self.config = config or LLMConfig(**DEFAULT_LLM_CONFIG)

    def _build_client(self) -> httpx.AsyncClient:
        """构建 HTTP 客户端"""
        headers = {"Content-Type": "application/json"}
        if self.config.api_key:
            headers["Authorization"] = f"Bearer {self.config.api_key}"
        return httpx.AsyncClient(
            timeout=LLM_TIMEOUT,
            headers=headers,
        )

    async def _call_llm(self, system_prompt: str, user_prompt: str) -> str:
        """调用 LLM 并返回文本响应"""
        url = f"{self.config.base_url.rstrip('/')}/chat/completions"

        payload = {
            "model": self.config.model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            "temperature": self.config.temperature,
            "max_tokens": self.config.max_tokens,
        }

        logger.info(f"LLM request: model={self.config.model}, url={url}")
        start = time.time()

        async with self._build_client() as client:
            response = await client.post(url, json=payload)
            elapsed = time.time() - start
            logger.info(f"LLM response: status={response.status_code}, elapsed={elapsed:.2f}s")

            if response.status_code != 200:
                error_detail = response.text[:500]
                logger.error(f"LLM API error: {error_detail}")
                raise LLMAnalysisError(f"API returned {response.status_code}: {error_detail}")

            data = response.json()

        try:
            return data["choices"][0]["message"]["content"]
        except (KeyError, IndexError) as e:
            raise LLMAnalysisError(f"Invalid API response format: {e}")

    async def analyze(self, text: str, title_hint: str = "", author_hint: str = "") -> PaperAnalysis:
        """调用 LLM 分析论文内容（带重试）"""
        max_retries = 2
        last_error = None

        for attempt in range(max_retries + 1):
            try:
                content = await self._call_llm(
                    ANALYSIS_SYSTEM_PROMPT,
                    build_analysis_prompt(text, title_hint, author_hint),
                )
                return self._parse_analysis(content)
            except (LLMAnalysisError, Exception) as e:
                last_error = e
                if attempt < max_retries:
                    logger.warning(f"Analysis attempt {attempt + 1} failed: {e}, retrying...")
                    time.sleep(2)
                else:
                    logger.error(f"All {max_retries + 1} attempts failed. Last error: {e}")

        raise LLMAnalysisError(f"分析失败（已重试 {max_retries} 次）：{last_error}")

    async def chat(self, paper_text: str, question: str) -> str:
        """基于论文内容回答用户提问"""
        return await self._call_llm(
            CHAT_SYSTEM_PROMPT,
            build_chat_prompt(paper_text, question),
        )

    def _parse_analysis(self, content: str) -> PaperAnalysis:
        """解析 LLM 返回的分析 JSON（增强容错）"""
        content = content.strip()

        # 移除 markdown 代码块
        if content.startswith("```"):
            lines = content.split("\n")
            if lines[0].startswith("```"):
                lines = lines[1:]
            if lines and lines[-1].strip().startswith("```"):
                lines = lines[:-1]
            content = "\n".join(lines).strip()

        # 尝试多种 JSON 提取策略
        data = None
        errors = []

        # 策略 1：直接解析
        try:
            data = json.loads(content)
        except json.JSONDecodeError as e:
            errors.append(f"direct: {e}")

        # 策略 2：正则提取最外层 JSON（非贪婪，优先匹配大块）
        if data is None:
            import re
            # 用 balance brace 方式找最外层 {}
            brace_start = content.find("{")
            if brace_start >= 0:
                depth = 0
                for i in range(brace_start, len(content)):
                    if content[i] == "{":
                        depth += 1
                    elif content[i] == "}":
                        depth -= 1
                        if depth == 0:
                            try:
                                data = json.loads(content[brace_start:i + 1])
                                break
                            except json.JSONDecodeError as e:
                                errors.append(f"balanced_brace: {e}")
                if data is None:
                    errors.append("balanced_brace: no complete JSON found")

        # 策略 3：逐字段提取（最后兜底）
        if data is None:
            data = self._fallback_parse(content)
            if data is None:
                err_msg = "; ".join(errors[-3:])
                raise LLMAnalysisError(f"JSON 解析失败：{err_msg}\n内容预览：{content[:200]}")

        return PaperAnalysis(
            title=str(data.get("title", "")),
            authors=[str(a) for a in data.get("authors", [])],
            keywords=[str(k) for k in data.get("keywords", [])],
            abstract=str(data.get("abstract", "")),
            core_ideas=[str(i) for i in data.get("core_ideas", [])],
            methodology=str(data.get("methodology", "")),
            figures_descriptions=[str(f) for f in data.get("figures_descriptions", [])],
            innovations=[str(i) for i in data.get("innovations", [])],
            limitations=[str(l) for l in data.get("limitations", [])],
            conclusion=str(data.get("conclusion", "")),
            detailed_analysis=str(data.get("detailed_analysis", "")),
        )

    def _fallback_parse(self, content: str):
        """逐字段正则提取 JSON 值，作为最终兜底"""
        import re

        def _extract(key):
            # 匹配 "key": "value" 或 "key": ["v1","v2"]
            # 简单场景
            pat_str = re.compile(rf'"{key}"\s*:\s*"((?:[^"\\]|\\.)*)"', re.DOTALL)
            m = pat_str.search(content)
            if m:
                return m.group(1)

            # 匹配 "key": ["v1","v2"]
            pat_arr = re.compile(rf'"{key}"\s*:\s*\[(.*?)\]', re.DOTALL)
            m = pat_arr.search(content)
            if m:
                items = re.findall(r'"((?:[^"\\]|\\.)*)"', m.group(1))
                return items

            return "" if key not in ("authors", "keywords", "core_ideas", "figures_descriptions", "innovations", "limitations") else []

        try:
            return {
                "title": _extract("title"),
                "authors": _extract("authors"),
                "keywords": _extract("keywords"),
                "abstract": _extract("abstract"),
                "core_ideas": _extract("core_ideas"),
                "methodology": _extract("methodology"),
                "figures_descriptions": _extract("figures_descriptions"),
                "innovations": _extract("innovations"),
                "limitations": _extract("limitations"),
                "conclusion": _extract("conclusion"),
                "detailed_analysis": _extract("detailed_analysis"),
            }
        except Exception:
            return None


class LLMAnalysisError(Exception):
    """LLM 分析错误"""
    pass
