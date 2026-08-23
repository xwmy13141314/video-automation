#!/usr/bin/env python3
"""
视频自动化工具 - 完整CLI入口
文本输入 → 多分镜剧本 → TTS配音 → 预览 → MP4输出

支持功能：
- 多分镜剧本生成（1-50分镜）
- TTS音频生成
- 实时预览服务器
- 完整渲染管线
"""

import os
import sys
import argparse
import json
from pathlib import Path

# 添加scripts目录到路径
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'scripts'))

from scripts.data_structures import Script
from scripts.multi_scene_editor import MultiSceneEditor
from scripts.simple_tts import SimpleTTS
from scripts.render_pipeline import RenderPipeline
from scripts.preview_server import start_preview_server


class VideoAutomationCLI:
    """视频自动化命令行工具"""

    def __init__(self, output_dir: str = "outputs"):
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(exist_ok=True)
        self.editor = MultiSceneEditor(default_scene_count=3)

    def create_script(self, text: str, scene_count: int = 3,
                    output_file: str = None) -> Script:
        """从文本创建剧本"""
        print(f"🎬 创建 {scene_count} 分镜剧本...")
        print(f"📝 文本: '{text[:50]}...'")

        script = self.editor.create_script_from_text(text, scene_count)

        # 保存剧本
        if not output_file:
            output_file = self.output_dir / "script.json"

        script.save(str(output_file))
        print(f"💾 剧本已保存: {output_file}")

        return script

    def display_script(self, script: Script):
        """显示剧本内容"""
        print("\n" + "=" * 60)
        print("📋 剧本预览")
        print("=" * 60)

        for i, scene in enumerate(script.scenes, 1):
            print(f"\n分镜 {i}: {scene.id}")
            print(f"  角色:     {scene.role}")
            print(f"  配音:     {scene.voiceover}")
            print(f"  字幕:     {scene.subtitle}")
            print(f"  模板:     {scene.template}")
            if scene.duration:
                print(f"  时长:     {scene.duration}ms")

        total_duration = script.get_total_duration()
        print(f"\n总时长: {total_duration/1000:.1f}秒 ({len(script.scenes)}个分镜)")
        print("=" * 60)

    def generate_audio(self, script: Script, skip_errors: bool = False) -> Script:
        """为剧本生成TTS音频"""
        print("🎙️  生成TTS音频...")

        try:
            tts = SimpleTTS()
            if not tts.available:
                print("❌ TTS不可用，请安装: pip install edge-tts")
                return script

            success_count = 0
            for scene in script.scenes:
                print(f"   处理分镜 {scene.id}: '{scene.voiceover[:20]}...'")

                # 生成音频文件
                audio_file = self.output_dir / f"{scene.id}.mp3"
                result = tts.generate_audio(scene.voiceover, str(audio_file))

                if result.get('success'):
                    scene.audio_path = str(audio_file)
                    scene.duration = result['duration']
                    success_count += 1
                    print(f"   ✅ {scene.id}: {result['duration']}ms")
                else:
                    print(f"   ❌ {scene.id}: {result.get('error', '未知错误')}")
                    if not skip_errors:
                        print(f"💡 使用 --skip-audio-errors 跳过音频错误继续处理")
                        if not success_count:  # 如果全部失败
                            print("❌ 所有音频生成失败，无法继续")
                            return script

            print(f"✅ TTS音频生成完成: {success_count}/{len(script.scenes)} 成功")
            return script

        except Exception as e:
            print(f"❌ TTS生成失败: {e}")
            return script

    def preview(self, script: Script = None, port: int = 3000, auto_open: bool = True):
        """启动预览服务器"""
        script_path = None
        if script:
            script_path = self.output_dir / "preview_script.json"
            script.save(str(script_path))

        print(f"🌐 启动预览服务器 http://localhost:{port}")
        if script_path:
            print(f"📂 剧本文件: {script_path}")
        print("💡 按 Ctrl+C 停止服务器")

        start_preview_server(
            script_path=str(script_path) if script_path else None,
            port=port,
            auto_open=auto_open
        )

    def render(self, script: Script, output_filename: str = "final_video.mp4",
              skip_audio_errors: bool = False) -> dict:
        """渲染视频"""
        print("🎨 开始渲染流程...")

        pipeline = RenderPipeline(output_dir=str(self.output_dir))

        # 如果剧本没有音频，先生成音频
        if not any(scene.audio_path for scene in script.scenes):
            print("🎙️  生成TTS音频...")
            script = self.generate_audio(script, skip_errors=skip_audio_errors)

        # 从剧本渲染
        script_path = self.output_dir / "render_script.json"
        script.save(str(script_path))

        result = pipeline.render_from_script(str(script_path), output_filename)

        return result


