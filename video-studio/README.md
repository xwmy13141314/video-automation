# Video Studio — 确定性视频生成引擎

文案 → 智能分镜 → TTS 配音 → 实时预览动效 → 渲染输出 MP4。

核心原则：**相同输入永远得到相同输出，渲染前就能看到真实动效。**

---

## 快速开始

```bash
cd video-studio
pip install -r requirements.txt
python run.py
# 浏览器打开 http://localhost:8765
```

首次运行自动安装 Playwright Chromium（约 100MB，使用国内镜像加速）。

### 手动安装 Chromium

```bash
python run.py --install
```

---

## 项目结构

```
video-studio/
├── app/
│   ├── __init__.py
│   ├── main.py                    # FastAPI 服务入口（API 路由定义）
│   ├── core/
│   │   ├── __init__.py
│   │   ├── models.py              # 数据模型（Project/Scene/Theme）+ 主题定义
│   │   ├── script_engine.py       # 剧本引擎（规则分镜 + LLM 预留）
│   │   ├── tts.py                 # TTS 双引擎（Edge TTS + Kokoro 预留）
│   │   ├── renderer.py            # 渲染管线（Playwright 逐帧截图 + FFmpeg 合成）
│   │   └── projects.py            # 项目持久化（JSON 文件存储）
│   ├── render_templates/
│   │   └── scene.html             # 场景模板（GSAP 动画 + CSS 主题变量）
│   └── static/
│       └── gsap.min.js            # GSAP 3.12.5 本地化（离线确定性渲染）
├── web/
│   └── index.html                 # 单页 Web UI
├── data/                          # 运行时项目数据（自动生成）
│   └── {project_id}/
│       ├── project.json           # 项目配置与分镜数据
│       ├── audio/                 # TTS 音频文件（scene_*.mp3）
│       ├── frames/                # Playwright 逐帧截图（f_000001.png ...）
│       └── output.mp4             # 最终渲染输出
├── run.py                         # 启动入口（自动安装 Chromium）
├── requirements.txt               # Python 依赖
├── smoke_test.py                  # 冒烟测试（剧本引擎+TTS+HTML）
├── e2e_test.py                    # 端到端测试（文案→MP4）
└── README.md                      # 本文件
```

---

## 架构

```
用户输入文案
      │
      ▼
┌──────────────────────────────────────────────────┐
│  剧本引擎 (script_engine.py)                      │
│  规则分镜：按句切分 → 均衡分组 → 布局分配          │
│  LLM 分镜：generate_scenes_llm()（接口预留）       │
└──────────────────┬───────────────────────────────┘
                   ▼
┌──────────────────────────────────────────────────┐
│  TTS 双引擎 (tts.py)                              │
│  synthesize(text, voice, engine)                  │
│  ├── engine="edge"  → Edge TTS 在线 → MP3 + 时长  │
│  ├── engine="kokoro"→ Kokoro 本地 → WAV + 时长    │
│  └── Kokoro 失败自动回退 Edge                     │
│  音频时长：ffprobe 优先，MP3 帧解析兜底            │
└──────────────────┬───────────────────────────────┘
                   ▼ 音频时长注入
┌──────────────────────────────────────────────────┐
│  模板系统 (scene.html + renderer.render_scene_html)│
│  GSAP timeline：总时长 === scene.audio_duration   │
│  预览模式：<script src="/static/gsap.min.js">     │
│  渲染模式：GSAP 源码内联（离线确定性）              │
│  3 布局 × 3 主题，CSS 变量驱动                     │
└──────────────────┬───────────────────────────────┘
                   ▼
┌──────────────────────────────────────────────────┐
│  渲染管线 (renderer.py)                           │
│  1. capture_frames()                              │
│     Playwright Chromium: goto(file://) →           │
│     wait(READY) → seekTo(t) → screenshot()        │
│     参数：--disable-lcd-text --font-render-hinting=none│
│  2. concat_audio()                                │
│     FFmpeg concat 各场景音频 → track.m4a           │
│  3. compose_video()                               │
│     FFmpeg: 帧序列 + 音频 → output.mp4             │
│     编码：H.264 CRF=18, AAC 192k, 30fps           │
└──────────────────┬───────────────────────────────┘
                   ▼
         output.mp4 (1920x1080, 30fps)
```

---

## 核心模块详解

### 1. 数据模型 (`app/core/models.py`)

