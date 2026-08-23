#!/usr/bin/env python3
"""
简化的TTS模块 - 使用Edge TTS生成音频
专注于稳定性，避免复杂的async处理
"""

import os
import asyncio
import tempfile
import subprocess
from pathlib import Path
from typing import Dict, Optional
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class SimpleTTS:
    """简化的TTS类，专注于稳定性"""

    def __init__(self, voice: str = 'zh-CN-XiaoxiaoNeural'):
        """
        初始化TTS

        Args:
            voice: 语音类型，默认为中文女声
        """
        self.voice = voice
        try:
            import edge_tts
            self.edge_tts = edge_tts
            self.available = True
            logger.info("✅ Edge TTS初始化成功")
        except ImportError:
            logger.warning("⚠️  Edge TTS未安装")
            self.available = False

    def generate_audio(self, text: str, output_path: str) -> Dict[str, any]:
        """
        生成音频文件

        Args:
            text: 要转换的文本
            output_path: 输出音频文件路径

        Returns:
            dict: 包含音频信息的结果
        """
        if not self.available:
            raise RuntimeError("Edge TTS不可用")

        logger.info(f"🎙️  生成音频: '{text[:20]}...'")

        try:
            # 确保输出目录存在
            output_dir = os.path.dirname(output_path)
            if output_dir:
                Path(output_dir).mkdir(parents=True, exist_ok=True)

            # 生成音频
            self._generate_audio_sync(text, output_path)

            # 获取音频时长
            duration_ms = self._get_duration(output_path)

            # 获取文件大小
            file_size = os.path.getsize(output_path)

            logger.info(f"✅ 音频生成完成: {os.path.basename(output_path)} ({duration_ms}ms)")

            return {
                'audio_path': output_path,
                'duration': duration_ms,
                'text': text,
                'size': file_size,
                'success': True
            }

        except Exception as e:
            logger.error(f"❌ 音频生成失败: {e}")
            return {
                'success': False,
                'error': str(e)
            }

    def _generate_audio_sync(self, text: str, output_path: str):
        """同步方式生成音频"""
        communicate = self.edge_tts.Communicate(text, self.voice)

        # 创建新的事件循环来运行协程
        try:
            asyncio.run(communicate.save(output_path))
        except RuntimeError as e:
            # 如果已有运行中的事件循环，尝试在当前循环中运行
            if "asyncio.run()" in str(e) or "nested" in str(e).lower():
                logger.info("🔄 检测到嵌套事件循环，使用线程池")
                import concurrent.futures
                import threading

                # 在新线程中运行，避免事件循环冲突
                result = []

                def run_in_thread():
                    try:
                        loop = asyncio.new_event_loop()
                        asyncio.set_event_loop(loop)
                        loop.run_until_complete(communicate.save(output_path))
                        result.append(True)
                    except Exception as e:
                        result.append(e)
                    finally:
                        loop.close()

                thread = threading.Thread(target=run_in_thread)
                thread.start()
                thread.join(timeout=30)  # 30秒超时

                if thread.is_alive():
                    raise TimeoutError("TTS生成超时")

                if len(result) == 0 or not result[0]:
                    raise result[0] if isinstance(result[0], Exception) else RuntimeError("未知错误")
            else:
                raise

    def _get_duration(self, audio_path: str) -> int:
        """获取音频时长（毫秒）"""
        try:
            result = subprocess.run([
                'ffprobe', '-v', 'error', '-show_entries', 'format=duration',
                '-of', 'default=noprint_wrappers=1:nokey=1', str(audio_path)
            ], capture_output=True, text=True, timeout=10)

            duration_sec = float(result.stdout.strip())
            return int(duration_sec * 1000)

        except Exception as e:
            logger.warning(f"⚠️  无法获取音频时长: {e}")
            # 估算：中文约200字/分钟，即3ms/字
            return len(self._get_estimated_text(audio_path)) * 3

    def _get_estimated_text(self, audio_path: str) -> str:
        """估算音频对应的文本（这里返回默认值）"""
        return "audio"

    def batch_generate(self, texts: list, output_dir: str = "outputs") -> list:
        """
        批量生成音频

        Args:
            texts: 文本列表
            output_dir: 输出目录

        Returns:
            list: 生成结果列表
        """
        results = []
        Path(output_dir).mkdir(parents=True, exist_ok=True)

        for i, text in enumerate(texts):
            output_path = os.path.join(output_dir, f"audio_{i+1}.mp3")
            result = self.generate_audio(text, output_path)
            results.append(result)

        return results


def main():
    """测试函数"""
    print("🚀 简化TTS测试")

    tts = SimpleTTS()

    if not tts.available:
        print("❌ Edge TTS不可用，请安装: pip install edge-tts")
        return

    # 测试单个音频生成
    test_text = "欢迎来到我的AI工具频道，今天分享三个超级实用的AI工具"
    result = tts.generate_audio(test_text, "outputs/simple_test.mp3")

    if result.get('success'):
        print(f"✅ 测试成功！")
        print(f"   时长: {result['duration']}ms")
        print(f"   大小: {result['size']} bytes")
        print(f"   路径: {result['audio_path']}")
    else:
        print(f"❌ 测试失败: {result.get('error')}")


if __name__ == "__main__":
    main()
