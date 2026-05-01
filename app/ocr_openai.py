from __future__ import annotations
import base64
from pathlib import Path
import fitz
from openai import OpenAI
from .config import settings
from .models import Segment
from .extractors import split_paragraphs, clean_text


class OCRError(RuntimeError):
    pass


def _client() -> OpenAI:
    if not settings.openai_api_key:
        raise OCRError("OPENAI_API_KEY 未配置，无法执行 OCR。")
    return OpenAI(api_key=settings.openai_api_key)


def _page_png_base64(page: fitz.Page, zoom: float = 2.0) -> str:
    matrix = fitz.Matrix(zoom, zoom)
    pix = page.get_pixmap(matrix=matrix, alpha=False)
    return base64.b64encode(pix.tobytes("png")).decode("ascii")


async def ocr_pdf_with_openai(path: Path, max_pages: int) -> tuple[list[Segment], dict]:
    client = _client()
    doc = fitz.open(path)
    total_pages = len(doc)
    pages = min(total_pages, max_pages)
    segments: list[Segment] = []
    idx = 0

    for page_no in range(pages):
        page = doc[page_no]
        image_b64 = _page_png_base64(page)
        response = client.responses.create(
            model=settings.openai_model,
            input=[
                {
                    "role": "user",
                    "content": [
                        {
                            "type": "input_text",
                            "text": (
                                "请对这页金融电子书图片做 OCR。只输出这页中真实存在的文字，"
                                "保持阅读顺序。不要翻译，不要总结，不要添加说明。"
                            ),
                        },
                        {"type": "input_image", "image_url": f"data:image/png;base64,{image_b64}"},
                    ],
                }
            ],
        )
        text = clean_text(response.output_text)
        for para in split_paragraphs(text, min_len=10):
            idx += 1
            segments.append(Segment(index=idx, source=para, page=page_no + 1))
    doc.close()
    return segments, {"pages": total_pages, "ocr_pages": pages, "total_chars": sum(len(s.source) for s in segments)}
