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


def save_scene_image(project: Project, scene: Scene, image_bytes: bytes) -> None:
    """规范化转存场景参考图为 JPEG（确定性：去 EXIF 旋转、统一编码、固定文件名）"""
    import io
    from PIL import Image, ImageOps

    img = Image.open(io.BytesIO(image_bytes))
    img = ImageOps.exif_transpose(img)          # 应用 EXIF 方向，消除旋转不确定性
    if img.mode != "RGB":
        if "A" in img.mode or "P" in img.mode:  # 透明区域铺白底
            img = img.convert("RGBA")
            bg = Image.new("RGB", img.size, (255, 255, 255))
            bg.paste(img, mask=img.split()[-1])
            img = bg
        else:
            img = img.convert("RGB")
    # 限制最长边（1920 画幅下足够，同时控制文件体积）
    if max(img.size) > 2048:
        img.thumbnail((2048, 2048), Image.LANCZOS)

    d = project_dir(project.id) / "images"
    d.mkdir(parents=True, exist_ok=True)
    fname = f"{scene.id}.jpg"
    img.save(d / fname, "JPEG", quality=90, optimize=True)
    scene.image_path = fname


def delete_scene_image(project: Project, scene: Scene) -> None:
    """删除场景图片文件并清空字段"""
    if scene.image_path:
        f = project_dir(project.id) / "images" / scene.image_path
        if f.exists():
            f.unlink()
    scene.image_path = None
