"""Pydantic 数据模型定义"""

from typing import List, Optional

from pydantic import BaseModel, Field


class LLMConfig(BaseModel):
    """LLM 配置"""
    api_key: str = Field(default="", description="API Key")
    base_url: str = Field(default="https://api.deepseek.com/v1", description="Base URL")
    model: str = Field(default="deepseek-chat", description="模型名称")
    temperature: float = Field(default=0.3, ge=0, le=2, description="温度参数")
    max_tokens: int = Field(default=8192, ge=1, description="最大 Token 数")


class AnalyzeRequest(BaseModel):
    """分析请求"""
    llm_config: Optional[LLMConfig] = Field(default=None, description="LLM 配置")


class PaperAnalysis(BaseModel):
    """论文分析结果"""
    title: str = Field(default="", description="论文标题")
    authors: List[str] = Field(default_factory=list, description="作者列表")
    keywords: List[str] = Field(default_factory=list, description="关键词")
    abstract: str = Field(default="", description="摘要")
    core_ideas: List[str] = Field(default_factory=list, description="核心观点")
    methodology: str = Field(default="", description="研究方法")
    figures_descriptions: List[str] = Field(default_factory=list, description="关键图表描述")
    innovations: List[str] = Field(default_factory=list, description="创新点")
    limitations: List[str] = Field(default_factory=list, description="局限性")
    conclusion: str = Field(default="", description="结论")
    detailed_analysis: str = Field(default="", description="详细解析——逐章节/段落的中文总结")


class AnalyzeResponse(BaseModel):
    """分析响应"""
    success: bool
    filename: str = ""
    markdown: str = ""
    analysis: Optional[PaperAnalysis] = None
    elapsed_seconds: float = 0.0
    error: Optional[str] = None


class UploadResponse(BaseModel):
    """上传响应"""
    success: bool
    file_id: str = ""
    filename: str = ""
    page_count: int = 0
    error: Optional[str] = None


class ChatRequest(BaseModel):
    """问答请求"""
    question: str = Field(..., description="用户对论文内容提出的问题")
    llm_config: Optional[LLMConfig] = Field(default=None, description="LLM 配置")


class ChatResponse(BaseModel):
    """问答响应"""
    success: bool
    answer: str = ""
    error: Optional[str] = None


class TaskNameRequest(BaseModel):
    """重命名任务"""
    task_name: str = Field(..., description="自定义任务名称")
