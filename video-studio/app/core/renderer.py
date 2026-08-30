"""确定性渲染管线

音频主导渲染：
1. 每个场景：scene.html + 音频时长 → GSAP 时间轴（总长 === 音频时长）
2. Playwright 无头 Chromium：seekTo(t) 精确seek后逐帧截图（无随机、无实时依赖）
3. FFmpeg：帧序列 + 拼接音频 → MP4 (1080P/30fps)
"""
from __future__ import annotations

import asyncio
import shutil
import subprocess
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, select_autoescape

from .models import Project, Scene, THEMES

ROOT = Path(__file__).resolve().parent.parent  # video-studio/app
TEMPLATES = ROOT / "render_templates"
STATIC = ROOT / "static"
FFMPEG = shutil.which("ffmpeg") or "ffmpeg"

_jinja = Environment(
    loader=FileSystemLoader(str(TEMPLATES)),
    autoescape=select_autoescape(["html"]),
)

# 预加载 GSAP 源码（渲染模式内联，消除网络依赖）
_GSAP_SRC = (STATIC / "gsap.min.js").read_text(encoding="utf-8") if (STATIC / "gsap.min.js").exists() else ""

RESOLUTIONS = {
    "16:9": (1920, 1080),
    "9:16": (1080, 1920),
}


def parse_stat(highlight: str) -> dict:
    """'300%' -> value=300, unit='%'；'3.5倍' -> value=3.5, unit='倍'"""
    highlight = (highlight or "").strip()
    i = len(highlight)
    while i > 0 and not highlight[i - 1].isdigit():
        i -= 1
    return {"value": highlight[:i] or highlight, "unit": highlight[i:]}


def render_scene_html(project: Project, scene: Scene, index: int, mode: str,
                      audio_url: str = "", static_base: str = "",
                      image_url: str = "") -> str:
    """生成场景 HTML（预览与渲染共用同一模板，保证所见即所得）
    static_base: 预览模式留空（由 FastAPI 提供静态资源）；渲染模式传 http://127.0.0.1:8765
    image_url:   预览传 HTTP URL；渲染传本地绝对路径（file:// 页面可直接加载）
    """
    w, h = RESOLUTIONS[project.aspect]
    theme = THEMES.get(project.theme, THEMES["clean-light"])
    glyph = scene.highlight or (scene.headline[:1] if scene.headline else "◆")
    duration = scene.audio_duration or 5.0

    # 参考图有效呈现模式：卡片位仅用于 split-content，其余布局一律背景层
    if scene.image_path and scene.image_mode != "background":
        image_mode_eff = "card" if scene.layout == "split-content" else "background"
    else:
        image_mode_eff = "background" if scene.image_path else ""

    import json
    scene_json = json.dumps({
        "layout": scene.layout,
        "headline": scene.headline,
        "body": scene.body,
        "highlight": scene.highlight,
        "duration": duration,
        "audio_url": audio_url,
        "image_url": image_url if scene.image_path else "",
        "image_mode": image_mode_eff,
        "image_fit": scene.image_fit,
    }, ensure_ascii=False)

    tpl = _jinja.get_template("scene.html")
    return tpl.render(
        scene=scene,
        scene_json=scene_json,
        theme=theme,
        width=w, height=h,
        duration=duration,
        mode=mode,
        static_base=static_base,
        gsap_inline=_GSAP_SRC if mode == "render" else "",
        kicker=f"{index + 1:02d} / {len(project.scenes):02d}",
        stat=parse_stat(scene.highlight),
        card_glyph=glyph[:2],
        image_url=image_url if scene.image_path else "",
        image_mode=image_mode_eff,
        image_fit=scene.image_fit or "cover",
        has_image=bool(scene.image_path),
    )