```python
class Project(BaseModel):
    id: str               # 12 位 UUID 前缀
    title: str            # 项目标题
    text: str             # 原始文案
    theme: str            # clean-light | warm-light | mint-light
    aspect: str           # 16:9 | 9:16
    voice: str            # Edge TTS 声音 ID
    tts_engine: str       # edge | kokoro
    fps: int              # 默认 30
    scenes: list[Scene]   # 分镜列表
    status: str           # draft → scripted → audio-ready → rendering → done
    output_path: str      # 渲染输出文件名

class Scene(BaseModel):
    id: str               # 8 位 UUID 前缀
    layout: str           # hero-center | split-content | stat-highlight
    headline: str         # 画面主标题
    body: str             # 画面副文
    highlight: str        # 高亮数据（stat-highlight 用）
    narration: str        # 配音文案（TTS 输入）
    audio_path: str       # 音频文件名（相对 audio/ 目录）
    audio_duration: float # 实测音频时长（秒）
    word_timestamps: list # TTS 字级时间戳（预留字级同步）

THEMES = {
    "clean-light":  {"name": "清爽白", "bg": "#FAFBFC", "accent": "#2B6CB0", ...},
    "warm-light":   {"name": "暖阳橙", "bg": "#FFF9F2", "accent": "#E07A2F", ...},
    "mint-light":   {"name": "薄荷青", "bg": "#F4FBF9", "accent": "#0E9488", ...},
}
```

### 2. 剧本引擎 (`app/core/script_engine.py`)

| 函数 | 说明 |
|------|------|
| `split_sentences(text)` | 按标点符号切句（。！？；，、） |
| `estimate_duration(text)` | 估算时长（中文字数 / 4.2 字/秒） |
| `generate_scenes(text, target_scenes)` | 规则分镜：切句 → 均衡分组 → 布局分配 |
| `generate_scenes_llm(text)` | LLM 分镜（接口预留，需 API Key） |

**分镜策略**：
- 按句切分后，按估算时长均衡分组到 `target_scenes` 组
- 含数字/百分比的句子自动分配 `stat-highlight` 布局
- 提取每句首段作为 headline，剩余作为 body
- 每个场景的 narration = 分组内所有句子拼接

### 3. TTS 双引擎 (`app/core/tts.py`)

| 函数 | 说明 |
|------|------|
| `synthesize(text, voice, engine)` | 统一入口，engine="edge"\|"kokoro" |
| `edge_tts_synthesize(text, voice)` | Edge TTS 在线合成，3 次重试退避 |
| `kokoro_tts_synthesize(text, voice)` | Kokoro 本地合成（需 kokoro-onnx + 模型） |
| `audio_duration(data)` | 获取音频时长：ffprobe 优先，MP3 帧解析兜底 |

**Edge TTS 声音列表**：
| 名称 | Voice ID |
|------|----------|
| 晓晓（女·温暖） | zh-CN-XiaoxiaoNeural |
| 云希（男·沉稳） | zh-CN-YunxiNeural |
| 云扬（男·新闻） | zh-CN-YunyangNeural |
| 晓辰（女·活泼） | zh-CN-XiaochenNeural |
| 晓涵（女·柔和） | zh-CN-XiaohanNeural |

**Kokoro 集成方式**（待启用）：
```bash
pip install kokoro-onnx
# 下载模型到 video-studio/models/
# kokoro-v1.0.onnx + voices-v1.0.bin
```

### 4. 渲染管线 (`app/core/renderer.py`)

| 函数 | 说明 |
|------|------|
| `render_scene_html(project, scene, index, mode, ...)` | 生成场景 HTML（预览/渲染共用） |
| `capture_frames(project, workdir, on_progress)` | Playwright 逐帧截图 |
| `concat_audio(audio_paths, out)` | FFmpeg 拼接场景音频 |
| `compose_video(frames, audio, out, fps)` | FFmpeg 帧序列+音频 → MP4 |
| `render_project(project, workdir, on_progress)` | 完整渲染流程 |

**确定性保障措施**：
- GSAP 源码内联到渲染 HTML（消除网络依赖）
- Playwright 启动参数：`--disable-lcd-text` + `--font-render-hinting=none`（关闭次像素渲染）
- `seekTo(t)` 精确 seek 后截图，不依赖实时播放
- `window.READY` 标志确保页面完全加载后才开始截图

**渲染参数**：
- 分辨率：1920x1080（16:9）或 1080x1920（9:16）
- 帧率：30fps
- 视频编码：H.264 (libx264, CRF=18, preset=medium)
- 音频编码：AAC 192k
- 输出格式：MP4 (yuv420p, +faststart)

### 5. 场景模板 (`app/render_templates/scene.html`)

**模式切换**：
- `mode="preview"`：`<script src="/static/gsap.min.js">`（由 FastAPI 提供静态资源）
- `mode="render"`：GSAP 源码内联（`{{ gsap_inline }}`）

**GSAP 时间轴约束**：
```javascript
const tl = gsap.timeline({ paused: true });
// 动画总时长 = duration（来自 TTS 实测音频时长）
// 所有动画段被压缩到 [0, duration] 区间
tl.seek(t);  // Playwright 调用：精确 seek 到时间 t 后截图
```

