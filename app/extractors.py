from __future__ import annotations
import re
from pathlib import Path
import fitz  # PyMuPDF
from bs4 import BeautifulSoup
from ebooklib import epub, ITEM_DOCUMENT
from .models import Segment


def clean_text(text: str) -> str:
    text = text.replace("\x00", " ")
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def split_paragraphs(text: str, min_len: int = 25) -> list[str]:
    text = clean_text(text)
    if not text:
        return []
    parts = re.split(r"\n\s*\n|(?<=[.!?。！？])\s+(?=[A-Z0-9\"“])", text)
    out = []
    buffer = ""
    for part in parts:
        part = clean_text(part)
        if not part:
            continue
        if len(part) < min_len:
            buffer = (buffer + " " + part).strip()
            continue
        if buffer:
            part = (buffer + " " + part).strip()
            buffer = ""
        out.append(part)
    if buffer:
        out.append(buffer)
    return out


def extract_pdf_text(path: Path) -> tuple[list[Segment], dict]:
    doc = fitz.open(path)
    segments: list[Segment] = []
    total_chars = 0
    pages_with_text = 0
    idx = 0
    for page_no, page in enumerate(doc, start=1):
        text = clean_text(page.get_text("text", sort=True))
        if len(text) > 40:
            pages_with_text += 1
        total_chars += len(text)
        for para in split_paragraphs(text):
            idx += 1
            segments.append(Segment(index=idx, source=para, page=page_no))
    info = {"pages": len(doc), "total_chars": total_chars, "pages_with_text": pages_with_text}
    doc.close()
    return segments, info


def pdf_needs_ocr(info: dict) -> bool:
    pages = max(info.get("pages", 1), 1)
    avg_chars = info.get("total_chars", 0) / pages
    pages_with_text = info.get("pages_with_text", 0)
    return avg_chars < 80 or pages_with_text / pages < 0.35


def extract_epub_text(path: Path) -> tuple[list[Segment], dict]:
    book = epub.read_epub(str(path))
    segments: list[Segment] = []
    idx = 0
    chapters = 0
    for item in book.get_items():
        if item.get_type() != ITEM_DOCUMENT:
            continue
        chapters += 1
        html = item.get_content().decode("utf-8", errors="ignore")
        soup = BeautifulSoup(html, "lxml")
        title = None
        h = soup.find(["h1", "h2", "h3"])
        if h:
            title = clean_text(h.get_text(" "))[:120]
        for node in soup.find_all(["h1", "h2", "h3", "h4", "p", "li", "blockquote"]):
            text = clean_text(node.get_text(" "))
            if len(text) < 5:
                continue
            idx += 1
            segments.append(Segment(index=idx, source=text, chapter=title or item.get_name()))
    return segments, {"chapters": chapters, "total_chars": sum(len(s.source) for s in segments)}


def extract_txt_text(path: Path) -> tuple[list[Segment], dict]:
    text = path.read_text(encoding="utf-8", errors="ignore")
    segments = [Segment(index=i + 1, source=p) for i, p in enumerate(split_paragraphs(text, min_len=10))]
    return segments, {"total_chars": len(text)}
