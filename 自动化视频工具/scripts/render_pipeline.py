#!/usr/bin/env python3
"""
渲染管线 - 完整的文本→MP4渲染流程
整合剧本编辑、TTS生成、预览和视频合成
"""

import os
import sys
import json
import subprocess
import tempfile
import shutil
from pathlib import Path
from typing import Dict, List, Optional
import logging

# 添加scripts目录到路径
sys.path.insert(0, os.path.dirname(__file__))
from data_structures import Script
from multi_scene_editor import MultiSceneEditor
from simple_tts import SimpleTTS

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class RenderPipeline:
    """
    完整的渲染管线
    文本 → 剧本 → TTS → 预览 → MP4
    """

    def __init__(self, output_dir: str = "outputs"):
        """
        初始化渲染管线

        Args:
            output_dir: 输出目录
        """
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)

        self.editor = MultiSceneEditor(default_scene_count=3)
        self.tts = SimpleTTS()

        # 创建临时工作目录
        self.temp_dir = self.output_dir / "temp"
        self.temp_dir.mkdir(exist_ok=True)

    def render_from_text(self,
                        text: str,
                        scene_count: int = 3,
                        output_filename: str = "final_video.mp4",
                        target_duration: int = 30000) -> Dict[str, any]:
        """
        从文本直接渲染视频

        Args:
            text: 输入文本
            scene_count: 分镜数量
            output_filename: 输出文件名
            target_duration: 目标总时长（毫秒）

        Returns:
            dict: 渲染结果
        """
        try:
            logger.info("🎬 开始完整渲染流程...")

            # 步骤1: 创建剧本
            logger.info("📝 步骤1/4: 创建剧本...")
            script = self.editor.create_script_from_text(text, scene_count)

            # 保存剧本
            script_path = self.output_dir / "render_script.json"
            script.save(str(script_path))
            logger.info(f"💾 剧本已保存: {script_path}")

            # 步骤2: 生成TTS音频
            logger.info("🎙️  步骤2/4: 生成TTS音频...")
            audio_results = self._generate_audio_for_script(script)

            if not all(r.get('success') for r in audio_results):
                failed_scenes = [r for r in audio_results if not r.get('success')]
                raise RuntimeError(f"TTS生成失败: {len(failed_scenes)} 个分镜")

            # 步骤3: 生成预览HTML
            logger.info("🌐 步骤3/4: 生成预览HTML...")
            preview_html = self._generate_preview_html(script)

            # 步骤4: 渲染视频
            logger.info("🎨 步骤4/4: 渲染最终视频...")
            result = self._render_video(script, audio_results, preview_html, output_filename)

            logger.info("✅ 渲染完成!")
            return result

        except Exception as e:
            logger.error(f"❌ 渲染失败: {e}")
            return {
                'success': False,
                'error': str(e)
            }

    def render_from_script(self,
                          script_path: str,
                          output_filename: str = "final_video.mp4") -> Dict[str, any]:
        """
        从现有剧本文件渲染视频

        Args:
            script_path: 剧本文件路径
            output_filename: 输出文件名

        Returns:
            dict: 渲染结果
        """
        try:
            logger.info("🎬 从剧本渲染...")

            # 加载剧本
            script = Script.load(script_path)
            logger.info(f"📂 加载剧本: {len(script.scenes)} 个分镜")

            # 生成TTS音频
            logger.info("🎙️  生成TTS音频...")
            audio_results = self._generate_audio_for_script(script)

            # 生成预览HTML
            logger.info("🌐 生成预览HTML...")
            preview_html = self._generate_preview_html(script)

            # 渲染视频
            logger.info("🎨 渲染最终视频...")
            result = self._render_video(script, audio_results, preview_html, output_filename)

            return result

        except Exception as e:
            logger.error(f"❌ 渲染失败: {e}")
            return {
                'success': False,
                'error': str(e)
            }

    def _generate_audio_for_script(self, script: Script) -> List[Dict]:
        """为剧本所有分镜生成音频"""
        audio_results = []

        for i, scene in enumerate(script.scenes, 1):
            audio_filename = f"{scene.id}.mp3"
            audio_path = self.output_dir / audio_filename

            logger.info(f"   处理分镜 {i}/{len(script.scenes)}: {scene.id}")

            result = self.tts.generate_audio(scene.voiceover, str(audio_path))

            if result.get('success'):
                # 更新分镜的音频信息
                scene.audio_path = str(audio_path)
                scene.duration = result['duration']

                result['scene_id'] = scene.id
                audio_results.append(result)
                logger.info(f"   ✅ {scene.id}: {result['duration']}ms")
            else:
                result['scene_id'] = scene.id
                audio_results.append(result)
                logger.warning(f"   ⚠️  {scene.id}: 生成失败")

        return audio_results

    def _generate_preview_html(self, script: Script) -> str:
        """生成预览HTML"""
        from preview_server import PreviewGenerator
        generator = PreviewGenerator()
        return generator.generate_preview_html(script)

    def _render_video(self,
                     script: Script,
                     audio_results: List[Dict],
                     preview_html: str,
                     output_filename: str) -> Dict[str, any]:
        """
        执行实际的视频渲染

        使用简化的方法：先创建预览页面，然后指导用户使用专业工具渲染
        """
        output_path = self.output_dir / output_filename

        try:
            # 方法1: 使用FFmpeg和预览HTML（简化版）
            # 由于完整的HTML渲染需要复杂的设置，这里提供指导性方案

            # 保存预览HTML
            preview_path = self.output_dir / "preview.html"
            with open(preview_path, 'w', encoding='utf-8') as f:
                f.write(preview_html)

            # 方法2: 使用现成的音频文件创建简单的视频
            # 合并所有音频文件
            combined_audio = self._combine_audio_files(script)

            if combined_audio:
                # 使用FFmpeg创建简单的音频可视化视频
                result = self._create_audio_video(combined_audio, output_path)

                if result['success']:
                    logger.info(f"✅ 视频已创建: {output_path}")
                    logger.info(f"💡 同时生成了预览文件: {preview_path}")
                    logger.info("💡 使用专业工具可获得更高质量的视频")

                    return {
                        'success': True,
                        'video_path': str(output_path),
                        'preview_path': str(preview_path),
                        'total_duration': script.get_total_duration(),
                        'scene_count': len(script.scenes)
                    }
                else:
                    return result
            else:
                # 只返回预览文件
                logger.info(f"✅ 预览文件已生成: {preview_path}")
                logger.info("💡 请使用浏览器打开预览文件查看效果")

                return {
                    'success': True,
                    'preview_path': str(preview_path),
                    'video_path': None,
                    'note': '音频生成失败，仅生成预览文件',
                    'total_duration': script.get_total_duration(),
                    'scene_count': len(script.scenes)
                }

        except Exception as e:
            logger.error(f"❌ 视频渲染失败: {e}")
            return {
                'success': False,
                'error': str(e)
            }

    def _combine_audio_files(self, script: Script) -> Optional[str]:
        """合并所有分镜的音频文件"""
        try:
            # 收集所有音频文件
            audio_files = []
            for scene in script.scenes:
                if scene.audio_path and os.path.exists(scene.audio_path):
                    audio_files.append(scene.audio_path)

            if not audio_files:
                logger.warning("⚠️  没有可用的音频文件")
                return None

            # 创建合并文件列表
            concat_file = self.temp_dir / "audio_concat.txt"
            with open(concat_file, 'w') as f:
                for audio_file in audio_files:
                    f.write(f"file '{os.path.abspath(audio_file)}'\n")

            # 合并音频
            output_audio = self.output_dir / "combined_audio.mp3"
            cmd = [
                'ffmpeg', '-y',
                '-f', 'concat',
                '-safe', '0',
                '-i', str(concat_file),
                '-c', 'copy',
                str(output_audio)
            ]

            result = subprocess.run(cmd, capture_output=True, text=True)

            if result.returncode == 0:
                logger.info(f"✅ 音频合并完成: {output_audio}")
                return str(output_audio)
            else:
                logger.warning(f"⚠️  音频合并失败: {result.stderr}")
                return None

        except Exception as e:
            logger.warning(f"⚠️  音频合并出错: {e}")
            return None

    def _create_audio_video(self, audio_path: str, output_path: str) -> Dict[str, any]:
        """使用音频创建简单的视频"""
        try:
            # 使用FFmpeg创建音频可视化视频
            cmd = [
                'ffmpeg', '-y',
                '-i', str(audio_path),
                '-f', 'lavfi',
                '-i', 'color=c=black:s=1920x1080:r=30',
                '-vf', 'drawtext=text=Video Automation:fontsize=120:fontcolor=white:x=(w-text_w)/2:y=(h-text_h)/2',
                '-c:v', 'libx264',
                '-c:a', 'aac',
                '-shortest',
                '-pix_fmt', 'yuv420p',
                str(output_path)
            ]

            result = subprocess.run(cmd, capture_output=True, text=True)

            if result.returncode == 0:
                logger.info(f"✅ 视频创建成功: {output_path}")
                return {
                    'success': True,
                    'video_path': str(output_path)
                }
            else:
                logger.warning(f"⚠️  视频创建失败: {result.stderr}")
                return {
                    'success': False,
                    'error': result.stderr
                }

        except Exception as e:
            logger.warning(f"⚠️  视频创建出错: {e}")
            return {
                'success': False,
                'error': str(e)
            }