**布局对应动效**：
- `hero-center`：headline 淡入+缩放，body 淡入，accent bar 滑入
- `split-content`：左列文字依次入场，右列卡片缩放+淡入
- `stat-highlight`：大数字弹跳入场，单位淡入，圆环装饰旋转

### 6. FastAPI 服务 (`app/main.py`)

完整 API 路由见下表。渲染为异步任务，通过 `/render/status` 轮询进度。

### 7. 项目持久化 (`app/core/projects.py`)

- 每个项目存储在 `data/{project_id}/` 目录
- `project.json`：Pydantic 模型序列化
- `audio/scene_*.mp3`：TTS 音频文件
- `frames/f_000001.png`：逐帧截图
- `output.mp4`：最终渲染输出

---

## API 接口

| 方法 | 路径 | 说明 | 请求体 |
|------|------|------|--------|
| GET | `/` | Web UI 页面 | — |
| GET | `/api/meta` | 主题/布局/声音列表 | — |
| POST | `/api/projects` | 创建项目 | `{title, text, theme, aspect, voice, target_scenes, use_llm}` |
| GET | `/api/projects` | 项目列表 | — |
| GET | `/api/projects/{id}` | 项目详情 | — |
| PUT | `/api/projects/{id}` | 更新项目 | `{完整 Project 对象}` |
| POST | `/api/projects/{id}/tts` | 生成全部配音 | — |
| POST | `/api/projects/{id}/tts/{sid}` | 重新生成单场景配音 | — |
| GET | `/api/projects/{id}/audio/{fname}` | 音频文件 | — |
| GET | `/api/projects/{id}/preview/{sid}` | 场景预览 HTML | — |
| POST | `/api/projects/{id}/render` | 启动渲染（异步） | — |
| GET | `/api/projects/{id}/render/status` | 渲染进度 | — |
| GET | `/api/projects/{id}/download` | 下载 MP4 | — |
| POST | `/api/projects/{id}/scenes/{sid}/image` | 上传场景参考图（multipart） | `file: jpg/png/webp` |
| DELETE | `/api/projects/{id}/scenes/{sid}/image` | 删除场景参考图 | — |
| GET | `/api/projects/{id}/images/{fname}` | 场景图片静态服务 | — |

### 示例：通过 API 生成视频

```bash
# 1. 创建项目
curl -X POST http://localhost:8765/api/projects \
  -H 'Content-Type: application/json' \
  -d '{
    "title": "咖啡知识分享",
    "text": "每天一杯咖啡，是都市人的仪式感。全球每天要喝掉22亿杯咖啡。其中超过60%的咖啡渣被直接丢弃。",
    "theme": "warm-light",
    "aspect": "16:9",
    "voice": "zh-CN-XiaoxiaoNeural"
  }'

# 2. 生成配音
curl -X POST http://localhost:8765/api/projects/{id}/tts

# 3. 预览（浏览器访问）
open http://localhost:8765/api/projects/{id}/preview/{scene_id}

# 4. 渲染
curl -X POST http://localhost:8765/api/projects/{id}/render

# 5. 轮询进度
curl http://localhost:8765/api/projects/{id}/render/status

# 6. 下载
curl -OJ http://localhost:8765/api/projects/{id}/download
```

---

## 模板系统

### 布局

| 布局 | 适用场景 | 动效描述 |
|------|---------|---------|
| `hero-center` | 开场/金句/总结 | 标题淡入+缩放，副文淡入，强调色横条滑入 |
| `split-content` | 要点阐述 | 左列文字依次入场，右列卡片缩放+淡入 |
| `stat-highlight` | 数据/亮点 | 大数字弹跳入场，单位淡入，圆环装饰旋转 |

### 主题

| 主题 ID | 名称 | 背景色 | 主色 | 副色 |
|---------|------|--------|------|------|
| `clean-light` | 清爽白 | #FAFBFC | #2B6CB0 | #1A2233 |
| `warm-light` | 暖阳橙 | #FFF9F2 | #E07A2F | #33261A |
| `mint-light` | 薄荷青 | #F4FBF9 | #0E9488 | #17332C |

主题通过 CSS 变量驱动，模板 HTML 中使用 `{{ theme.bg }}`、`{{ theme.accent }}` 等变量引用，切换主题只需改变量值。

---

## 测试

### 冒烟测试

```bash
python smoke_test.py
# 验证：剧本引擎切分 → TTS 合成 → HTML 渲染
```

### 端到端测试

```bash
python e2e_test.py
# 验证：文案 → 分镜 → TTS → Playwright 截图 → FFmpeg 合成 → MP4 输出
# 输出：data/{project_id}/output.mp4
```

