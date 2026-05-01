from __future__ import annotations
import json
from datetime import datetime
from pathlib import Path
from .config import TASK_DIR, RESULT_DIR
from .models import TaskRecord, Segment


def task_path(task_id: str) -> Path:
    return TASK_DIR / f"{task_id}.json"


def segments_path(task_id: str) -> Path:
    return RESULT_DIR / f"{task_id}_segments.json"


def save_task(task: TaskRecord) -> None:
    task.updated_at = datetime.now().isoformat(timespec="seconds")
    task_path(task.task_id).write_text(json.dumps(task.to_dict(), ensure_ascii=False, indent=2), encoding="utf-8")


def load_task(task_id: str) -> TaskRecord | None:
    path = task_path(task_id)
    if not path.exists():
        return None
    data = json.loads(path.read_text(encoding="utf-8"))
    return TaskRecord(**data)


def update_task(task: TaskRecord, **kwargs) -> TaskRecord:
    for key, value in kwargs.items():
        setattr(task, key, value)
    save_task(task)
    return task


def save_segments(task_id: str, segments: list[Segment]) -> None:
    segments_path(task_id).write_text(
        json.dumps([s.to_dict() for s in segments], ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


def load_segments(task_id: str) -> list[Segment]:
    path = segments_path(task_id)
    if not path.exists():
        return []
    data = json.loads(path.read_text(encoding="utf-8"))
    return [Segment(**item) for item in data]
