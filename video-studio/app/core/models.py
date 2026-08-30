"""核心数据模型 — Project / Scene / Theme"""
from __future__ import annotations

import time
import uuid
from pathlib import Path
from typing import Literal, Optional

from pydantic import BaseModel, Field

Layout = Literal["hero-center", "split-content", "stat-highlight"]
Aspect = Literal["16:9", "9:16"]


class WordTimestamp(BaseModel):
    """TTS 字级时间戳（用于未来的字级同步）"""
    word: str
    offset: float  # 秒
    duration: float  # 秒


class Scene(BaseModel):
    id: str = Field(default_factory=lambda: uuid.uuid4().hex[:8])
    layout: Layout = "hero-center"
    headline: str = ""          # 画面主标题
    body: str = ""              # 画面副文
    highlight: str = ""         # stat-highlight 布局的强调元素（数字/关键词）
    narration: str = ""         # 配音文案（TTS 输入）
    audio_path: Optional[str] = None   # 相对项目目录的音频文件名
    audio_duration: Optional[float] = None
    word_timestamps: list[WordTimestamp] = Field(default_factory=list)
    # ---- 参考图（可选，v0.2.0）----
    image_path: Optional[str] = None  # 图片文件名，存 data/{pid}/images/
    image_mode: Literal["auto", "card", "background"] = "auto"
    image_fit: Literal["cover", "contain"] = "cover"


class Project(BaseModel):
    id: str = Field(default_factory=lambda: uuid.uuid4().hex[:12])
    title: str = "未命名项目"
    text: str = ""              # 原始文案
    theme: str = "clean-light"  # clean-light | warm-light | mint-light
    aspect: Aspect = "16:9"
    voice: str = "zh-CN-XiaoxiaoNeural"
    tts_engine: Literal["edge", "kokoro"] = "edge"
    fps: int = 30
    scenes: list[Scene] = Field(default_factory=list)
    status: Literal["draft", "scripted", "audio-ready", "rendering", "done"] = "draft"
    output_path: Optional[str] = None
    created_at: float = Field(default_factory=time.time)
    updated_at: float = Field(default_factory=time.time)

    def touch(self):
        self.updated_at = time.time()

    @property
    def total_duration(self) -> float:
        return sum(s.audio_duration or 0.0 for s in self.scenes)


# ---------------------------------------------------------------------------
# 主题定义 — CSS 变量（明亮简约风）
# ---------------------------------------------------------------------------
THEMES: dict[str, dict[str, str]] = {
    "clean-light": {
        "name": "清爽白",
        "bg": "#FAFBFC",
        "bg-accent": "#EEF2F7",
        "ink": "#1A2233",
        "ink-soft": "#5A6478",
        "accent": "#2B6CB0",
        "accent-soft": "#DCEAF8",
    },
    "warm-light": {
        "name": "暖阳橙",
        "bg": "#FFF9F2",
        "bg-accent": "#FDEEE0",
        "ink": "#33261A",
        "ink-soft": "#7A6A58",
        "accent": "#E07A2F",
        "accent-soft": "#FBE3CE",
    },
    "mint-light": {
        "name": "薄荷青",
        "bg": "#F4FBF9",
        "bg-accent": "#E0F2ED",
        "ink": "#17332C",
        "ink-soft": "#56756D",
        "accent": "#0E9488",
        "accent-soft": "#CBEDE7",
    },
}

LAYOUT_INFO = {
    "hero-center": "居中大标题 — 适合开场/金句/总结（有图时图片作全屏背景）",
    "split-content": "左文右卡 — 适合要点阐述（有图时图片放右侧卡片位）",
    "stat-highlight": "数字强调 — 适合数据/亮点（有图时图片作低存在感背景）",
}

# 中文语速：字/秒（用于规则估算，生成音频后以实测时长为准）
CN_SPEECH_RATE = 4.2
