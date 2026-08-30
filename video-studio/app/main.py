"""Video Studio — FastAPI 服务

路由：
  GET  /                     Web UI
  POST /api/projects         创建项目（文案 → 分镜）
  GET  /api/projects         项目列表
  GET  /api/projects/{id}    项目详情
  PUT  /api/projects/{id}    更新项目（编辑分镜/设置）
  POST /api/projects/{id}/tts        生成全部配音
  POST /api/projects/{id}/tts/{sid}  重新生成单场景配音
  GET  /api/projects/{id}/audio/{fname}  音频文件
  POST /api/projects/{id}/scenes/{sid}/image  上传场景参考图
  DELETE /api/projects/{id}/scenes/{sid}/image 删除场景参考图
  GET  /api/projects/{id}/images/{fname}      场景图片文件
  GET  /api/projects/{id}/preview/{sid}  场景预览 HTML
  POST /api/projects/{id}/render      渲染 MP4
  GET  /api/projects/{id}/download    下载 MP4
"""
from __future__ import annotations

import asyncio
from pathlib import Path

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from .core import projects as store
from .core.models import LAYOUT_INFO, Project, Scene, THEMES, Project as ProjectModel
from .core.renderer import RESOLUTIONS, render_project, render_scene_html
from .core.script_engine import generate_scenes, generate_scenes_llm
from .core.tts import EDGE_VOICES, KOKORO_VOICES, kokoro_available, synthesize

ROOT = Path(__file__).resolve().parent.parent

app = FastAPI(title="Video Studio")
app.mount("/static", StaticFiles(directory=str(ROOT / "app" / "static")), name="static")

# 渲染任务状态（简单内存态，MVP 够用）
_render_jobs: dict[str, dict] = {}


# ------------------------------- 首页 -------------------------------
@app.get("/", response_class=HTMLResponse)
async def index():
    return FileResponse(ROOT / "web" / "index.html")


@app.get("/api/meta")
async def meta():
    return {
        "themes": {k: v["name"] for k, v in THEMES.items()},
        "layouts": LAYOUT_INFO,
        "voices": EDGE_VOICES,
        "engines": {
            "edge": {"voices": EDGE_VOICES, "available": True},
            "kokoro": {"voices": KOKORO_VOICES, "available": kokoro_available()},
        },
        "resolutions": {k: f"{v[0]}x{v[1]}" for k, v in RESOLUTIONS.items()},
    }


# ------------------------------- 项目 CRUD -------------------------------
class CreateRequest(BaseModel):
    title: str = "未命名项目"
    text: str
    theme: str = "clean-light"
    aspect: str = "16:9"
    voice: str = "zh-CN-XiaoxiaoNeural"
    tts_engine: str = "edge"
    target_scenes: int | None = None
    use_llm: bool = False


@app.post("/api/projects")
async def create_project(req: CreateRequest):
    if not req.text.strip():
        raise HTTPException(400, "文案不能为空")
    scenes = None
    if req.use_llm:
        scenes = await generate_scenes_llm(req.text)
    if not scenes:
        scenes = generate_scenes(req.text, req.target_scenes)
    if not scenes:
        raise HTTPException(400, "无法从文案中切分出分镜")
    project = Project(
        title=req.title.strip() or "未命名项目",
        text=req.text,
        theme=req.theme if req.theme in THEMES else "clean-light",
        aspect=req.aspect if req.aspect in RESOLUTIONS else "16:9",
        voice=req.voice,
        tts_engine=req.tts_engine if req.tts_engine in ("edge", "kokoro") else "edge",
        scenes=scenes,
        status="scripted",
    )
    store.save_project(project)
    return project


@app.get("/api/projects")
async def list_projects():
    return store.list_projects()


@app.get("/api/projects/{pid}")
async def get_project(pid: str):
    p = store.load_project(pid)
    if not p:
        raise HTTPException(404, "项目不存在")
    return p


@app.put("/api/projects/{pid}")
async def update_project(pid: str, project: ProjectModel):
    if not store.load_project(pid):
        raise HTTPException(404, "项目不存在")
    project.id = pid
    store.save_project(project)
    return project


# ------------------------------- TTS -------------------------------
@app.post("/api/projects/{pid}/tts")
async def gen_tts(pid: str):
    p = store.load_project(pid)
    if not p:
        raise HTTPException(404, "项目不存在")
    for scene in p.scenes:
        if not scene.narration.strip():
            continue
        # 已有音频且配音未变则跳过（确定性 + 省时）
        try:
            r = await synthesize(scene.narration, p.voice, p.tts_engine)
        except Exception as e:
            raise HTTPException(502, f"配音失败：{e}")
        store.save_scene_audio(p, scene, r.audio, r.duration, r.words, r.engine)
        store.save_project(p)
    p.status = "audio-ready"
    store.save_project(p)
    return {"done": True, "duration": round(p.total_duration, 2)}


@app.post("/api/projects/{pid}/tts/{sid}")
async def gen_scene_tts(pid: str, sid: str):
    p = store.load_project(pid)
    if not p:
        raise HTTPException(404, "项目不存在")
    scene = next((s for s in p.scenes if s.id == sid), None)
    if not scene:
        raise HTTPException(404, "场景不存在")
    try:
        r = await synthesize(scene.narration, p.voice, p.tts_engine)
    except Exception as e:
        raise HTTPException(502, f"配音失败：{e}")
    store.save_scene_audio(p, scene, r.audio, r.duration, r.words, r.engine)
    store.save_project(p)
    return {"duration": round(r.duration, 2)}


