from __future__ import annotations
import shutil
import uuid
from pathlib import Path

from fastapi import BackgroundTasks, FastAPI, File, Form, HTTPException, UploadFile, Query
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from .config import UPLOAD_DIR, STATIC_DIR, settings
from .extractors import extract_pdf_text, extract_epub_text, extract_txt_text, pdf_needs_ocr
from .exporter import generate_html, generate_txt
from .models import TaskRecord, Segment
from .ocr_openai import ocr_pdf_with_openai
from .storage import load_segments, load_task, save_segments, save_task, update_task
from .translator import make_batches, translate_batch

app = FastAPI(title="Financial Ebook Translator")
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


def require_access_password(access_password: str | None = None) -> None:
    """Simple MVP password gate. Set ACCESS_PASSWORD in Render environment variables."""
    required = settings.access_password
    if required and access_password != required:
        raise HTTPException(status_code=401, detail="访问密码不正确。请在页面里输入你的访问密码。")


@app.get("/health")
def health():
    return {"status": "ok"}



@app.get("/", response_class=HTMLResponse)
def index() -> HTMLResponse:
    return HTMLResponse((STATIC_DIR / "index.html").read_text(encoding="utf-8"))


@app.post("/api/tasks")
async def create_task(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    target_language: str = Form("简体中文"),
    output_mode: str = Form("bilingual"),
    access_password: str | None = Form(None),
):
    require_access_password(access_password)
    if not settings.openai_api_key:
        raise HTTPException(status_code=400, detail="OPENAI_API_KEY 未配置。请在 Render 的 Environment 里设置 OPENAI_API_KEY。")

    suffix = Path(file.filename or "book").suffix.lower()
    if suffix not in {".pdf", ".epub", ".txt"}:
        raise HTTPException(status_code=400, detail="目前只支持 PDF、EPUB、TXT。")

    task_id = uuid.uuid4().hex
    safe_name = Path(file.filename or f"book{suffix}").name
    saved_path = UPLOAD_DIR / f"{task_id}_{safe_name}"

    max_bytes = settings.max_file_mb * 1024 * 1024
    size = 0
    with saved_path.open("wb") as out:
        while True:
            chunk = await file.read(1024 * 1024)
            if not chunk:
                break
            size += len(chunk)
            if size > max_bytes:
                saved_path.unlink(missing_ok=True)
                raise HTTPException(status_code=413, detail=f"文件太大。当前限制 {settings.max_file_mb}MB。")
            out.write(chunk)

    task = TaskRecord.new(task_id, safe_name, target_language, output_mode)
    save_task(task)
    background_tasks.add_task(process_task, task_id, str(saved_path))
    return {"task_id": task_id}


@app.get("/api/tasks/{task_id}")
def get_task(task_id: str, access_password: str | None = Query(None)):
    require_access_password(access_password)
    task = load_task(task_id)
    if not task:
        raise HTTPException(status_code=404, detail="任务不存在")
    return task.to_dict()


@app.get("/api/tasks/{task_id}/preview")
def preview(task_id: str, limit: int = 80, access_password: str | None = Query(None)):
    require_access_password(access_password)
    task = load_task(task_id)
    if not task:
        raise HTTPException(status_code=404, detail="任务不存在")
    segments = load_segments(task_id)[:limit]
    return {"task": task.to_dict(), "segments": [s.to_dict() for s in segments]}


@app.get("/api/tasks/{task_id}/download/{kind}")
def download(task_id: str, kind: str, access_password: str | None = Query(None)):
    require_access_password(access_password)
    task = load_task(task_id)
    if not task:
        raise HTTPException(status_code=404, detail="任务不存在")
    if kind == "html" and task.html_path:
        return FileResponse(task.html_path, filename=f"{Path(task.filename).stem}_中文译文.html")
    if kind == "txt" and task.txt_path:
        return FileResponse(task.txt_path, filename=f"{Path(task.filename).stem}_中文译文.txt")
    raise HTTPException(status_code=404, detail="文件尚未生成")


async def process_task(task_id: str, saved_path_str: str) -> None:
    saved_path = Path(saved_path_str)
    task = load_task(task_id)
    if not task:
        return
    try:
        update_task(task, status="detecting", progress=5, stage="正在识别文件类型")
        suffix = saved_path.suffix.lower()
        segments: list[Segment] = []
        info = {}

        if suffix == ".pdf":
            task.file_type = "pdf"
            update_task(task, status="extracting", progress=12, stage="正在提取 PDF 文字", file_type="pdf")
            segments, info = extract_pdf_text(saved_path)
            if pdf_needs_ocr(info):
                if settings.ocr_provider.lower() in {"auto", "openai"}:
                    update_task(task, status="ocr_running", progress=18, stage=f"检测到可能是扫描 PDF，正在 OCR。最多处理前 {settings.max_ocr_pages} 页")
                    segments, info = await ocr_pdf_with_openai(saved_path, settings.max_ocr_pages)
                else:
                    raise RuntimeError("这个 PDF 很可能是图片扫描版，需要 OCR。请把 OCR_PROVIDER 设置为 auto 或 openai。")
        elif suffix == ".epub":
            task.file_type = "epub"
            update_task(task, status="extracting", progress=16, stage="正在读取 EPUB 章节", file_type="epub")
            segments, info = extract_epub_text(saved_path)
        elif suffix == ".txt":
            task.file_type = "txt"
            update_task(task, status="extracting", progress=16, stage="正在读取 TXT 文本", file_type="txt")
            segments, info = extract_txt_text(saved_path)
        else:
            raise RuntimeError("不支持的文件类型")

        if not segments:
            raise RuntimeError("没有提取到可翻译文字。如果是扫描 PDF，请确认 OCR 已开启。")

        update_task(task, status="segmenting", progress=28, stage=f"已提取 {len(segments)} 段文字，正在准备翻译", segment_count=len(segments))
        save_segments(task_id, segments)

        batches = make_batches(segments, settings.max_translation_chars_per_batch)
        translated_total = 0
        for i, batch in enumerate(batches, start=1):
            progress = 30 + int((i - 1) / max(len(batches), 1) * 55)
            update_task(task, status="translating", progress=progress, stage=f"正在翻译第 {i} / {len(batches)} 批", translated_count=translated_total)
            translated = await translate_batch(batch, task.target_language)
            for seg, text in zip(batch, translated):
                seg.translated = text
            translated_total += len(batch)
            save_segments(task_id, segments)

        update_task(task, status="generating", progress=92, stage="正在生成 HTML / TXT 下载文件", translated_count=translated_total)
        html_path = generate_html(task, segments)
        txt_path = generate_txt(task, segments)
        update_task(task, status="completed", progress=100, stage="翻译完成", html_path=str(html_path), txt_path=str(txt_path), segment_count=len(segments), translated_count=len(segments), error=None)
    except Exception as exc:
        update_task(task, status="failed", progress=100, stage="任务失败", error=str(exc))