### 已验证结果（2026-08-17）

- 输入：6 句中文文案（咖啡知识分享）
- 分镜：2 个场景（hero-center + stat-highlight）
- TTS：Edge TTS，总时长 19.7s（7.75s + 11.95s）
- 帧数：591 帧（7.75*30 + 11.95*30）
- 输出：MP4, 1920x1080, 30fps, 19.71s
- 音画同步：动画总长 = 音频时长，逐帧无跳帧

---

## 核心设计原则

### 1. 确定性优先

- GSAP 源码内联到渲染 HTML，消除网络依赖
- Playwright 关闭次像素渲染（`--disable-lcd-text`）
- `seekTo(t)` 精确 seek 截图，不依赖实时播放
- 相同输入 → 相同帧序列 → 相同 MP4

### 2. 音频主导

```javascript
// TTS 实测时长注入 GSAP 时间轴
const duration = scene.audio_duration;  // 来自 ffprobe 精确测量
const tl = gsap.timeline({ paused: true });
// 所有动画段被压缩到 [0, duration] 区间
// 动画总时长 === 音频时长 → 音画同步
```

### 3. 所见即所得

- 预览模式：浏览器实时播放 GSAP 动画 + `<audio>` 元素播放配音
- 渲染模式：Playwright 加载同一 HTML，逐帧 seekTo 截图
- 两种模式共用同一 `scene.html` 模板和 GSAP 时间轴

### 4. 明亮简约

- 3 套明亮主题（非暗色科技风）
- CSS 变量驱动，换主题只改变量
- 留白充足，字号大，视觉干净

---

## 开发说明

### 依赖安装

```bash
# Python 依赖
pip install -r requirements.txt

# Playwright Chromium（首次）
python -m playwright install chromium

# 国内镜像加速
PLAYWRIGHT_DOWNLOAD_HOST=https://cdn.npmmirror.com/binaries/playwright python -m playwright install chromium
```

### 环境要求

| 组件 | 最低版本 | 验证方式 |
|------|---------|---------|
| Python | 3.10+ | `python --version` |
| FFmpeg | 7.0+ | `ffmpeg -version` |
| Playwright | 1.45+ | `python -m playwright --version` |
| Chromium | 自动安装 | 首次运行自动下载 |

### 已知限制

1. **帧图保留**：MVP 阶段不自动清理 `frames/` 目录（避免批量删除触发安全 guard），长视频可能占用较多磁盘
2. **Edge TTS 在线**：当前默认使用 Edge TTS 需联网，确定性依赖微软服务稳定性
3. **单机渲染**：渲染过程为单线程逐帧截图，30 秒视频约需 3-5 分钟
4. **macOS only**：当前仅验证 macOS，Windows 支持规划中

## 场景参考图（v0.3.0）

用户可为任意分镜上传参考图，图片自动按布局出现在画面中，与文字动效、配音协同呈现。

### 支持格式

- jpg / png / webp，≤10MB
- 上传后服务端用 Pillow 统一转存 jpg（去 EXIF 旋转），确保渲染确定性

### 图片呈现规则

| 布局 | 图片位置 | 遮罩 | Ken Burns |
|------|---------|------|-----------|
| `split-content` | 右侧卡片位（替换原文字卡） | 无 | scale 1→1.06 |
| `hero-center` | 全屏背景层 | 0.42 轻遮罩 | scale 1→1.05 |
| `stat-highlight` | 全屏背景层 | 0.62 较重遮罩 | scale 1→1.05 |

可在 Web UI 手动指定「图片呈现」覆盖默认（自动/卡片位/全屏背景），以及「填充方式」（cover/contain）。

### 与 TTS 的关系

图片不影响配音。**换图/删图后只需重新渲染 MP4，无需重新 TTS。**

### 确定性保障

- 图片本地化存储，文件名固定 `{sid}.jpg`
- 渲染时通过 Playwright `file://` 协议加载本地绝对路径，无网络依赖
- Pillow 在上传时去 EXIF 旋转，消除方向不确定性
- Ken Burns 用固定 `power1.inOut` 缓动，时长锁死音频时长

### 后续路线

| 版本 | 目标 | 状态 |
|------|------|------|
| v0.2 | Kokoro 本地 TTS 集成 | ✅ 完成（2026-08-23） |
| v0.3 | **场景参考图（用户上传图片）** | ✅ 完成（2026-08-30） |
| v0.4 | LLM 智能分镜默认启用 | 待开始 |
| v0.5 | 更多动画模板（5+ 布局） | 待开始 |
| v0.6 | 桌面应用打包（Tauri/pywebview） | 待开始 |
| v0.7 | Windows 平台支持 | 待开始 |
| v1.0 | 正式发布 | 待开始 |