@app.get("/api/projects/{pid}/audio/{fname}")
async def get_audio(pid: str, fname: str):
    f = store.project_dir(pid) / "audio" / fname
    if not f.exists():
        raise HTTPException(404)
    media = "audio/wav" if fname.endswith(".wav") else "audio/mpeg"
    return FileResponse(f, media_type=media)


# ------------------------------- 场景参考图 -------------------------------
ALLOWED_IMAGE_TYPES = {"image/jpeg": "jpg", "image/png": "png", "image/webp": "webp"}
MAX_IMAGE_SIZE = 10 * 1024 * 1024  # 10MB


@app.post("/api/projects/{pid}/scenes/{sid}/image")
async def upload_scene_image(pid: str, sid: str, file: UploadFile = File(...)):
    p = store.load_project(pid)
    if not p:
        raise HTTPException(404, "项目不存在")
    scene = next((s for s in p.scenes if s.id == sid), None)
    if not scene:
        raise HTTPException(404, "场景不存在")

    data = await file.read()
    if not data:
        raise HTTPException(400, "上传的文件为空")
    if len(data) > MAX_IMAGE_SIZE:
        raise HTTPException(400, "图片过大（上限 10MB）")
    ext = ALLOWED_IMAGE_TYPES.get(file.content_type or "")
    if not ext:
        raise HTTPException(400, "不支持的图片格式，请使用 jpg / png / webp")

    try:
        store.save_scene_image(p, scene, data)
    except Exception as e:
        raise HTTPException(400, f"图片处理失败：{e}")
    store.save_project(p)
    return {"image_path": scene.image_path, "image_mode": scene.image_mode,
            "image_fit": scene.image_fit}


@app.delete("/api/projects/{pid}/scenes/{sid}/image")
async def remove_scene_image(pid: str, sid: str):
    p = store.load_project(pid)
    if not p:
        raise HTTPException(404, "项目不存在")
    scene = next((s for s in p.scenes if s.id == sid), None)
    if not scene:
        raise HTTPException(404, "场景不存在")
    store.delete_scene_image(p, scene)
    store.save_project(p)
    return {"done": True}


@app.get("/api/projects/{pid}/images/{fname}")
async def get_image(pid: str, fname: str):
    f = store.project_dir(pid) / "images" / fname
    if not f.exists():
        raise HTTPException(404)
    return FileResponse(f, media_type="image/jpeg")


# ------------------------------- 预览 -------------------------------
@app.get("/api/projects/{pid}/preview/{sid}", response_class=HTMLResponse)
async def preview_scene(pid: str, sid: str):
    p = store.load_project(pid)
    if not p:
        raise HTTPException(404, "项目不存在")
    for i, scene in enumerate(p.scenes):
        if scene.id == sid:
            audio_url = (f"/api/projects/{pid}/audio/{scene.audio_path}"
                         if scene.audio_path else "")
            image_url = (f"/api/projects/{pid}/images/{scene.image_path}"
                        if scene.image_path else "")
            return HTMLResponse(render_scene_html(p, scene, i, "preview", audio_url,
                                                  static_base="/static",
                                                  image_url=image_url))
    raise HTTPException(404, "场景不存在")


# ------------------------------- 渲染 -------------------------------
@app.post("/api/projects/{pid}/render")
async def render(pid: str):
    p = store.load_project(pid)
    if not p:
        raise HTTPException(404, "项目不存在")
    if any(not s.audio_path for s in p.scenes):
        raise HTTPException(400, "存在未生成配音的场景")
    p.status = "rendering"
    store.save_project(p)
    job = {"status": "rendering", "progress": 0, "message": "启动渲染"}
    _render_jobs[pid] = job

    def on_progress(done: int, total: int):
        job["progress"] = round(done / total * 100, 1)
        job["message"] = f"截图场景 {done}/{total}"

    async def run():
        try:
            workdir = store.project_dir(pid)
            out = await render_project(p, workdir, on_progress)
            p.output_path = out.name
            p.status = "done"
            store.save_project(p)
            # MVP 阶段保留帧图用于调试（长视频避免批量删除 guard 触发服务崩溃）
            job.update(status="done", progress=100, message="渲染完成")
        except Exception as e:
            p.status = "audio-ready"
            store.save_project(p)
            job.update(status="error", message=str(e))

    asyncio.create_task(run())
    return {"started": True}


@app.get("/api/projects/{pid}/render/status")
async def render_status(pid: str):
    return _render_jobs.get(pid, {"status": "idle"})


@app.get("/api/projects/{pid}/download")
async def download(pid: str):
    p = store.load_project(pid)
    if not p or not p.output_path:
        raise HTTPException(404, "尚未渲染完成")
    f = store.project_dir(pid) / p.output_path
    if not f.exists():
        raise HTTPException(404, "输出文件不存在")
    return FileResponse(f, media_type="video/mp4", filename=f"{p.title}.mp4")
