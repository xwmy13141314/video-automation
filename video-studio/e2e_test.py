#!/usr/bin/env python3
"""端到端渲染测试：文案 → 分镜 → TTS → 逐帧截图 → FFmpeg 合成 MP4"""
import asyncio
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from app.core.script_engine import generate_scenes
from app.core.tts import synthesize
from app.core.renderer import render_project
from app.core.models import Project
from app.core import projects as store

SAMPLE = (
    "每天一杯咖啡，是都市人的仪式感。"
    "但你知道吗？全球每天要喝掉22亿杯咖啡。"
    "其中超过60%的咖啡渣被直接丢弃。"
    "这些咖啡渣经过处理，可以变成天然的除味剂和肥料。"
    "让每一杯咖啡，都对地球更友好。"
)


async def main():
    t0 = time.time()

    # 1. 分镜
    print("[1/5] 生成分镜…")
    scenes = generate_scenes(SAMPLE)
    print(f"  → {len(scenes)} 个分镜")
    for i, s in enumerate(scenes):
        print(f"    #{i+1} [{s.layout}] {s.headline}")

    # 2. TTS（生成一次，直接保存音频文件）
    print("[2/5] 生成配音…")
    project = Project(
        title="咖啡渣环保测试", text=SAMPLE,
        scenes=scenes, theme="clean-light", aspect="16:9",
    )
    workdir = Path(__file__).parent / "data" / project.id
    (workdir / "audio").mkdir(parents=True, exist_ok=True)
    for i, s in enumerate(scenes):
        r = await synthesize(s.narration, "zh-CN-XiaoxiaoNeural")
        fname = f"{s.id}.mp3"
        (workdir / "audio" / fname).write_bytes(r.audio)
        s.audio_path = fname
        s.audio_duration = r.duration
        print(f"  → 场景{i+1}: {r.duration:.2f}s, {len(r.audio)} bytes")

    # 3. 汇总时长
    print("[3/5] 构建项目…")
    total_dur = sum(s.audio_duration for s in scenes)
    print(f"  → 总时长 {total_dur:.1f}s, 总帧数 ~{int(total_dur * 30)}")

    # 4. 渲染
    print("[4/5] 渲染 MP4（Playwright 逐帧截图 + FFmpeg 合成）…")
    t1 = time.time()

    def on_progress(done, total):
        print(f"  → 截图场景 {done}/{total}")

    out = await render_project(project, workdir, on_progress)
    render_time = time.time() - t1
    print(f"  → 渲染耗时 {render_time:.1f}s, 输出: {out}")
    print(f"  → 文件大小: {out.stat().st_size / 1024:.0f} KB")

    # 5. 验证
    print("[5/5] 验证输出…")
    import subprocess
    info = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries",
         "format=duration:stream=codec_name,width,height,r_frame_rate",
         "-of", "json", str(out)],
        capture_output=True, text=True)
    import json
    meta = json.loads(info.stdout)
    fmt = meta["format"]
    streams = meta["streams"]
    print(f"  → 时长: {float(fmt['duration']):.2f}s")
    vs = next(s for s in streams if s.get("codec_name") == "h264")
    print(f"  → 视频: {vs['codec_name']} {vs['width']}x{vs['height']} @ {vs['r_frame_rate']}")
    print(f"\n✅ 端到端测试完成！总耗时 {time.time() - t0:.1f}s")
    print(f"   输出文件: {out}")


if __name__ == "__main__":
    asyncio.run(main())
