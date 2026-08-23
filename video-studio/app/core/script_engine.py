"""剧本引擎 — 文案 → 分镜

规则切分打底：
1. 按标点切句
2. 依据目标场景数/目标时长贪心分组
3. 启发式布局分配（含数字 → stat-highlight，短句 → hero-center，其余轮换）

LLM 优化（可选）：设置 LLM_API_KEY + LLM_BASE_URL 环境变量后自动启用。
"""
from __future__ import annotations

import json
import os
import re

from .models import CN_SPEECH_RATE, Scene

_SENT_SPLIT = re.compile(r"[^。！？!?；;\n]+[。！？!?；;]*")
_NUMBER = re.compile(r"\d+(?:\.\d+)?[%万亿倍倍wW+％]?")
_STOPWORDS = set("的了是我们你他它这那有在和是被也不都很更最就才会但与及或等把让给从向着到为")


def split_sentences(text: str) -> list[str]:
    """切句，保留标点，过滤空白"""
    sents = []
    for m in _SENT_SPLIT.finditer(text.strip()):
        s = m.group().strip()
        if s:
            sents.append(s)
    return sents


def estimate_duration(text: str) -> float:
    """规则估算朗读时长（秒）"""
    clean = re.sub(r"[\s，。！？；：、,.!?;:\n]", "", text)
    return max(len(clean) / CN_SPEECH_RATE, 1.0)


def _extract_headline(sentence: str) -> str:
    """从句子提取短标题：优先冒号前段，否则截取前 N 字"""
    for sep in ("：", ":", "—", "——"):
        if sep in sentence:
            head = sentence.split(sep, 1)[0].strip()
            if 2 <= len(head) <= 20:
                return head
    clean = sentence.rstrip("。！？；.!?")
    if len(clean) <= 18:
        return clean
    return clean[:16]


def _extract_stat(sentence: str) -> str | None:
    """若句子含显著数字则返回，用于 stat-highlight"""
    nums = _NUMBER.findall(sentence)
    for n in nums:
        if len(n) >= 2 or n[-1] in "%％万亿倍wW+":
            return n
    return None


def _pick_layout(index: int, sentences: list[str]) -> tuple[str, str]:
    """启发式选择布局 → (layout, highlight)"""
    joined = "".join(sentences)
    stat = _extract_stat(joined)
    if index == 0:
        return "hero-center", ""
    if stat:
        return "stat-highlight", stat
    if len(joined) <= 40:
        return "hero-center", ""
    # 轮换分配，避免单调
    cycle = ["split-content", "hero-center", "stat-highlight"]
    layout = cycle[index % len(cycle)]
    return layout, stat or ""


def generate_scenes(text: str, target_scenes: int | None = None,
                    seconds_per_scene: float = 10.0) -> list[Scene]:
    """规则分镜主入口"""
    sentences = split_sentences(text)
    if not sentences:
        return []

    if target_scenes is None:
        # 依据语速估算总时长，按每场景目标时长分组
        target_scenes = max(1, round(sum(estimate_duration(s) for s in sentences) / seconds_per_scene))
    target_scenes = max(1, min(target_scenes, len(sentences)))

    durations = [estimate_duration(s) for s in sentences]
    total = sum(durations)
    target_each = total / target_scenes

    # 均衡分组：句子贪心入组，组累计时长达到目标 75% 即推进到下一组
    groups: list[list[str]] = [[] for _ in range(target_scenes)]
    gi = 0
    for i, s in enumerate(sentences):
        groups[gi].append(s)
        remaining_groups = target_scenes - gi - 1
        sentences_left = len(sentences) - (i + 1)
        group_dur = sum(estimate_duration(x) for x in groups[gi])
        if remaining_groups > 0 and group_dur >= target_each * 0.75 and sentences_left >= remaining_groups:
            gi += 1
    # 兜底：空组过滤
    groups = [g for g in groups if g] or [sentences]

    scenes: list[Scene] = []
    for i, group in enumerate(groups):
        joined = "".join(group)
        headline = _extract_headline(group[0])
        # 标题若就是全部内容，正文留空
        body_full = "".join(group[1:]) or ("" if joined == headline else joined[len(headline):].lstrip("：:，, "))
        layout, highlight = _pick_layout(i, group)
        scenes.append(Scene(
            layout=layout,
            headline=headline,
            body=body_full[:60],
            highlight=highlight,
            narration=joined,
        ))
    return scenes


# ---------------------------------------------------------------------------
# LLM 分镜（可选，需环境变量）
# ---------------------------------------------------------------------------
LLM_PROMPT = """你是短视频分镜师。把下面的文案切分为分镜剧本，输出 JSON 数组，每项：
{{"headline": "画面主标题(≤12字)", "body": "画面副文(≤40字，可空)", "highlight": "强调数字/词(可空)", "narration": "本镜配音原文(必须是原文子串，不增删内容)"}}
要求：3-8 个分镜；narration 拼起来约等于原文；有数字时优先用 stat-highlight 思路提炼 highlight。
文案：
{text}"""


async def generate_scenes_llm(text: str) -> list[Scene] | None:
    """可选 LLM 分镜。未配置则返回 None（回退规则）。"""
    api_key = os.environ.get("LLM_API_KEY")
    if not api_key:
        return None
    base_url = os.environ.get("LLM_BASE_URL", "https://api.openai.com/v1")
    model = os.environ.get("LLM_MODEL", "gpt-4o-mini")
    try:
        import httpx
        async with httpx.AsyncClient(timeout=60) as client:
            resp = await client.post(
                f"{base_url.rstrip('/')}/chat/completions",
                headers={"Authorization": f"Bearer {api_key}"},
                json={
                    "model": model,
                    "messages": [{"role": "user", "content": LLM_PROMPT.format(text=text)}],
                    "temperature": 0.3,
                },
            )
            resp.raise_for_status()
            content = resp.json()["choices"][0]["message"]["content"]
            m = re.search(r"\[.*\]", content, re.S)
            if not m:
                return None
            items = json.loads(m.group())
            layouts = ["hero-center", "split-content", "stat-highlight"]
            scenes = []
            for i, it in enumerate(items):
                layout = "stat-highlight" if it.get("highlight") else (
                    "hero-center" if i == 0 or len(it.get("body", "")) < 10 else "split-content")
                if layout == "stat-highlight" and not it.get("highlight"):
                    layout = "split-content"
                scenes.append(Scene(
                    layout=layout if layout in layouts else "split-content",
                    headline=it.get("headline", "")[:20],
                    body=it.get("body", "")[:60],
                    highlight=it.get("highlight", "")[:12],
                    narration=it.get("narration", ""),
                ))
            return [s for s in scenes if s.narration] or None
    except Exception:
        return None
