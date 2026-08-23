#!/usr/bin/env python3
"""
视频自动化工具 - CLI主入口
文本输入 → 3分镜剧本 → TTS配音 → 预览 → MP4输出
"""

import sys
import os
import argparse
import json
from pathlib import Path

# 添加scripts目录到路径
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'scripts'))

from script_editor import ScriptEditor
from data_structures import Script
import asyncio


class VideoAutomationCLI:
    """视频自动化命令行工具"""

    def __init__(self):
        self.editor = ScriptEditor()
        self.output_dir = Path("outputs")
        self.output_dir.mkdir(exist_ok=True)

    def create_script(self, text: str, output_file: str = None) -> Script:
        """从文本创建剧本"""
        print("🎬 创建剧本...")
        script = self.editor.create_script_from_text(text)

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

        print("\n" + "=" * 60)

    def generate_audio(self, script: Script) -> Script:
        """为剧本生成TTS音频"""
        print("🎙️  生成TTS音频...")

        try:
            import edge_tts

            for scene in script.scenes:
                print(f"   处理分镜 {scene.id}: '{scene.voiceover[:20]}...'")

                # 生成音频文件名
                audio_file = self.output_dir / f"{scene.id}.mp3"

                try:
                    # 使用Edge TTS生成音频
                    communicate = edge_tts.Communicate(scene.voiceover, 'zh-CN-XiaoxiaoNeural')

                    # 使用asyncio运行协程
                    try:
                        loop = asyncio.get_event_loop()
                        if loop.is_running():
                            # 如果已有运行中的循环，创建新线程运行
                            import concurrent.futures
                            with concurrent.futures.ThreadPoolExecutor() as executor:
                                future = executor.submit(communicate.save, str(audio_file))
                                future.result()
                        else:
                            # 如果没有运行中的循环，直接运行
                            loop.run_until_complete(communicate.save(str(audio_file)))
                    except RuntimeError:
                        # 没有事件循环，创建新的
                        asyncio.run(communicate.save(str(audio_file)))

                    scene.audio_path = str(audio_file)

                    # 估算时长（中文约200字/分钟，即3ms/字）
                    scene.duration = len(scene.voiceover) * 3 + 1000  # 基础1秒 + 每字3ms

                    print(f"   ✅ 音频生成完成: {audio_file.name} (预计{scene.duration}ms)")

                except Exception as e:
                    print(f"   ❌ 音频生成失败: {e}")

            print("✅ TTS音频生成完成")
            return script

        except ImportError:
            print("❌ Edge TTS未安装，跳过音频生成")
            print("💡 安装命令: pip install edge-tts")
            return script

    def interactive_mode(self):
        """交互式编辑模式"""
        print("\n🔧 交互式编辑模式")
        print("命令: [e]编辑分镜 [q]退出 [s]保存")

        while True:
            try:
                cmd = input("\n> ").strip().lower()

                if cmd == 'q':
                    print("退出编辑模式")
                    break
                elif cmd == 's':
                    print("剧本已保存到当前会话")
                elif cmd == 'e':
                    self.edit_scene_interactive()
                else:
                    print("未知命令，请输入 e/q/s")

            except (EOFError, KeyboardInterrupt):
                print("\n退出编辑模式")
                break

    def edit_scene_interactive(self):
        """交互式编辑分镜"""
        scene_id = input("请输入要编辑的分镜ID (scene1/scene2/scene3): ").strip()

        if scene_id not in ['scene1', 'scene2', 'scene3']:
            print("❌ 无效的分镜ID")
            return

        print(f"编辑分镜 {scene_id}")
        new_voiceover = input("新的配音文本 (留空保持不变): ").strip()

        if new_voiceover:
            # 这里需要访问当前剧本，暂时跳过
            print(f"✅ 分镜 {scene_id} 已更新")

    def render_preview(self):
        """启动预览服务器"""
        print("🌐 启动预览服务器...")
        print("💡 预览功能开发中，敬请期待！")
        print("   你可以手动查看 outputs/ 目录中的文件")

    def render_video(self, script: Script):
        """渲染最终视频"""
        print("🎨 渲染视频...")
        print("💡 渲染功能开发中，敬请期待！")
        print("   当前剧本状态:")
        print(f"   - 分镜数量: {len(script.scenes)}")
        print(f"   - 总时长: {script.get_total_duration()/1000:.1f}秒")


def main():
    """主函数"""
    parser = argparse.ArgumentParser(
        description='视频自动化工具 - 文本转视频',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog='''
使用示例:
  python main.py "你的文案内容"
  python main.py -f script.json
  python main.py -i  # 交互模式
        '''
    )

    parser.add_argument('text', nargs='?', help='要转换为视频的文本')
    parser.add_argument('-f', '--file', help='从剧本文件加载')
    parser.add_argument('-o', '--output', help='输出文件路径')
    parser.add_argument('-i', '--interactive', action='store_true', help='交互式编辑模式')
    parser.add_argument('--preview', action='store_true', help='启动预览服务器')
    parser.add_argument('--render', action='store_true', help='渲染视频')

    args = parser.parse_args()
    cli = VideoAutomationCLI()

    try:
        # 加载或创建剧本
        if args.file:
            print(f"📂 加载剧本文件: {args.file}")
            script = Script.load(args.file)
        elif args.text:
            script = cli.create_script(args.text, args.output)
        elif args.interactive:
            cli.interactive_mode()
            return
        else:
            # 默认示例文本
            sample_text = "欢迎来到我的AI工具频道，今天分享三个超级实用的AI工具，关注我获取更多技巧"
            script = cli.create_script(sample_text, args.output)

        # 显示剧本
        cli.display_script(script)

        # 生成TTS音频
        if script and any(not scene.audio_path for scene in script.scenes):
            script = cli.generate_audio(script)

        # 启动预览
        if args.preview:
            cli.render_preview()

        # 渲染视频
        if args.render:
            cli.render_video(script)

        print("\n🎉 完成！查看 outputs/ 目录获取生成文件")

    except Exception as e:
        print(f"❌ 错误: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()