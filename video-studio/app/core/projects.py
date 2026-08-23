"""项目存储 — JSON 文件持久化"""
from __future__ import annotations

import json
from pathlib import Path

from .models import Project, Scene

DATA_DIR = Path(__file__).resolve().parent.parent.parent / "data"


def project_dir(project_id: str) -> Path:
    return DATA_DIR / project_id


def save_project(project: Project) -> None:
    d = project_dir(project.id)
    (d / "audio").mkdir(parents=True, exist_ok=True)
    (d / "frames").mkdir(parents=True, exist_ok=True)
    project.touch()
    (d / "project.json").write_text(
        project.model_dump_json(indent=2), encoding="utf-8")


def load_project(project_id: str) -> Project | None:
    f = project_dir(project_id) / "project.json"
    if not f.exists():
        return None
    return Project.model_validate_json(f.read_text(encoding="utf-8"))


def list_projects() -> list[dict]:
    if not DATA_DIR.exists():
        return []
    items = []
    for d in sorted(DATA_DIR.iterdir(), key=lambda p: p.stat().st_mtime, reverse=True):
        f = d / "project.json"
        if f.exists():
            try:
                p = Project.model_validate_json(f.read_text(encoding="utf-8"))
                items.append({
                    "id": p.id, "title": p.title, "status": p.status,
                    "scenes": len(p.scenes), "duration": round(p.total_duration, 1),
                    "updated_at": p.updated_at,
                })
            except Exception:
                continue
    return items


def save_scene_audio(project: Project, scene: Scene, audio_bytes: bytes,
                     duration: float, words, engine: str) -> None:
    d = project_dir(project.id) / "audio"
    d.mkdir(parents=True, exist_ok=True)
    fname = f"{scene.id}.{ 'wav' if engine == 'kokoro' else 'mp3'}"
    (d / fname).write_bytes(audio_bytes)
    scene.audio_path = fname
    scene.audio_duration = duration
    scene.word_timestamps = words
