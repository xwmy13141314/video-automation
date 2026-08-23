#!/usr/bin/env python3
"""
预览服务器 - 为剧本提供实时预览功能
基于HyperFrames框架，支持多分镜预览和音频播放
"""

import json
import os
import sys
from pathlib import Path
from typing import Dict, List, Optional
from http.server import HTTPServer, SimpleHTTPRequestHandler
import urllib.parse
import webbrowser
import threading
import time

# 添加scripts目录到路径
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
from scripts.data_structures import Script, Scene
from scripts.multi_scene_editor import MultiSceneEditor


class PreviewGenerator:
    """预览HTML生成器"""

    def __init__(self):
        self.template_base = self._load_base_template()

    def _escape_text(self, text: str) -> str:
        """转义文本中的特殊字符"""
        if not text:
            return ""
        # 替换可能破坏HTML/JS的特殊字符
        replacements = [
            ('\\', '\\\\'),  # 反斜杠
            ('"', '\\"'),     # 双引号
            ("'", "\\'"),     # 单引号
            ('\n', '\\n'),    # 换行
            ('\r', '\\r'),    # 回车
            ('\t', '\\t'),    # 制表符
        ]
        for old, new in replacements:
            text = text.replace(old, new)
        return text

    def _load_base_template(self) -> str:
        """加载基础HTML模板"""
        return '''<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8" />
<title>视频预览 - {scene_count}分镜剧本</title>
<script src="https://cdn.jsdelivr.net/npm/gsap@3/dist/gsap.min.js"></script>
<style>
  * {{ margin: 0; padding: 0; box-sizing: border-box; }}
  body {{
    background: #0d0e10; color: #f5f5f7;
    font-family: "PingFang SC", "Microsoft YaHei", "Segoe UI", -apple-system, sans-serif;
    overflow: hidden;
  }}

  #stage {{
    position: relative;
    width: 1920px;
    height: 1080px;
    overflow: hidden;
    background: #0d0e10;
    transform-origin: top left;
  }}

  /* 响应式缩放容器 */
  #preview-container {{
    position: fixed;
    inset: 0;
    display: flex;
    align-items: center;
    justify-content: center;
    background: #1a1a1a;
  }}

  #scale-wrapper {{
    position: relative;
    transform-origin: top left;
  }}

  /* 控制面板 */
  #controls {{
    position: fixed;
    bottom: 20px;
    left: 50%;
    transform: translateX(-50%);
    background: rgba(0,0,0,0.8);
    padding: 12px 24px;
    border-radius: 8px;
    display: flex;
    gap: 12px;
    z-index: 1000;
  }}

  #controls button {{
    background: #00E5A0;
    color: #000;
    border: none;
    padding: 8px 16px;
    border-radius: 4px;
    cursor: pointer;
    font-weight: 600;
  }}

  #controls button:hover {{
    background: #00c890;
  }}

  #controls span {{
    color: #fff;
    line-height: 36px;
  }}

  .scene {{
    position: absolute;
    inset: 0;
    opacity: 0;
  }}

  /* 背景层 */
  #bg-grad {{
    position: absolute;
    inset: 0;
    z-index: 0;
    background:
      radial-gradient(circle at 75% 30%, rgba(0,229,160,0.12), transparent 55%),
      radial-gradient(circle at 20% 80%, rgba(59,130,246,0.10), transparent 55%);
  }}

  #bg-grid {{
    position: absolute;
    inset: 0;
    z-index: 1;
    pointer-events: none;
    background-image:
      linear-gradient(rgba(255,255,255,0.025) 1px, transparent 1px),
      linear-gradient(90deg, rgba(255,255,255,0.025) 1px, transparent 1px);
    background-size: 64px 64px;
  }}

  /* 顶部状态条 */
  #status-bar {{
    position: absolute;
    top: 48px;
    left: 80px;
    right: 80px;
    z-index: 10;
    display: flex;
    justify-content: space-between;
    font-size: 16px;
    letter-spacing: 0.24em;
    color: rgba(245,245,247,0.45);
    font-family: "JetBrains Mono", "Consolas", monospace;
  }}

  #status-bar .live {{ color: #00E5A0; }}
  #status-bar .live::before {{ content: "● "; }}

  /* 主视觉区 */
  #hero {{
    position: absolute;
    left: 80px;
    right: 80px;
    top: 240px;
    z-index: 10;
  }}

  .eyebrow {{
    font-size: 24px;
    letter-spacing: 0.3em;
    color: #00E5A0;
    margin-bottom: 32px;
    text-transform: uppercase;
    font-family: "JetBrains Mono", "Consolas", monospace;
  }}

  h1 {{
    font-size: 120px;
    font-weight: 800;
    line-height: 0.95;
    letter-spacing: -4px;
    color: #f5f5f7;
  }}

  h1 .accent {{ color: #00E5A0; }}

  .sub {{
    margin-top: 40px;
    font-size: 36px;
    line-height: 1.5;
    color: rgba(245,245,247,0.7);
    max-width: 1200px;
  }}

  /* 内容分镜样式 */
  .content-split {{
    position: absolute;
    left: 80px;
    right: 80px;
    top: 200px;
    display: flex;
    gap: 64px;
    z-index: 10;
  }}

  .content-side {{
    flex: 1;
  }}

  .content-side h2 {{
    font-size: 48px;
    font-weight: 700;
    color: #00E5A0;
    margin-bottom: 24px;
  }}

  .content-side p {{
    font-size: 24px;
    line-height: 1.6;
    color: rgba(245,245,247,0.8);
  }}

  /* 底部品牌标 */
  #brand {{
    position: absolute;
    bottom: 48px;
    right: 80px;
    z-index: 10;
    font-size: 18px;
    letter-spacing: 0.3em;
    color: rgba(245,245,247,0.3);
    font-family: "JetBrains Mono", "Consolas", monospace;
  }}
</style>
</head>
<body>

<div id="preview-container">
  <div id="scale-wrapper">
    <div id="stage">
      <div id="bg-grad"></div>
      <div id="bg-grid"></div>

      {scenes_html}

    </div>
  </div>
</div>

<div id="controls">
  <button id="play-btn">▶ 播放</button>
  <button id="pause-btn">⏸ 暂停</button>
  <button id="restart-btn">↺ 重启</button>
  <span id="time-display">0.0s / {total_duration}s</span>
</div>

<script>
// === 预览数据和配置 ===
const scriptData = {script_data_json};
const TOTAL_DURATION = {total_duration};

// === 主时间轴 ===
const main = gsap.timeline({{
  paused: true,
  onUpdate: () => {{
    const currentTime = main.time();
    document.getElementById('time-display').textContent =
      currentTime.toFixed(1) + 's / ' + TOTAL_DURATION.toFixed(1) + 's';
  }}
}});

// === 动态生成动画时间轴 ===
{timeline_code}

// === 响应式缩放 ===
function fitToScreen() {{
  const container = document.getElementById('preview-container');
  const stage = document.getElementById('stage');
  const wrapper = document.getElementById('scale-wrapper');

  const containerWidth = container.clientWidth;
  const containerHeight = container.clientHeight;
  const stageWidth = 1920;
  const stageHeight = 1080;

  const scaleX = containerWidth / stageWidth;
  const scaleY = containerHeight / stageHeight;
  const scale = Math.min(scaleX, scaleY) * 0.95;

  wrapper.style.transform = `scale(${scale})`;
  wrapper.style.width = stageWidth + 'px';
  wrapper.style.height = stageHeight + 'px';
}}

window.addEventListener('resize', fitToScreen);
fitToScreen();

// === 控制按钮 ===
document.getElementById('play-btn').addEventListener('click', () => {{
  main.play();
}});

document.getElementById('pause-btn').addEventListener('click', () => {{
  main.pause();
}});

document.getElementById('restart-btn').addEventListener('click', () => {{
  main.restart();
}});

// 自动播放（可选）
// main.play();
</script>
</body>
</html>'''

    def generate_preview_html(self, script: Script) -> str:
        """生成预览HTML"""
        scenes_html = self._generate_scenes_html(script.scenes)
        timeline_code = self._generate_timeline_code(script.scenes)

        total_duration = sum(scene.duration or 5000 for scene in script.scenes) / 1000

        script_data = {
            'meta': script.meta,
            'scenes': [
                {
                    'id': scene.id,
                    'role': scene.role,
                    'voiceover': self._escape_text(scene.voiceover),
                    'subtitle': self._escape_text(scene.subtitle),
                    'duration': scene.duration
                }
                for scene in script.scenes
            ]
        }

        return self.template_base.format(
            scene_count=len(script.scenes),
            scenes_html=scenes_html,
            total_duration=total_duration,
            script_data_json=json.dumps(script_data, ensure_ascii=False),
            timeline_code=timeline_code
        )

    def _generate_scenes_html(self, scenes: List[Scene]) -> str:
        """生成分镜HTML"""
        scenes_html = []

        for i, scene in enumerate(scenes):
            if scene.role == 'opening':
                template = self._generate_opening_scene(scene)
            elif scene.role == 'ending':
                template = self._generate_ending_scene(scene)
            else:
                template = self._generate_content_scene(scene)

            # 计算分镜开始时间（秒）
            start_time = sum(s.duration or 5000 for s in scenes[:i]) / 1000
            duration = (scene.duration or 5000) / 1000

            scene_html = f'''
      <section id="{scene.id}" class="scene clip"
               data-start="{start_time}"
               data-duration="{duration}">
{template}
      </section>'''
            scenes_html.append(scene_html)

        return '\n'.join(scenes_html)

    def _generate_opening_scene(self, scene: Scene) -> str:
        """生成分镜开场模板"""
        return '''    <div id="status-bar">
      <span>PREVIEW · LIVE</span>
      <span>1080P · 30FPS</span>
      <span class="live">SCENE OPENING</span>
    </div>

    <div id="hero">
      <div class="eyebrow">视频预览</div>
      <h1>{title}<span class="accent">·</span></h1>
      <p class="sub">{subtitle}</p>
    </div>'''.format(
            title=self._format_title(scene.voiceover, max_words=3),
            subtitle=scene.subtitle or scene.voiceover
        )

    def _generate_ending_scene(self, scene: Scene) -> str:
        """生成分镜结尾模板"""
        return '''    <div id="hero" style="top: 300px;">
      <div class="eyebrow">感谢观看</div>
      <h1>{title}<span class="accent">·</span></h1>
      <p class="sub">{subtitle}</p>
    </div>

    <div id="brand">VIDEO-AUTOMATION · PREVIEW</div>'''.format(
            title=self._format_title(scene.voiceover, max_words=2),
            subtitle=scene.subtitle or scene.voiceover
        )

    def _generate_content_scene(self, scene: Scene) -> str:
        """生成分镜内容模板"""
        words = scene.voiceover.split()
        if len(words) > 2:
            first_half = ' '.join(words[:len(words)//2])
            second_half = ' '.join(words[len(words)//2:])
        else:
            first_half = scene.voiceover
            second_half = "内容详情"

        return '''    <div id="status-bar">
      <span>CONTENT</span>
      <span>{scene_id}</span>
      <span class="live">PLAYING</span>
    </div>

    <div class="content-split">
      <div class="content-side">
        <h2>要点 01</h2>
        <p>{first_half}</p>
      </div>
      <div class="content-side">
        <h2>要点 02</h2>
        <p>{second_half}</p>
      </div>
    </div>'''.format(
            scene_id=scene.id.upper(),
            first_half=first_half,
            second_half=second_half
        )

    def _format_title(self, text: str, max_words: int = 3) -> str:
        """格式化标题"""
        words = text.split()
        if len(words) <= max_words:
            return ' '.join(words)
        return ' '.join(words[:max_words]) + '...'

    def _generate_timeline_code(self, scenes: List[Scene]) -> str:
        """生成GSAP时间轴代码"""
        timeline_lines = []
        current_time = 0.0

        for i, scene in enumerate(scenes):
            duration = (scene.duration or 5000) / 1000
            scene_start = current_time

            timeline_lines.append(f'  // 分镜 {i+1}: {scene.role} ({scene_start.toFixed(1)}s - {current_time + duration:.1f}s)')

            # 场景淡入
            timeline_lines.append(f'  main.to("#{scene.id}", {{ opacity: 1, duration: 0.4 }}, {scene_start});')

            # 根据角色添加不同的动画
            if scene.role in ['opening', 'ending']:
                timeline_lines.append(f'  main.from("#{scene.id} .eyebrow", {{ opacity: 0, y: 20, duration: 0.5 }}, {scene_start + 0.3});')
                timeline_lines.append(f'  main.from("#{scene.id} h1", {{ opacity: 0, y: 50, scale: 0.96, duration: 0.9, ease: "power3.out" }}, {scene_start + 0.7});')
                timeline_lines.append(f'  main.from("#{scene.id} .sub", {{ opacity: 0, y: 24, duration: 0.5 }}, {scene_start + 1.4});')
            else:  # content
                timeline_lines.append(f'  main.from("#{scene.id} .content-side", {{ opacity: 0, y: 40, duration: 0.6, stagger: 0.2, ease: "power2.out" }}, {scene_start + 0.3});')

            # 场景淡出
            fade_out_start = current_time + duration - 0.5
            if fade_out_start > scene_start + 1:  # 确保有足够的显示时间
                timeline_lines.append(f'  main.to("#{scene.id}", {{ opacity: 0, duration: 0.5 }}, {fade_out_start});')

            current_time += duration

        return '\n'.join(timeline_lines)


class PreviewHTTPHandler(SimpleHTTPRequestHandler):
    """预览HTTP处理器"""

    def __init__(self, *args, script_path: str = None, **kwargs):
        self.script_path = script_path
        super().__init__(*args, **kwargs)

    def do_GET(self):
        """处理GET请求"""
        parsed_path = urllib.parse.urlparse(self.path)

        if parsed_path.path == '/preview':
            self.serve_preview()
        elif parsed_path.path == '/':
            self.serve_index()
        else:
            super().do_GET()

    def serve_preview(self):
        """提供预览页面"""
        try:
            if self.script_path and os.path.exists(self.script_path):
                script = Script.load(self.script_path)
            else:
                # 创建默认剧本
                editor = MultiSceneEditor()
                script = editor.create_script_from_text(
                    "欢迎来到视频自动化预览系统，这是一个实时的分镜预览演示",
                    3
                )

            generator = PreviewGenerator()
            html_content = generator.generate_preview_html(script)

            self.send_response(200)
            self.send_header('Content-type', 'text/html; charset=utf-8')
            self.end_headers()
            self.wfile.write(html_content.encode('utf-8'))

        except Exception as e:
            self.send_error(500, f"预览生成失败: {str(e)}")

    def serve_index(self):
        """提供首页"""
        html_content = """
<!DOCTYPE html>
<html>
<head>
    <title>视频预览服务器</title>
    <meta charset="UTF-8">
    <style>
        body {
            font-family: system-ui, sans-serif;
            background: #0d0e10;
            color: #f5f5f7;
            display: flex;
            align-items: center;
            justify-content: center;
            height: 100vh;
            margin: 0;
        }
        .container {
            text-align: center;
            max-width: 600px;
            padding: 40px;
        }
        h1 { font-size: 48px; margin-bottom: 24px; color: #00E5A0; }
        p { font-size: 18px; line-height: 1.6; margin-bottom: 32px; }
        a {
            display: inline-block;
            background: #00E5A0;
            color: #000;
            text-decoration: none;
            padding: 12px 32px;
            border-radius: 8px;
            font-weight: 600;
            font-size: 18px;
        }
        a:hover { background: #00c890; }
    </style>
</head>
<body>
    <div class="container">
        <h1>视频预览服务器</h1>
        <p>实时预览您的剧本效果，支持多分镜动画和音频播放</p>
        <a href="/preview">查看预览</a>
    </div>
</body>
</html>
"""
        self.send_response(200)
        self.send_header('Content-type', 'text/html; charset=utf-8')
        self.end_headers()
        self.wfile.write(html_content.encode('utf-8'))


def start_preview_server(script_path: str = None, port: int = 3000, auto_open: bool = True):
    """
    启动预览服务器

    Args:
        script_path: 剧本文件路径
        port: 服务器端口
        auto_open: 是否自动打开浏览器
    """
    # 创建自定义HTTP处理器
    def handler(*args):
        return PreviewHTTPHandler(*args, script_path=script_path, directory=os.getcwd())

    server = HTTPServer(('localhost', port), handler)
    server_url = f"http://localhost:{port}/preview"

    print(f"🌐 预览服务器启动: {server_url}")
    if script_path:
        print(f"📂 剧本文件: {script_path}")
    print("💡 按 Ctrl+C 停止服务器")

    # 自动打开浏览器
    if auto_open:
        def open_browser():
            time.sleep(1)  # 等待服务器启动
            webbrowser.open(server_url)
        threading.Thread(target=open_browser, daemon=True).start()

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n👋 预览服务器已停止")
        server.shutdown()


def main():
    """主函数"""
    import argparse

    parser = argparse.ArgumentParser(description='视频预览服务器')
    parser.add_argument('--script', '-s', help='剧本文件路径')
    parser.add_argument('--port', '-p', type=int, default=3000, help='服务器端口')
    parser.add_argument('--no-browser', action='store_true', help='不自动打开浏览器')

    args = parser.parse_args()

    # 切换到项目目录
    project_dir = Path(__file__).parent.parent
    os.chdir(project_dir)

    start_preview_server(
        script_path=args.script,
        port=args.port,
        auto_open=not args.no_browser
    )


if __name__ == "__main__":
    main()