def main():
    """主函数"""
    parser = argparse.ArgumentParser(
        description='视频自动化工具 - 文本转视频',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog='''
使用示例:
  # 基本用法 - 3分镜MVP
  python video_automation.py "你的文案内容"

  # 多分镜版本
  python video_automation.py "长文本内容" --scenes 10

  # 从剧本文件加载
  python video_automation.py --script script.json

  # 只生成剧本
  python video_automation.py "文案" --script-only

  # 生成剧本并预览
  python video_automation.py "文案" --preview

  # 完整渲染流程
  python video_automation.py "文案" --render --output my_video.mp4

  # 启动独立预览服务器
  python video_automation.py --preview-only
        '''
    )

    # 主要参数
    parser.add_argument('text', nargs='?', help='要转换为视频的文本')
    parser.add_argument('--script', '-s', help='从剧本文件加载')
    parser.add_argument('--scenes', '-n', type=int, default=3,
                       help='分镜数量 (1-50, 默认3)')
    parser.add_argument('--output', '-o', help='输出文件路径')

    # 功能选项
    parser.add_argument('--script-only', action='store_true',
                       help='只生成剧本，不生成音频')
    parser.add_argument('--preview', '-p', action='store_true',
                       help='生成剧本后启动预览服务器')
    parser.add_argument('--preview-only', action='store_true',
                       help='只启动预览服务器（不生成剧本）')
    parser.add_argument('--render', '-r', action='store_true',
                       help='完整渲染视频')
    parser.add_argument('--no-browser', action='store_true',
                       help='预览时不自动打开浏览器')
    parser.add_argument('--skip-audio-errors', action='store_true',
                       help='跳过TTS音频生成错误继续处理')

    # 预览服务器选项
    parser.add_argument('--port', type=int, default=3000,
                       help='预览服务器端口 (默认3000)')

    args = parser.parse_args()

    cli = VideoAutomationCLI()

    try:
        # 只启动预览服务器
        if args.preview_only:
            cli.preview(port=args.port, auto_open=not args.no_browser)
            return

        # 加载或创建剧本
        if args.script:
            print(f"📂 加载剧本文件: {args.script}")
            script = Script.load(args.script)
        elif args.text:
            script = cli.create_script(args.text, args.scenes, args.output)
        else:
            # 默认示例文本
            sample_text = "欢迎来到我的AI工具频道，今天分享三个超级实用的AI工具，关注我获取更多技巧"
            print("📝 使用示例文本（可提供自定义文本）")
            script = cli.create_script(sample_text, args.scenes, args.output)

        # 显示剧本
        cli.display_script(script)

        # 只生成剧本
        if args.script_only:
            print("✅ 剧本生成完成！")
            return

        # 生成TTS音频
        if not any(scene.audio_path for scene in script.scenes):
            script = cli.generate_audio(script, args.skip_audio_errors)

        # 启动预览
        if args.preview:
            cli.preview(script, port=args.port, auto_open=not args.no_browser)

        # 渲染视频
        if args.render:
            result = cli.render(script, args.output or "final_video.mp4",
                              args.skip_audio_errors)

            if result['success']:
                print("\n🎉 渲染成功!")
                print(f"   预览文件: {result.get('preview_path')}")
                if result.get('video_path'):
                    print(f"   视频文件: {result['video_path']}")
                print(f"   分镜数量: {result.get('scene_count')}")
                print(f"   总时长: {result.get('total_duration')}ms")
            else:
                print(f"\n❌ 渲染失败: {result.get('error')}")

        print("\n🎉 处理完成！")
        print(f"💡 查看输出目录: {cli.output_dir}")

    except Exception as e:
        print(f"❌ 错误: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
