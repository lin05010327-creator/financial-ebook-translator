from __future__ import annotations
import json
import re
from openai import OpenAI
from .config import settings
from .models import Segment
from .glossary import glossary_text


class TranslationError(RuntimeError):
    pass


def _client() -> OpenAI:
    if not settings.openai_api_key:
        raise TranslationError("OPENAI_API_KEY 未配置。请编辑 .env 文件。")
    return OpenAI(api_key=settings.openai_api_key)


def make_batches(segments: list[Segment], max_chars: int) -> list[list[Segment]]:
    batches: list[list[Segment]] = []
    current: list[Segment] = []
    chars = 0
    for seg in segments:
        length = len(seg.source)
        if current and chars + length > max_chars:
            batches.append(current)
            current = []
            chars = 0
        current.append(seg)
        chars += length
    if current:
        batches.append(current)
    return batches


def _json_from_output(text: str) -> list[str]:
    text = text.strip()
    text = re.sub(r"^```(?:json)?", "", text, flags=re.I).strip()
    text = re.sub(r"```$", "", text).strip()
    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        start = text.find("[")
        end = text.rfind("]")
        if start >= 0 and end > start:
            data = json.loads(text[start : end + 1])
        else:
            raise
    if not isinstance(data, list):
        raise ValueError("模型没有返回 JSON 数组")
    return [str(x) for x in data]


async def translate_batch(segments: list[Segment], target_language: str) -> list[str]:
    client = _client()
    inputs = [s.source for s in segments]
    prompt = {
        "target_language": target_language,
        "glossary": glossary_text(),
        "segments": inputs,
    }
    response = client.responses.create(
        model=settings.openai_model,
        instructions=(
            "你是专业金融电子书翻译引擎。请把用户提供的 segments 数组逐项翻译成目标语言。\n"
            "严格要求：\n"
            "1. 只返回 JSON 数组，不要解释。\n"
            "2. 返回数组长度必须与输入 segments 数组完全一致。\n"
            "3. 金融术语尽量按 glossary 统一。\n"
            "4. 公司名、人名、股票代码、公式、数字、货币符号、百分比不要乱改。\n"
            "5. 不要删减，不要添加原文不存在的解释。\n"
            "6. 译文要符合中文金融出版物表达习惯。"
        ),
        input=json.dumps(prompt, ensure_ascii=False),
    )
    translations = _json_from_output(response.output_text)
    if len(translations) != len(segments):
        raise TranslationError(f"翻译返回数量不一致：输入 {len(segments)}，输出 {len(translations)}")
    return translations
