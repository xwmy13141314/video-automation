#!/usr/bin/env python3
"""
TTS引擎模块 - 为视频自动化工具提供文本转语音功能
支持Kokoro TTS，提供确定性音频生成和精确时长获取
"""

import os
import hashlib
import json
import time
from pathlib import Path
from typing import Dict, List, Optional, Tuple
import logging

# 配置日志
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class TTSError(Exception):
    """TTS引擎异常"""
    pass


class TTSEngine:
    """
    TTS引擎类
    支持多种TTS后端，优先使用Kokoro本地部署
    """

    def __init__(self, backend: str = 'kokoro', fallback: bool = True):
        """
        初始化TTS引擎

        Args:
            backend: 首选TTS后端 ('kokoro', 'edge', etc.)
            fallback: 是否在主后端失败时启用备选方案
        """
        self.backend = backend
        self.fallback = fallback
        self.primary_engine = None
        self.fallback_engine = None

        self._initialize_engines()

    def _initialize_engines(self):
        """初始化TTS引擎"""
        try:
            if self.backend == 'edge':
                self.primary_engine = self._init_edge_tts()
                logger.info("✅ Edge TTS引擎初始化成功")
                self.engine_type = 'edge'
            elif self.backend == 'kokoro':
                try:
                    self.primary_engine = self._init_kokoro()
                    logger.info("✅ Kokoro TTS引擎初始化成功")
                    self.engine_type = 'kokoro'
                except Exception as kokoro_error:
                    logger.warning(f"⚠️  Kokoro初始化失败: {kokoro_error}")
                    if self.fallback:
                        logger.info("🔄 切换到Edge TTS备选方案")
                        self.primary_engine = self._init_edge_tts()
                        self.engine_type = 'edge'
                        logger.info("✅ Edge TTS备选引擎初始化成功")
                    else:
                        raise
            else:
                raise TTSError(f"未知后端: {self.backend}")

        except Exception as e:
            logger.error(f"❌ TTS引擎初始化失败: {e}")
            raise TTSError(f"TTS引擎初始化失败: {e}")

    def _init_kokoro(self):
        """初始化Kokoro TTS"""
        try:
            from kokoro import TTS
            return TTS()
        except ImportError:
            raise TTSError("Kokoro未安装，请运行: pip install kokoro-tts")

    def _init_edge_tts(self):
        """初始化Edge TTS作为备选"""
        try:
            import edge_tts
            return edge_tts
        except ImportError:
            logger.warning("Edge TTS未安装，备选方案不可用")
            return None

    def generate_scene_audio(self, scene_id: str, text: str,
                           output_dir: str = "outputs") -> Dict[str, any]:
        """
        为单个分镜生成音频

        Args:
            scene_id: 分镜ID (如 'scene1', 'scene2')
            text: 配音文本
            output_dir: 输出目录

        Returns:
            dict: {
                'audio_path': 音频文件路径,
                'duration': 音频时长(毫秒),
                'text': 原始文本,
                'scene_id': 分镜ID,
                'hash': 音频文件哈希(用于确定性验证)
            }
        """
        try:
            logger.info(f"🎙️  为分镜 {scene_id} 生成音频: '{text[:20]}...'")

            # 确保输出目录存在
            output_path = Path(output_dir)
            output_path.mkdir(parents=True, exist_ok=True)

            # 生成音频
            audio_data, duration_ms = self._generate_with_fallback(text)

            # 保存音频文件
            audio_filename = f"{scene_id}.mp3"
            audio_path = output_path / audio_filename

            with open(audio_path, 'wb') as f:
                f.write(audio_data)

            # 计算文件哈希用于确定性验证
            file_hash = hashlib.md5(audio_data).hexdigest()

            result = {
                'audio_path': str(audio_path),
                'duration': duration_ms,
                'text': text,
                'scene_id': scene_id,
                'hash': file_hash,
                'size': len(audio_data)
            }

            logger.info(f"✅ 音频生成完成: {audio_path} ({duration_ms}ms)")
            return result

        except Exception as e:
            logger.error(f"❌ 音频生成失败: {e}")
            raise TTSError(f"音频生成失败: {e}")

    def _generate_with_fallback(self, text: str) -> Tuple[bytes, int]:
        """
        带备选方案的音频生成

        Returns:
            (audio_data, duration_ms)
        """
        try:
            # 根据当前引擎类型选择生成方法
            if hasattr(self, 'engine_type') and self.engine_type == 'edge':
                return self._generate_edge(text)
            else:
                return self._generate_kokoro(text)
        except Exception as e:
            logger.warning(f"⚠️  主引擎生成失败: {e}")
            if self.fallback and self.fallback_engine:
                logger.info("🔄 切换到备选引擎")
                return self._generate_edge(text)
            raise

    def _generate_kokoro(self, text: str) -> Tuple[bytes, int]:
        """使用Kokoro生成音频"""
        if not self.primary_engine:
            raise TTSError("Kokoro引擎未初始化")

        audio, duration = self.primary_engine.generate(text, lang='zh')
        # 确保duration是毫秒
        duration_ms = int(duration) if duration > 100 else int(duration * 1000)

        return audio, duration_ms

    def _generate_edge(self, text: str) -> Tuple[bytes, int]:
        """使用Edge TTS生成音频"""
        import edge_tts
        import tempfile
        import subprocess
        import asyncio

        # Edge TTS需要临时文件
        with tempfile.NamedTemporaryFile(suffix='.mp3', delete=False) as tmp_file:
            tmp_path = tmp_file.name

        try:
            # 生成语音 - 使用asyncio运行协程
            communicate = edge_tts.Communicate(text, 'zh-CN-XiaoxiaoNeural')

            # 检查是否有运行的事件循环
            try:
                loop = asyncio.get_event_loop()
                if loop.is_running():
                    # 如果已有运行中的循环，创建新线程运行
                    import concurrent.futures
                    with concurrent.futures.ThreadPoolExecutor() as executor:
                        future = executor.submit(communicate.save, tmp_path)
                        future.result()
                else:
                    # 如果没有运行中的循环，直接运行
                    loop.run_until_complete(communicate.save(tmp_path))
            except RuntimeError:
                # 没有事件循环，创建新的
                asyncio.run(communicate.save(tmp_path))

            # 读取音频数据
            with open(tmp_path, 'rb') as f:
                audio_data = f.read()

            # 获取时长 (使用ffprobe)
            duration_ms = self._get_audio_duration(tmp_path)

            return audio_data, duration_ms

        finally:
            # 清理临时文件
            if os.path.exists(tmp_path):
                os.remove(tmp_path)

    def _get_audio_duration(self, audio_path: str) -> int:
        """获取音频时长(毫秒)"""
        try:
            import subprocess
            result = subprocess.run([
                'ffprobe', '-v', 'error', '-show_entries', 'format=duration',
                '-of', 'default=noprint_wrappers=1:nokey=1', str(audio_path)
            ], capture_output=True, text=True)

            duration_sec = float(result.stdout.strip())
            return int(duration_sec * 1000)

        except Exception as e:
            logger.warning(f"⚠️  无法获取音频时长: {e}")
            # 估算：中文约200字/分钟，即3ms/字
            return len(audio_path) * 3

    def validate_determinism(self, text: str, repeat: int = 3) -> Dict[str, any]:
        """
        验证TTS确定性 - 相同输入应该产生相同输出

        Args:
            text: 测试文本
            repeat: 重复次数

        Returns:
            dict: {
                'deterministic': bool,  # 是否确定性
                'hashes': List[str],    # 各次哈希值
                'durations': List[int],  # 各次时长
                'consistent': bool      # 哈希是否一致
            }
        """
        logger.info(f"🎯 验证确定性 (重复{repeat}次)...")

        hashes = []
        durations = []

        for i in range(repeat):
            audio, duration = self._generate_with_fallback(text)
            audio_hash = hashlib.md5(audio).hexdigest()
            hashes.append(audio_hash)
            durations.append(duration)
            logger.info(f"  第{i+1}次: hash={audio_hash[:8]}..., duration={duration}ms")

        consistent = len(set(hashes)) == 1
        result = {
            'deterministic': consistent,
            'hashes': hashes,
            'durations': durations,
            'consistent': consistent
        }

        if consistent:
            logger.info("✅ 确定性验证通过")
        else:
            logger.error("❌ 确定性验证失败")

        return result

    def batch_generate(self, scenes: List[Dict], output_dir: str = "outputs") -> List[Dict]:
        """
        批量生成多个分镜的音频

        Args:
            scenes: 分镜列表 [{'scene_id': str, 'voiceover': str}, ...]
            output_dir: 输出目录

        Returns:
            List[Dict]: 各分镜的音频生成结果
        """
        logger.info(f"🎙️  批量生成 {len(scenes)} 个分镜的音频...")

        results = []
        for i, scene in enumerate(scenes, 1):
            scene_id = scene.get('scene_id', f'scene{i}')
            voiceover = scene.get('voiceover', '')

            if not voiceover:
                logger.warning(f"⚠️  分镜 {scene_id} 没有配音文本，跳过")
                continue

            try:
                result = self.generate_scene_audio(scene_id, voiceover, output_dir)
                results.append(result)
                logger.info(f"进度: {i}/{len(scenes)}")

            except Exception as e:
                logger.error(f"❌ 分镜 {scene_id} 生成失败: {e}")

        logger.info(f"✅ 批量生成完成: {len(results)}/{len(scenes)} 成功")
        return results


def main():
    """测试函数"""
    print("🚀 TTS引擎测试")

    try:
        # 初始化引擎
        engine = TTSEngine(backend='kokoro', fallback=True)

        # 基本功能测试
        print("\n📝 基本功能测试...")
        result = engine.generate_scene_audio('test_scene', '欢迎来到我的AI工具频道')
        print(f"✅ 结果: {result}")

        # 确定性验证
        print("\n🎯 确定性验证...")
        validation = engine.validate_determinism('测试文本', repeat=3)
        print(f"✅ 确定性: {validation['deterministic']}")

        # 批量生成测试
        print("\n📦 批量生成测试...")
        scenes = [
            {'scene_id': 'scene1', 'voiceover': '欢迎来到我的频道'},
            {'scene_id': 'scene2', 'voiceover': '今天分享三个AI工具'},
            {'scene_id': 'scene3', 'voiceover': '关注我获取更多'}
        ]
        results = engine.batch_generate(scenes)
        print(f"✅ 批量生成: {len(results)} 个分镜")

        print("\n🎉 测试完成！")

    except Exception as e:
        print(f"❌ 测试失败: {e}")


if __name__ == "__main__":
    main()