def main():
    """主测试函数"""
    print("🚀 渲染管线测试")
    print("=" * 60)

    pipeline = RenderPipeline(output_dir="outputs")

    # 测试文本
    test_text = "欢迎来到我的AI工具频道，今天分享三个超级实用的AI工具，它们能帮你提高10倍工作效率，关注我获取更多技巧"

    print(f"\n📝 测试文本: '{test_text}'")
    print(f"🎬 目标: 3分镜，30秒视频\n")

    # 执行渲染
    result = pipeline.render_from_text(
        text=test_text,
        scene_count=3,
        output_filename="test_render.mp4",
        target_duration=30000
    )

    print("\n" + "=" * 60)
    if result['success']:
        print("🎉 渲染成功!")
        print(f"   预览文件: {result.get('preview_path')}")
        if result.get('video_path'):
            print(f"   视频文件: {result['video_path']}")
        print(f"   分镜数量: {result.get('scene_count')}")
        print(f"   总时长: {result.get('total_duration')}ms")
    else:
        print(f"❌ 渲染失败: {result.get('error')}")

    print("\n💡 使用指南:")
    print("   1. 在浏览器中打开预览文件查看动效")
    print("   2. 如需高质量视频，请使用专业渲染工具")
    print("   3. 可以调整剧本JSON文件后重新渲染")


if __name__ == "__main__":
    main()