# ---------------------------------------------------------------------------
# Playwright 逐帧截图
# ---------------------------------------------------------------------------
async def capture_frames(project: Project, workdir: Path, on_progress=None) -> list[Path]:
    """逐场景逐帧截图，返回全局帧序列"""
    from playwright.async_api import async_playwright

    w, h = RESOLUTIONS[project.aspect]
    fps = project.fps
    frames: list[Path] = []
    frames_dir = workdir / "frames"
    frames_dir.mkdir(parents=True, exist_ok=True)

    html_path = workdir / "scene_render.html"

    async with async_playwright() as p:
        browser = await p.chromium.launch(args=[
            "--force-device-scale-factor=1",
            "--disable-lcd-text",          # 关闭次像素渲染 → 逐帧一致性
            "--font-render-hinting=none",
        ])
        page = await browser.new_page(viewport={"width": w, "height": h})
        page.on("pageerror", lambda e: print(f"[render] page error: {e}"))

        total_scenes = len(project.scenes)
        for si, scene in enumerate(project.scenes):
            image_url = ""
            if scene.image_path:
                image_url = str((workdir / "images" / scene.image_path).resolve())
            html = render_scene_html(project, scene, si, mode="render",
                                     static_base="http://127.0.0.1:8765",
                                     image_url=image_url)
            html_path.write_text(html, encoding="utf-8")
            await page.goto(f"file://{html_path}")
            await page.wait_for_function("window.READY === true")

            duration = scene.audio_duration or 5.0
            n_frames = max(1, round(duration * fps))
            # 起始帧留出 1 帧空白黑场？不需要——第一帧即 t=0（入场动画起点）
            for fi in range(n_frames):
                t = fi / fps
                await page.evaluate("t => window.seekTo(t)", t)
                fname = frames_dir / f"f_{len(frames):06d}.png"
                await page.screenshot(path=str(fname))
                frames.append(fname)
            if on_progress:
                on_progress(si + 1, total_scenes)

        await browser.close()
    return frames


# ---------------------------------------------------------------------------
# FFmpeg 合成
# ---------------------------------------------------------------------------
def probe_duration(path: Path) -> float:
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "default=noprint_wrappers=1:nokey=1", str(path)],
        capture_output=True, text=True)
    try:
        return float(out.stdout.strip())
    except ValueError:
        return 0.0


def concat_audio(audio_paths: list[Path], out: Path) -> Path:
    """拼接场景音频（按场景顺序）"""
    if len(audio_paths) == 1:
        shutil.copy(audio_paths[0], out)
        return out
    listing = out.parent / "concat.txt"
    listing.write_text("".join(f"file '{p.resolve()}'\n" for p in audio_paths))
    subprocess.run([FFMPEG, "-y", "-f", "concat", "-safe", "0", "-i", str(listing),
                    "-c:a", "aac", "-b:a", "192k", str(out)],
                   check=True, capture_output=True)
    return out


def compose_video(frames: list[Path], audio: Path, out: Path, fps: int = 30) -> Path:
    """帧序列 + 音频 → MP4"""
    frames_dir = frames[0].parent
    cmd = [
        FFMPEG, "-y",
        "-framerate", str(fps),
        "-i", str(frames_dir / "f_%06d.png"),
        "-i", str(audio),
        "-c:v", "libx264", "-preset", "medium", "-crf", "18",
        "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "192k",
        "-shortest",
        "-movflags", "+faststart",
        str(out),
    ]
    subprocess.run(cmd, check=True, capture_output=True)
    return out


async def render_project(project: Project, workdir: Path, on_progress=None) -> Path:
    """完整渲染：截图 → 拼音频 → 合成 MP4"""
    audio_paths = [workdir / "audio" / s.audio_path for s in project.scenes
                   if s.audio_path]
    if not audio_paths:
        raise RuntimeError("场景尚未生成配音，请先生成音频")

    frames = await capture_frames(project, workdir, on_progress)
    audio_track = concat_audio(audio_paths, workdir / "track.m4a")
    out = workdir / "output.mp4"
    await asyncio.get_running_loop().run_in_executor(
        None, compose_video, frames, audio_track, out, project.fps)
    return out
