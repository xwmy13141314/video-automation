# 视频自动化工具 - 快速开始指南

## 🎉 项目状态：核心功能已完成

### ✅ 已完成的功能

1. **多分镜剧本生成** - 支持1-50分镜的智能剧本切分
2. **TTS音频生成** - Edge TTS集成，支持中文语音合成
3. **实时预览系统** - HTTP预览服务器，支持动效预览
4. **完整渲染管线** - 端到端的文本→视频流程
5. **统一CLI入口** - `video_automation.py` 一站式工具

## 🚀 快速开始

### 1. 基本用法（MVP - 3分镜）

```bash
python video_automation.py "欢迎来到我的频道，今天分享三个实用的AI技巧"
```

### 2. 多分镜版本

```bash
# 生成10分镜剧本
python video_automation.py "你的长文案内容..." --scenes 10

# 只生成剧本（跳过音频和渲染）
python video_automation.py "文案内容" --scenes 5 --script-only
```

### 3. 预览功能

```bash
# 生成剧本后预览
python video_automation.py "文案内容" --preview

# 独立启动预览服务器
python video_automation.py --preview-only

# 指定端口
python video_automation.py --preview-only --port 8080
```

### 4. 完整渲染流程

```bash
# 文本→视频完整流程
python video_automation.py "文案内容" --render --output my_video.mp4

# 跳过音频错误继续处理
python video_automation.py "文案内容" --render --skip-audio-errors
```

## 📂 项目结构

```
自动化视频工具/
├── video_automation.py       # 主CLI入口
├── scripts/
│   ├── data_structures.py     # 核心数据结构
│   ├── multi_scene_editor.py  # 多分镜剧本编辑器
│   ├── simple_tts.py          # 简化TTS引擎
│   ├── preview_server.py      # 预览服务器
│   └── render_pipeline.py     # 完整渲染管线
├── outputs/                   # 输出目录
│   ├── script.json           # 生成的剧本
│   ├── *.mp3                 # TTS音频文件
│   └── preview.html          # 预览文件
└── mvp/                       # 原始demo参考
    └── index.html            # HyperFrames demo
```

## 🎯 核心特性

### 1. 多分镜支持
- **MVP版本**: 3分镜（开场+内容+结尾）
- **扩展版本**: 1-50分镜可配置
- **智能切分**: 自动在标点符号处合理切分文本
- **模板轮换**: 确保视觉多样性

### 2. 确定性渲染
- 基于GSAP 3的确定性动画
- 音频主导的时间轴同步
- 零随机性，可复现渲染

### 3. 实时预览
- HTTP预览服务器
- 响应式缩放适配
- 完整的播放控制

### 4. 灵活的CLI
- 一站式命令行工具
- 支持分步执行
- 丰富的参数选项

## 🔧 技术栈

- **后端**: Python 3.9+
- **动画**: GSAP 3
- **TTS**: Edge TTS (备选方案)
- **渲染**: FFmpeg
- **框架**: HyperFrames

## 💡 使用示例

### 示例1: 30秒短视频

```bash
python video_automation.py \
  "欢迎来到我的AI工具频道，今天分享三个超级实用的AI工具，它们能帮你提高10倍工作效率，关注我获取更多技巧" \
  --scenes 3 \
  --render \
  --output short_video.mp4
```

### 示例2: 长视频多分镜

```bash
python video_automation.py \
  "长文案内容，包含多个要点..." \
  --scenes 10 \
  --preview
```

### 示例3: 仅预览效果

```bash
# 快速预览剧本效果
python video_automation.py "测试文案" --preview --no-browser
```

## 📋 输出文件说明

1. **script.json** - 结构化剧本文件，可手动编辑
2. **scene{N}.mp3** - 各分镜的TTS音频
3. **preview.html** - 可在浏览器中直接打开的预览文件
4. **final_video.mp4** - 最终渲染的视频（如成功生成）

## ⚠️ 注意事项

1. **网络依赖**: Edge TTS需要网络连接到微软服务器
2. **音频质量**: 备选TTS方案质量可能有限
3. **渲染限制**: 当前版本渲染功能有限，建议使用专业工具
4. **中文支持**: 当前主要优化中文支持

## 🔄 下一步开发

### 近期优化
- [ ] 添加更多TTS选项（本地模型支持）
- [ ] 优化文本切分算法
- [ ] 增加更多模板样式
- [ ] 完善渲染管线

### 长期规划
- [ ] 支持更多语言
- [ ] 添加音乐背景功能
- [ ] 支持图片/视频素材
- [ ] 云端渲染选项

## 📞 支持

- 查看剧本文件: `outputs/script.json`
- 手动启动预览: `python video_automation.py --preview-only`
- 查看帮助: `python video_automation.py --help`

---

**享受视频自动化的便利！** 🎬✨
