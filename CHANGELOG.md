# 变更记录 (CHANGELOG)

本项目所有重要变更记录。格式遵循 [Keep a Changelog](https://keepachangelog.com/) 原则。

---

## [v0.3.0] — 2026-08-30

### 场景参考图功能（用户自备图片素材）

用户可为任意分镜上传参考图（jpg/png/webp ≤10MB），图片自动按布局出现在画面中，与文字动效、配音协同呈现。

#### 新增

- **数据模型**（`app/core/models.py`）
  - `Scene` 新增 3 个可选字段：`image_path` / `image_mode` / `image_fit`，Pydantic 自动兼容旧项目
- **上传 API**（`app/main.py`）
  - `POST /api/projects/{pid}/scenes/{sid}/image`（multipart 上传）
  - `DELETE /api/projects/{pid}/scenes/{sid}/image`
  - `GET /api/projects/{pid}/images/{fname}`（静态服务）
- **图片规范化**（`app/core/projects.py`）
  - Pillow 统一转存 jpg，去 EXIF 旋转，限制最长边 2048，JPEG quality=90 — 消除旋转不确定性
  - 文件名固定为 `{sid}.jpg`，同名覆盖即换图
- **场景模板**（`app/render_templates/scene.html`）
  - 新增 `.bg-image` / `.bg-veil` / `.img-card` 三套样式
  - 新增 z-index 层级：背景图 0 < 遮罩 1 < 装饰 2 < 内容 3
  - GSAP 动画：Ken Burns 缓慢推近（scale 1.0→1.05/1.06，确定性 `power1.inOut`）
  - READY 标志改为等待所有 `<img>` 加载完成（含 4s 兜底防阻塞）
- **渲染管线**（`app/core/renderer.py`）
  - `render_scene_html()` 新增 `image_url` 参数
  - 渲染模式注入本地绝对路径（`file://` 页面直接加载，无网络依赖）
  - 预览模式注入 HTTP URL
- **Web UI**（`web/index.html`）
  - 分镜卡片新增「参考图」槽位：未上传显示虚线框，已上传显示缩略图+替换/删除按钮
  - 已上传图片显示两个下拉：「图片呈现」（自动/卡片位/全屏背景）、「填充方式」（cover/contain）

#### 图片呈现规则（自动模式）

| 布局 | 图片位置 | 遮罩强度 |
|------|---------|---------|
| `split-content` | 右侧卡片位（替换原文字卡） | 无（图片即卡片） |
| `hero-center` | 全屏背景层 | 0.42（轻遮罩） |
| `stat-highlight` | 全屏背景层 | 0.62（较重遮罩，保证大数字可读） |

#### 设计决策

- **Ken Burns 缓慢推近**默认开启（scale 1.0→1.05/1.06，power1.inOut，时长=音频时长）
- **图片不影响配音**：换图只需重新渲染，无需重新 TTS
- **确定性不受影响**：图片本地化、去 EXIF、固定文件名、确定性缓动

#### 验证

- E2E 测试脚本：`image_e2e_test.py`
- 验证案例：split-content 卡片位（1200x1200 橙色测试图）+ hero-center 全屏背景（1600x900 蓝色测试图）
- 输出：16.6s MP4，画面中图片完整呈现、文字清晰可读

#### 依赖

- 新增 `pillow>=10.0`、`python-multipart>=0.0.9`（已写入 `requirements.txt`）

---

## [v0.2.0] — 2026-08-23

### Kokoro 本地 TTS 集成（v0.2 目标达成）

配音不再依赖网络与代理：本地 CPU 离线合成，与 Edge 在线引擎互为兜底。

#### 新增

- **Kokoro 中文引擎**（`app/core/tts.py`）
  - 采用官方中文专用模型 `kokoro-v1.1-zh.onnx` + `voices-v1.1-zh.bin`（约 330MB，gitignore 排除，按 README 下载）
  - CPU 推理放线程池执行，不阻塞服务事件循环
  - `kokoro_available()` 升级：包 + 模型文件同时就绪才判定可用
  - 5 种中文声音（智菲/智蕾/智琳/智川/智远，女 3 男 2）

- **双引擎互为兜底**（`synthesize()`）
  - 本地引擎失败 → 自动切 Edge 在线（跨引擎声音自动映射）
  - Edge 在线失败（如未开代理）→ 本地可用时自动切 Kokoro
  - 兑现 v0.1.0 的"统一接口，自动回退"设计

- **引擎选择接入全链路**
  - `/api/meta` 新增 `engines`（各引擎声音列表 + 可用性）
  - 创建项目接口新增 `tts_engine` 字段
  - Web UI 新增"配音引擎"下拉：本地合成（离线）/ 微软在线（需代理），可用时默认本地
  - Kokoro 音频以 WAV 落盘（`.wav`，渲染与预览均已兼容）

#### 背景

- 微软语音接口（speech.platform.bing.com）在部分网络下直连被重置，v0.1.1 已通过代理探测修复，但依赖代理开启；本地引擎彻底消除该依赖。

---

## [v0.1.1] — 2026-08-23

### 修复

- **Edge TTS 网络适配**：微软语音接口（speech.platform.bing.com）在部分网络下直连被重置，导致配音全部失败。新增代理自动探测（环境变量 → macOS 系统代理）并透传给 edge-tts；代理持续失败时最后一次自动改为直连兜底。
- **配音报错可读化**：TTS 失败不再返回裸 500 "Internal Server Error"，改为 502 + 具体原因，前端提示直接可见。

---

## [v0.1.0] — 2026-08-17

### Video Studio 端到端 MVP 完成

从零搭建 `video-studio/` 项目，完整跑通"文案 → 智能分镜 → TTS 配音 → 实时预览 → 渲染输出 MP4"的端到端闭环。

#### 新增

- **项目架构** (`video-studio/`)
  - FastAPI 后端 + 单页 Web UI，本地 localhost:8765 即桌面形态
  - Python 3.13 managed venv 隔离环境
  - 项目 JSON 持久化（`data/{project_id}/project.json`）

- **剧本引擎** (`app/core/script_engine.py`)
  - 规则分镜：按句切分（标点符号优先）+ 均衡分组（按时长估算）
  - 自动识别含数字/百分比的句子并分配 `stat-highlight` 布局
  - 估算时长基于中文语速 4.2 字/秒
  - LLM 分镜接口已预留（`generate_scenes_llm`），需 API Key

- **TTS 双引擎** (`app/core/tts.py`)
  - Edge TTS 在线引擎（默认）：5 种中文声音，带 3 次重试退避
  - Kokoro 本地引擎接口预留：`kokoro_available()` + `kokoro_tts_synthesize()`
  - 音频时长获取：ffprobe 优先，MP3 帧头解析兜底
  - 字级时间戳采集（`WordTimestamp`），为未来字级同步预留
  - 统一入口 `synthesize()`：Kokoro 失败自动回退 Edge

- **模板系统** (`app/render_templates/scene.html`)
  - 3 套布局：`hero-center`（居中大标题）、`split-content`（左文右卡）、`stat-highlight`（数字强调）
  - 3 套明亮简约主题：`clean-light`（清爽白）、`warm-light`（暖阳橙）、`mint-light`（薄荷青）
  - CSS 变量驱动主题切换
  - GSAP 3 动画时间轴：总时长 = 音频时长（音画同步核心）
  - 预览与渲染共用同一模板（所见即所得）

- **渲染管线** (`app/core/renderer.py`)
  - Playwright 无头 Chromium 逐帧截图：`seekTo(t)` 精确 seek 后截图
  - 渲染参数：`--disable-lcd-text` + `--font-render-hinting=none`（帧间一致性）
  - GSAP 源码内联（渲染模式），消除网络依赖，保证离线确定性
  - FFmpeg 合成：帧序列 + 拼接音频 → MP4 (1920x1080@30fps, H.264, AAC 192k)
  - 异步渲染 + 进度回调

- **Web UI** (`web/index.html`)
  - 单页应用：文案输入 → 分镜编辑 → 模板选择 → 配音试听 → 预览 → 渲染导出
  - 实时预览：iframe 加载场景 HTML，GSAP 动画 + 音频同步播放
  - 渲染进度轮询显示

- **启动入口** (`run.py`)
  - 自动检测并安装 Playwright Chromium
  - 国内镜像加速（npmmirror CDN）
  - WorkBuddy managed Python 环境自动适配

- **API 服务** (`app/main.py`)
  - 完整 RESTful API：项目 CRUD / TTS / 预览 / 渲染 / 下载
  - 静态资源服务（GSAP 本地化）
  - 异步渲染任务管理（内存态进度）

- **测试脚本**
  - `smoke_test.py`：剧本引擎 + TTS + HTML 渲染冒烟测试
  - `e2e_test.py`：端到端渲染测试（文案 → MP4）

#### 验证结果

- 端到端测试通过：6 句文案 → 2 分镜 → TTS 总时长 19.7s → 591 帧 → 输出 MP4 (19.71s, 1920x1080@30fps)
- API 测试通过：项目创建 / 配音生成 / 渲染 / 预览全链路可用
- 渲染画质验证：明亮简约、中文清晰、布局正确
- 音画同步：动画总时长 = 音频时长，逐帧截图无跳帧

#### 修复的问题

- pip 安装卡网络 → 改用清华镜像源
- Playwright Chromium 下载卡住 → 改用 npmmirror CDN
- `shutil.rmtree(frames_dir)` 触发安全删除 guard → MVP 阶段保留帧图
- 渲染模式 `file://` 无法解析 `/static/gsap.min.js` → GSAP 源码内联
- Edge TTS 服务偶发连接重置 → 增加 3 次重试退避机制

---

## [v0.0.3] — 2026-08-09

### PRD 与评估完成，进入开发准备

#### 新增

- `PRD-视频自动化工具v3.0.md` — 完整产品需求文档（v3.0）
  - 产品定位、目标用户画像、使用场景
  - 核心功能规格（FEAT-1 ~ FEAT-5）
  - 技术指标（确定性、音画同步、零穿模等）
  - 四阶段开发计划（D1-D14）
  - Go/No-Go 决策标准
  - 风险与预案

- `开发评估报告.md` — 开发环境评估
  - Python 3.9.6 / Node.js 24.16.0 / HyperFrames 0.6.97 / GSAP 3 环境验证
  - FFmpeg 安装状态评估
  - Kokoro TTS 待验证
  - 四阶段实施计划（Phase 0-4）

- `AI-PPT技能对比分析报告.md` — 6 个开源 AI-PPT 技能调研
- `PPT-HTML综合技能设计方案.md` — DeckForge（幻灯锻造）设计方案

#### 变更

- 项目方向确认：专注视频自动化工具
- PPT 相关文件保留但不开发（未来融合考虑）

---

## [v0.0.2] — 2026-08-09

### 初版 MVP 原型（`自动化视频工具/` 目录）

#### 新增

- `自动化视频工具/video_automation.py` — 主入口
- `自动化视频工具/scripts/`
  - `data_structures.py` — 数据模型（Scene/Script/Project）
  - `multi_scene_editor.py` — 多场景编辑器（规则分镜）
  - `render_pipeline.py` — 渲染管线（FFmpeg 黑屏+文字+音频）
  - `preview_server.py` — HTTP 预览服务器
  - `simple_tts.py` — Edge TTS 简单封装
- `自动化视频工具/mvp/index.html` — HyperFrames 演示
- `自动化视频工具/视频自动化生成工具（精简MVP）PRD.md` — 精简版 PRD
- `自动化视频工具/PROJECT_STATUS.md` — 项目状态
- `自动化视频工具/QUICKSTART.md` — 快速开始

#### 局限

- 渲染管线只有 FFmpeg 黑屏+文字+音频，未实现逐帧渲染
- 无音画同步（TTS 时长未注入动画）
- 无 Playwright 集成
- 视觉为暗色科技风（用户后续要求改为明亮简约风）

---

## [v0.0.1] — 2026-08-09

### 项目初始化

#### 新增

- 项目目录创建
- `README.md` — 项目说明（初版）
- `smart-deck/` — PPT 技能骨架（LICENSE + VERSION，无实际代码）

---

## 版本号说明

- **v0.x.x** — 开发阶段，API 和功能可能随时变化
- **v1.0.0** — 首个正式发布版本（计划：桌面应用打包 + Kokoro 集成 + LLM 分镜默认启用）

## 后续规划

| 版本 | 目标 | 状态 |
|------|------|------|
| v0.2 | Kokoro 本地 TTS 集成 | 待开始 |
| v0.3 | LLM 智能分镜默认启用 | 待开始 |
| v0.4 | 更多动画模板（5+ 布局）| 待开始 |
| v0.5 | 桌面应用打包（Tauri/pywebview）| 待开始 |
| v0.6 | Windows 平台支持 | 待开始 |
| v1.0 | 正式发布 | 待开始 |
