"""TTS 双引擎 — Edge TTS（在线）+ Kokoro（本地，可选）

统一接口：synthesize(text, voice) -> (audio_bytes_mp3, duration, word_timestamps)
"""
from __future__ import annotations

import asyncio
import re
import struct
from dataclasses import dataclass, field
from pathlib import Path

from .models import WordTimestamp


@dataclass
class TTSResult:
    audio: bytes                # mp3
    duration: float             # 秒（实测）
    words: list[WordTimestamp] = field(default_factory=list)
    engine: str = "edge"


# ---------------------------------------------------------------------------
# Edge TTS（默认引擎，在线）
# ---------------------------------------------------------------------------
EDGE_VOICES = {
    "晓晓（女·温暖）": "zh-CN-XiaoxiaoNeural",
    "云希（男·沉稳）": "zh-CN-YunxiNeural",
    "云扬（男·新闻）": "zh-CN-YunyangNeural",
    "晓辰（女·活泼）": "zh-CN-XiaochenNeural",
    "晓涵（女·柔和）": "zh-CN-XiaohanNeural",
}


def _detect_proxy() -> str | None:
    """代理地址：优先环境变量，其次 macOS 系统代理设置（Edge 语音接口在部分网络下需代理可达）"""
    import os
    for key in ("HTTPS_PROXY", "https_proxy", "HTTP_PROXY", "http_proxy"):
        if os.environ.get(key):
            return os.environ[key]
    try:
        import subprocess
        out = subprocess.run(["scutil", "--proxy"], capture_output=True,
                             text=True, timeout=2).stdout
        if "HTTPSEnable : 1" in out:
            host = re.search(r"HTTPSProxy\s*:\s*(\S+)", out)
            port = re.search(r"HTTPSPort\s*:\s*(\d+)", out)
            if host and port:
                return f"http://{host.group(1)}:{port.group(1)}"
    except Exception:
        pass
    return None


async def edge_tts_synthesize(text: str, voice: str = "zh-CN-XiaoxiaoNeural",
                              retries: int = 3) -> TTSResult:
    """Edge TTS 在线合成，带重试（应对服务偶发连接重置）。

    配置了系统/环境代理时优先走代理访问微软语音接口；
    若代理持续失败，最后一次尝试改为直连（代理可能已关闭）。
    """
    import edge_tts

    proxy = _detect_proxy()
    last_err = None
    for attempt in range(retries):
        use_proxy = proxy if (proxy and attempt < retries - 1) else None
        try:
            communicate = edge_tts.Communicate(text=text, voice=voice, rate="+8%", proxy=use_proxy)
            audio = bytearray()
            words: list[WordTimestamp] = []
            async for chunk in communicate.stream():
                if chunk["type"] == "audio":
                    audio.extend(chunk["data"])
                elif chunk["type"] == "WordBoundary":
                    words.append(WordTimestamp(
                        word=chunk["text"],
                        offset=chunk["offset"] / 1e7,       # 100ns → s
                        duration=chunk["duration"] / 1e7,
                    ))
            if audio:
                return TTSResult(bytes(audio), audio_duration(bytes(audio)), words, engine="edge")
        except Exception as e:
            last_err = e
            await asyncio.sleep(1.0 * (attempt + 1))  # 退避等待
    raise RuntimeError(f"Edge TTS 连续 {retries} 次失败：{last_err}")


# ---------------------------------------------------------------------------
# Kokoro（本地引擎；kokoro-onnx 包 + models/kokoro-v1.1-zh.onnx 中文模型）
# ---------------------------------------------------------------------------
KOKORO_MODEL = Path(__file__).resolve().parent.parent.parent / "models" / "kokoro-v1.1-zh.onnx"
KOKORO_VOICES_FILE = KOKORO_MODEL.with_name("voices-v1.1-zh.bin")
_kokoro_instance = None

# 声音映射（Kokoro 中文声库 v1.1-zh：女声 zf_ 起，男声 zm_009 起）
KOKORO_VOICES = {
    "智菲（女·温柔）": "zf_001",
    "智蕾（女·活泼）": "zf_002",
    "智琳（女·知性）": "zf_003",
    "智川（男·磁性）": "zm_009",
    "智远（男·稳重）": "zm_010",
}

# 跨引擎兜底声音映射（一边失败自动换另一边时使用）
VOICE_CROSS_MAP = {
    "zh-CN-XiaoxiaoNeural": "zf_001", "zf_001": "zh-CN-XiaoxiaoNeural",
    "zh-CN-XiaochenNeural": "zf_002", "zf_002": "zh-CN-XiaochenNeural",
    "zh-CN-XiaohanNeural": "zf_003",   "zf_003": "zh-CN-XiaohanNeural",
    "zh-CN-YunxiNeural": "zm_009",     "zm_009": "zh-CN-YunxiNeural",
    "zh-CN-YunyangNeural": "zm_010",   "zm_010": "zh-CN-YunyangNeural",
}


def kokoro_available() -> bool:
    try:
        import kokoro_onnx  # noqa
    except ImportError:
        return False
    return KOKORO_MODEL.exists() and KOKORO_VOICES_FILE.exists()


