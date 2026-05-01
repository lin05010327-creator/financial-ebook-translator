from __future__ import annotations
from dataclasses import dataclass, asdict
from datetime import datetime
from typing import Literal

TaskStatus = Literal[
    "uploaded", "detecting", "extracting", "ocr_running", "segmenting",
    "translating", "generating", "completed", "failed",
]

@dataclass
class Segment:
    index: int
    source: str
    translated: str = ""
    page: int | None = None
    chapter: str | None = None
    def to_dict(self) -> dict:
        return asdict(self)

@dataclass
class TaskRecord:
    task_id: str
    status: TaskStatus
    progress: int
    stage: str
    filename: str
    file_type: str = "unknown"
    target_language: str = "简体中文"
    output_mode: str = "bilingual"
    created_at: str = ""
    updated_at: str = ""
    error: str | None = None
    html_path: str | None = None
    txt_path: str | None = None
    segment_count: int = 0
    translated_count: int = 0

    @classmethod
    def new(cls, task_id: str, filename: str, target_language: str, output_mode: str) -> "TaskRecord":
        now = datetime.now().isoformat(timespec="seconds")
        return cls(task_id=task_id, status="uploaded", progress=0, stage="文件已上传",
                   filename=filename, target_language=target_language, output_mode=output_mode,
                   created_at=now, updated_at=now)
    def to_dict(self) -> dict:
        return asdict(self)
