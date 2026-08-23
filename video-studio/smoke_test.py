#!/usr/bin/env python3
"""快速冒烟测试：剧本引擎 + TTS + 渲染管线"""
import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from app.core.script_engine import generate_scenes, split_sentences, estimate_duration
from app.core.tts import synthesize, EDGE_VOICES
from app.core.renderer import render_scene_html
from app.core.models import Project, Scene, THEMES

SAMPLE = "每天一杯咖啡，是都市人的仪式感。但你知道吗？全球每天要喝掉22亿杯咖啡。其中超过60%的咖啡渣被直接丢弃。这些咖啡渣经过处理，可以变成天然的除味剂和肥料。让每一杯咖啡，都对地球更友好。"


def test_script():
    print("=" * 60)
    print("1. 剧本引擎测试")
    print("=" * 60)
    sents = split_sentences(SAMPLE)
    print(f"切句 {len(sents)} 句：")
    for s in sents:
        print(f"  [{estimate_duration(s):.1f}s] {s}")

    print("\n自动分镜：")
    scenes = generate_scenes(SAMPLE)
    for i, sc in enumerate(scenes):
        print(f"  #{i+1} [{sc.layout}] headline={sc.headline!r} highlight={sc.highlight!r}")
        if sc.body:
            print(f"      body: {sc.body}")
        print(f"      narration ({estimate_duration(sc.narration):.1f}s): {sc.narration}")
    return scenes


async def test_tts(scenes):
    print("\n" + "=" * 60)
    print("2. TTS 引擎测试（Edge TTS）")
    print("=" * 60)
    for i, sc in enumerate(scenes):
        r = await synthesize(sc.narration, "zh-CN-XiaoxiaoNeural")
        sc.audio_duration = r.duration
        print(f"  #{i+1} {r.engine}: {len(r.audio)} bytes, {r.duration:.2f}s, {len(r.words)} 词时间戳")
    return scenes


def test_html(scenes):
    print("\n" + "=" * 60)
    print("3. 场景 HTML 渲染测试")
    print("=" * 60)
    project = Project(title="测试", text=SAMPLE, scenes=scenes, theme="clean-light")
    for i, sc in enumerate(scenes):
        html = render_scene_html(project, sc, i, mode="render",
                                 static_base="http://127.0.0.1:8765")
        out = Path(__file__).parent / f"test_scene_{i + 1}.html"
        out.write_text(html, encoding="utf-8")
        print(f"  #{i+1} [{sc.layout}] {len(html)} chars → {out.name}")
    print(f"\n总时长: {sum(s.audio_duration for s in scenes):.1f}s")


def main():
    scenes = test_script()
    scenes = asyncio.run(test_tts(scenes))
    test_html(scenes)
    print("\n✅ 核心逻辑测试通过")


if __name__ == "__main__":
    main()