async def kokoro_tts_synthesize(text: str, voice: str = "zf_001") -> TTSResult:
    """Kokoro 本地合成（离线、确定性）。CPU 推理放线程池，避免阻塞事件循环。"""
    loop = asyncio.get_running_loop()

    def _synth() -> tuple[bytes, float]:
        global _kokoro_instance
        if _kokoro_instance is None:
            from kokoro_onnx import Kokoro
            _kokoro_instance = Kokoro(str(KOKORO_MODEL), str(KOKORO_VOICES_FILE))
        # espeak-ng 的普通话语言码是 "cmn"（非 "zh"）
        audio, sample_rate = _kokoro_instance.create(text, voice=voice, speed=1.0, lang="cmn")
        import numpy as np
        pcm = (np.clip(audio, -1.0, 1.0) * 32767).astype("<i2").tobytes()
        return pcm_to_wav(pcm, sample_rate), len(audio) / sample_rate

    wav, duration = await loop.run_in_executor(None, _synth)
    return TTSResult(wav, duration, engine="kokoro")


def pcm_to_wav(pcm: bytes, sample_rate: int, channels: int = 1, width: int = 2) -> bytes:
    data = b"".join(struct.pack("<h", int(max(-1, min(1, s)) * 32767))
                    for s in pcm) if isinstance(pcm[0], float) else pcm
    header = struct.pack(
        "<4sI4s4sIHHIIHH4sI",
        b"RIFF", 36 + len(data), b"WAVE", b"fmt ", 16,
        1, channels, sample_rate, sample_rate * channels * width, channels * width, width,
        b"data", len(data))
    return header + data


# ---------------------------------------------------------------------------
# 统一入口
# ---------------------------------------------------------------------------
async def synthesize(text: str, voice: str, engine: str = "edge") -> TTSResult:
    text = text.strip()
    if not text:
        raise ValueError("配音文案为空")
    if engine == "kokoro":
        if kokoro_available():
            try:
                return await kokoro_tts_synthesize(text, voice)
            except Exception:
                pass  # 本地引擎失败自动回退 Edge
        return await edge_tts_synthesize(text, VOICE_CROSS_MAP.get(voice, "zh-CN-XiaoxiaoNeural"))
    # 默认 Edge 在线；失败（如未开代理）时若本地可用自动回退
    try:
        return await edge_tts_synthesize(text, voice)
    except Exception:
        if kokoro_available():
            return await kokoro_tts_synthesize(text, VOICE_CROSS_MAP.get(voice, "zf_001"))
        raise


# ---------------------------------------------------------------------------
# 工具：获取音频时长（优先 ffprobe，回退 MP3 帧解析）
# ---------------------------------------------------------------------------
def audio_duration(data: bytes) -> float:
    import shutil, subprocess, tempfile
    probe = shutil.which("ffprobe")
    if probe:
        try:
            with tempfile.NamedTemporaryFile(suffix=".mp3", delete=False) as f:
                f.write(data)
                tmp = f.name
            out = subprocess.run(
                [probe, "-v", "error", "-show_entries", "format=duration",
                 "-of", "default=noprint_wrappers=1:nokey=1", tmp],
                capture_output=True, text=True, timeout=10)
            import os; os.unlink(tmp)
            return float(out.stdout.strip())
        except Exception:
            pass
    return _mp3_duration_frames(data)


def mp3_duration(data: bytes) -> float:
    return audio_duration(data)


def _mp3_duration_frames(data: bytes) -> float:
    BITRATES_V1L3 = [0, 32, 40, 48, 56, 64, 80, 96, 112, 128, 160, 192, 224, 256, 320, 0]
    BITRATES_V2L3 = [0, 8, 16, 24, 32, 40, 48, 56, 64, 80, 96, 112, 128, 144, 160, 0]
    SAMPLES_V1 = 1152   # MPEG1 Layer3
    SAMPLES_V2 = 576    # MPEG2/2.5 Layer3

    i, duration = 0, 0.0
    skip_id3(data)
    size = len(data)
    while i < size - 4:
        if data[i] == 0xFF and (data[i + 1] & 0xE0) == 0xE0:
            b1, b2 = data[i + 1], data[i + 2]
            version = (b1 >> 3) & 0x03       # 3=MPEG1, 2=MPEG2, 0=MPEG2.5
            layer = (b1 >> 1) & 0x03          # 1=Layer3
            bitrate_idx = (b2 >> 4) & 0x0F
            sr_idx = (b2 >> 2) & 0x03
            padding = (b2 >> 1) & 0x01
            if version in (0, 2, 3) and layer == 1 and bitrate_idx not in (0, 15) and sr_idx != 3:
                v1 = version == 3
                bitrates = BITRATES_V1L3 if v1 else BITRATES_V2L3
                sample_rates = ([44100, 48000, 32000] if v1 else
                                [22050, 24000, 16000] if version == 2 else
                                [11025, 12000, 8000])
                bitrate = bitrates[bitrate_idx] * 1000
                sr = sample_rates[sr_idx]
                samples = SAMPLES_V1 if v1 else SAMPLES_V2
                frame_len = samples // 8 * bitrate // sr + padding
                duration += samples / sr
                i += frame_len
                continue
        i += 1
    return duration


def skip_id3(data: bytes) -> None:
    return  # 帧循环已能跳过非帧字节
