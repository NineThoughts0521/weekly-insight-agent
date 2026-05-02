from __future__ import annotations

import os
from typing import Any

from dotenv import load_dotenv
from openai import OpenAI

from src.utils import metrics_payload_to_json


class ReportGenerationError(Exception):
    """Raised when report generation fails."""


def _extract_chat_text(response: Any) -> str:
    choices = getattr(response, "choices", None)
    if not choices:
        raise ReportGenerationError("模型返回为空，无法生成周报。")

    content = getattr(choices[0].message, "content", None)
    if isinstance(content, str) and content.strip():
        return content
    raise ReportGenerationError("模型返回为空，无法生成周报。")


def _build_client_config() -> dict[str, str]:
    """
    Build LLM provider config.
    Supported providers:
    - openai
    - openai_compatible (OpenRouter/硅基流动/DeepSeek API 等)
    - ollama (本地模型，默认无需真实 key)
    """
    provider = os.getenv("LLM_PROVIDER", "openai").strip().lower()

    if provider == "openai":
        api_key = os.getenv("OPENAI_API_KEY", "").strip()
        if not api_key:
            raise ReportGenerationError("缺少 OPENAI_API_KEY。")
        return {
            "provider": provider,
            "api_key": api_key,
            "base_url": os.getenv("OPENAI_BASE_URL", "").strip(),
            "model": os.getenv("OPENAI_MODEL", "gpt-4.1-mini").strip(),
        }

    if provider == "openai_compatible":
        base_url = os.getenv("LLM_BASE_URL", "").strip()
        if not base_url:
            raise ReportGenerationError("LLM_PROVIDER=openai_compatible 时，必须设置 LLM_BASE_URL。")
        model = os.getenv("LLM_MODEL", "").strip()
        if not model:
            raise ReportGenerationError("LLM_PROVIDER=openai_compatible 时，必须设置 LLM_MODEL。")
        api_key = os.getenv("LLM_API_KEY", "").strip() or "EMPTY"
        return {
            "provider": provider,
            "api_key": api_key,
            "base_url": base_url,
            "model": model,
        }

    if provider == "ollama":
        return {
            "provider": provider,
            "api_key": os.getenv("OLLAMA_API_KEY", "ollama").strip(),
            "base_url": os.getenv("OLLAMA_BASE_URL", "http://localhost:11434/v1").strip(),
            "model": os.getenv("OLLAMA_MODEL", "qwen2.5:7b").strip(),
        }

    raise ReportGenerationError(
        f"不支持的 LLM_PROVIDER: {provider}. 可选: openai / openai_compatible / ollama"
    )


def _build_prompt(metrics_payload: dict[str, Any], consistency_issues: list[str]) -> str:
    issues_text = "\n".join([f"- {i}" for i in consistency_issues]) if consistency_issues else "- 未发现明显数值不一致"
    payload_text = metrics_payload_to_json(metrics_payload)

    return f"""
你是数据分析与运营复盘助手。请基于给定指标生成中文结构化周报（Markdown）。
要求：
1) 语气专业、简洁，面向个人开发者。
2) 所有结论必须基于输入指标，不要编造不存在的数据。
3) 输出必须包含以下 4 个一级标题：
# 本周概览
# 关键变化
# 风险点
# 下周建议
4) 在“关键变化”中至少引用 3 个具体数字。
5) 如果发现异常点，请单列说明可能原因。

【数值一致性校验结果】
{issues_text}

【输入指标 JSON】
{payload_text}
""".strip()


def generate_weekly_report(metrics_payload: dict[str, Any], consistency_issues: list[str]) -> str:
    """Call configured LLM API and return markdown report."""
    load_dotenv()
    cfg = _build_client_config()
    client = OpenAI(api_key=cfg["api_key"], base_url=cfg["base_url"] or None)
    prompt = _build_prompt(metrics_payload, consistency_issues)

    try:
        response = client.chat.completions.create(
            model=cfg["model"],
            messages=[
                {"role": "system", "content": "你是严谨的数据周报助手。"},
                {"role": "user", "content": prompt},
            ],
            temperature=0.3,
        )
        return _extract_chat_text(response)
    except Exception as exc:
        raise ReportGenerationError(f"LLM 生成失败（provider={cfg['provider']}）: {exc}") from exc
