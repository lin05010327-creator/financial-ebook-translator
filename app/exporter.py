from __future__ import annotations
from html import escape
from pathlib import Path
from .models import Segment, TaskRecord
from .config import RESULT_DIR


def generate_txt(task: TaskRecord, segments: list[Segment]) -> Path:
    path = RESULT_DIR / f"{task.task_id}_translated.txt"
    lines = [f"原文件：{task.filename}", f"目标语言：{task.target_language}", f"输出模式：{task.output_mode}", ""]
    for seg in segments:
        location = f"第 {seg.page} 页" if seg.page else (seg.chapter or "")
        if location:
            lines.append(f"[{location}]")
        if task.output_mode == "bilingual":
            lines.extend(["原文：", seg.source, "", "译文："])
        lines.append(seg.translated or "")
        lines.append("\n" + "-" * 60 + "\n")
    path.write_text("\n".join(lines), encoding="utf-8")
    return path


def generate_html(task: TaskRecord, segments: list[Segment]) -> Path:
    path = RESULT_DIR / f"{task.task_id}_translated.html"
    items = []
    for seg in segments:
        location = f"第 {seg.page} 页" if seg.page else (seg.chapter or "章节")
        if task.output_mode == "bilingual":
            body = f"<div class='orig'><b>原文</b><p>{escape(seg.source)}</p></div><div class='trans'><b>译文</b><p>{escape(seg.translated)}</p></div>"
        else:
            body = f"<div class='trans'><p>{escape(seg.translated)}</p></div>"
        items.append(f"<article class='seg'><div class='loc'>{escape(location)}</div>{body}</article>")
    html = f'''<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{escape(task.filename)} - 中文译文</title>
<style>body{{font-family:-apple-system,BlinkMacSystemFont,'Segoe UI','PingFang SC','Microsoft YaHei',sans-serif;line-height:1.9;max-width:980px;margin:40px auto;padding:0 22px;color:#111827;background:#f8fafc}}h1{{line-height:1.3}}.meta{{background:white;border:1px solid #e5e7eb;border-radius:18px;padding:18px;margin:22px 0;box-shadow:0 10px 30px rgba(15,23,42,.06)}}.seg{{background:white;border:1px solid #e5e7eb;border-radius:20px;padding:20px;margin:18px 0;box-shadow:0 8px 24px rgba(15,23,42,.05)}}.loc{{color:#64748b;font-size:14px;margin-bottom:10px}}.orig{{color:#64748b;border-bottom:1px solid #e5e7eb;margin-bottom:14px;padding-bottom:14px}}.trans{{font-size:18px;color:#0f172a}}p{{margin:.4em 0}}</style>
</head><body><h1>中文译文：{escape(task.filename)}</h1><div class="meta"><div><b>目标语言：</b>{escape(task.target_language)}</div><div><b>输出模式：</b>{escape(task.output_mode)}</div><div><b>段落数：</b>{len(segments)}</div></div>{''.join(items)}</body></html>'''
    path.write_text(html, encoding="utf-8")
    return path
