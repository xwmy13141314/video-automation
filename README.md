# 视频自动化工具

> **确定性视频生成引擎** — 输入一段文案，生成带配音的短视频，渲染前就能看到它动起来的样子。

![Status: MVP](https://img.shields.io/badge/Status-MVP_v0.1-orange)
![Local First](https://img.shields.io/badge/部署-本地运行-green)
![Platform: macOS](https://img.shields.io/badge/平台-macOS-blue)

---

## 一句话说明

**输入文案 → 智能分镜 → TTS 配音 → 实时预览动效 → 渲染输出 MP4。** 相同输入永远得到相同输出，没有"盲盒焦虑"。

---

## 当前状态（v0.3.0 — 场景参考图已上线）

| 模块 | 状态 | 说明 |
|------|------|------|
| **剧本引擎** | ✅ 已实现 | 规则分镜（按句切分+均衡分组），LLM 接口预留 |
| **TTS 配音** | ✅ 已实现 | Edge TTS 在线（默认）+ Kokoro 本地（接口预留） |
| **实时预览** | ✅ 已实现 | 浏览器播放 GSAP 动画 + 音频同步 |
| **确定性渲染** | ✅ 已实现 | Playwright 逐帧截图 → FFmpeg 合成 MP4 |
| **场景参考图** | ✅ 已实现（v0.3.0） | 用户上传图片，按布局呈现（卡片位/全屏背景）+ Ken Burns 推近 |
| **音画同步** | ✅ 已实现 | TTS 时长注入 GSAP 时间轴，动画总长 = 音频时长 |
| **模板系统** | ✅ 已实现 | 3 套布局 + 3 套明亮简约主题 |
| **Web UI** | ✅ 已实现 | 单页应用：文案→编辑→预览→渲染→下载 |
| **Kokoro 本地 TTS** | ✅ 已实现 | 离线合成（默认引擎），5 种中文声音 |
| **桌面应用打包** | 待开始 | 计划 Tauri/pywebview |
| **LLM 智能分镜** | 待开始 | 接口已预留，需 API Key |
| **Windows 支持** | 待开始 | 当前仅 macOS |

---

## 快速开始

### 环境要求

- **macOS**（Windows 支持规划中）
- **Python 3.10+**
- **FFmpeg**（系统已安装，`brew install ffmpeg`）
- **Playwright Chromium**（首次运行自动安装，约 100MB）

### 安装与启动

```bash
cd video-studio
python run.py
# 浏览器打开 http://localhost:8765
```

- **本机（WorkBuddy 环境）**：`run.py` 检测到当前 Python 缺依赖时，会自动切换到依赖齐全的隔离环境重启，无需手动安装。
- **全新环境**：先 `pip install -r requirements.txt` 再启动。
- **本地语音（推荐）**：下载 Kokoro 中文模型到 `video-studio/models/`（约 330MB，一次性）：
  ```bash
  cd video-studio/models
  curl -LO https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.1/kokoro-v1.1-zh.onnx
  curl -LO https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.1/voices-v1.1-zh.bin
  ```

首次运行会自动安装 Playwright Chromium（使用国内镜像加速）。

### 使用流程

1. **输入文案** — 在 Web UI 中粘贴或输入口播文案
2. **自动分镜** — 系统自动按句切分并均衡分组为多个分镜
3. **编辑分镜** — 调整每个分镜的标题、副文、高亮数据、布局模板
4. **生成配音** — 选择声音，一键生成全部场景的 TTS 音频
5. **预览** — 逐场景预览动画 + 配音效果
6. **渲染** — 确认满意后点击渲染，输出 1080P MP4

---

## 项目结构

```
视频自动化/
├── video-studio/              # 主项目（Video Studio v0.1）
│   ├── app/
│   │   ├── main.py            # FastAPI 服务（API 路由）
│   │   ├── core/
│   │   │   ├── models.py      # 数据模型 + 主题定义
│   │   │   ├── script_engine.py  # 剧本引擎（规则分镜+LLM预留）
│   │   │   ├── tts.py         # TTS 双引擎（Edge+Kokoro）
│   │   │   ├── renderer.py    # 渲染管线（Playwright+FFmpeg）
│   │   │   └── projects.py    # 项目持久化
│   │   ├── render_templates/
│   │   │   └── scene.html     # 场景模板（GSAP 动画 + CSS 主题）
│   │   └── static/
│   │       └── gsap.min.js    # GSAP 3 本地化（离线确定性）
│   ├── web/
│   │   └── index.html         # 单页 Web UI
│   ├── run.py                 # 启动入口
│   ├── requirements.txt       # Python 依赖
│   ├── smoke_test.py          # 冒烟测试
│   ├── e2e_test.py            # 端到端测试
│   └── data/                  # 项目数据（运行时生成）
│       └── {project_id}/
│           ├── project.json   # 项目配置
│           ├── audio/         # TTS 音频文件
│           ├── frames/        # 逐帧截图
│           └── output.mp4     # 最终视频
├── 自动化视频工具/              # 旧版 MVP 原型（已归档，参考用）
├── PRD-视频自动化工具v3.0.md   # 产品需求文档
├── 开发评估报告.md              # 开发环境评估报告
├── CHANGELOG.md               # 变更记录
├── AI-PPT技能对比分析报告.md   # PPT 技能调研（保留，未开发）
├── PPT-HTML综合技能设计方案.md # DeckForge 设计方案（保留，未开发）
└── README.md                  # 本文件
```

---

## 技术架构

```
用户输入文案
      │
      ▼
┌─────────────────────────────────────────────┐
│  剧本引擎 (script_engine.py)                  │
│  规则分镜：按句切分 → 均衡分组 → 布局分配      │
│  LLM 分镜：接口预留（可选启用）                │
└──────────────────┬──────────────────────────┘
                   ▼
┌─────────────────────────────────────────────┐
│  TTS 双引擎 (tts.py)                         │
│  Edge TTS（在线，默认）→ MP3 + 精确时长       │
│  Kokoro（本地，可选）→ WAV + 精确时长         │
│  统一接口：Kokoro 失败自动回退 Edge           │
└──────────────────┬──────────────────────────┘
                   ▼ 音频时长注入
┌─────────────────────────────────────────────┐
│  模板系统 (scene.html)                       │
│  GSAP 时间轴：总时长 === 音频时长（音画同步）  │
│  3 套布局 × 3 套主题，CSS 变量驱动            │
│  预览与渲染共用同一模板（所见即所得）          │
└──────────────────┬──────────────────────────┘
                   ▼
┌─────────────────────────────────────────────┐
│  渲染管线 (renderer.py)                      │
│  Playwright 无头 Chromium：seekTo(t) 逐帧截图 │
│  GSAP 源码内联（离线确定性）                  │
│  FFmpeg：帧序列 + 拼接音频 → MP4 (1080P/30fps)│
└──────────────────┬──────────────────────────┘
                   ▼
         输出: 1920x1080 MP4
```

### 核心设计原则

1. **确定性优先** — 相同输入永远产生相同输出。GSAP 源码内联，Playwright 关闭次像素渲染
2. **音频主导** — TTS 时长硬约束 GSAP 时间轴总长，动画不超过音频时长
3. **所见即所得** — 预览和渲染使用同一 HTML 模板和 GSAP 时间轴
4. **明亮简约** — CSS 变量驱动的多主题系统，非暗色科技风

---

## 技术栈

| 领域 | 技术 | 版本 | 说明 |
|------|------|------|------|
| **后端** | Python + FastAPI | 3.13 / 0.115+ | API 服务 |
| **渲染** | Playwright | 1.45+ | 无头 Chromium 逐帧截图 |
| **合成** | FFmpeg | 8.1+ | 帧序列+音频 → MP4 |
| **动画** | GSAP 3 | 3.12.5 | 确定性时间轴（本地化） |
| **TTS** | Edge TTS / Kokoro | 7.2.8 / 0.6.1 | 双引擎，在线+本地，互为兜底 |
| **前端** | 原生 HTML/JS | — | 单页应用，无构建工具 |
| **模板** | Jinja2 | 3.1+ | HTML 模板渲染 |
| **数据** | Pydantic + JSON | 2.7+ | 数据模型 + 文件持久化 |

---

## API 接口

| 方法 | 路径 | 说明 |
|------|------|------|
| GET | `/api/meta` | 获取主题、布局、声音列表 |
| POST | `/api/projects` | 创建项目（文案 → 分镜） |
| GET | `/api/projects` | 项目列表 |
| GET | `/api/projects/{id}` | 项目详情 |
| PUT | `/api/projects/{id}` | 更新项目（编辑分镜/设置） |
| POST | `/api/projects/{id}/tts` | 生成全部场景配音 |
| POST | `/api/projects/{id}/tts/{sid}` | 重新生成单场景配音 |
| GET | `/api/projects/{id}/audio/{fname}` | 音频文件 |
| GET | `/api/projects/{id}/preview/{sid}` | 场景预览 HTML |
| POST | `/api/projects/{id}/render` | 启动渲染（异步） |
| GET | `/api/projects/{id}/render/status` | 渲染进度 |
| GET | `/api/projects/{id}/download` | 下载 MP4 |
| POST | `/api/projects/{id}/scenes/{sid}/image` | 上传场景参考图（multipart） |
| DELETE | `/api/projects/{id}/scenes/{sid}/image` | 删除场景参考图 |
| GET | `/api/projects/{id}/images/{fname}` | 场景图片静态服务 |

---

## 模板系统

### 布局

| 布局 | 适用场景 | 动效 |
|------|---------|------|
| `hero-center` | 开场/金句/总结 | 标题淡入 + 缩放强调 |
| `split-content` | 要点阐述 | 左文右卡，依次入场 |
| `stat-highlight` | 数据/亮点 | 数字滚动 + 圆环装饰 |

### 主题

| 主题 | 名称 | 主色 | 背景 |
|------|------|------|------|
| `clean-light` | 清爽白 | #2B6CB0 | #FAFBFC |
| `warm-light` | 暖阳橙 | #E07A2F | #FFF9F2 |
| `mint-light` | 薄荷青 | #0E9488 | #F4FBF9 |

---

## 开发路线

### 已完成

- **v0.1.0** (2026-08-17)：端到端闭环 — 文案→分镜→TTS→预览→MP4
- **v0.1.1** (2026-08-23)：修复 Edge TTS 在被拦截网络下配音失败 — 自动探测系统代理
- **v0.2.0** (2026-08-23)：Kokoro 本地 TTS 集成 — 离线合成、双引擎互为兜底
- **v0.3.0** (2026-08-30)：**场景参考图** — 用户上传图片，按布局呈现卡片位/全屏背景，含 Ken Burns 推近动画

### 规划中

| 版本 | 目标 |
|------|------|
| v0.4 | LLM 智能分镜默认启用 |
| v0.4 | 更多动画模板（5+ 布局） |
| v0.5 | 桌面应用打包（Tauri/pywebview） |
| v0.6 | Windows 平台支持 |
| v1.0 | 正式发布 |

详见 [CHANGELOG.md](CHANGELOG.md)。

---

## 相关文档

| 文档 | 说明 |
|------|------|
| [CHANGELOG.md](CHANGELOG.md) | 完整变更记录 |
| [PRD-视频自动化工具v3.0.md](PRD-视频自动化工具v3.0.md) | 产品需求文档（含 v3.1 实现状态附录） |
| [开发评估报告.md](开发评估报告.md) | 开发环境评估（含实际结果附录） |
| [video-studio/README.md](video-studio/README.md) | Video Studio 详细开发文档 |

---

## 许可证

MIT License
