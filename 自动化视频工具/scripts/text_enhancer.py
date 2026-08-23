#!/usr/bin/env python3
"""
文本增强模块 - 使用LLM扩展用户的简短描述
基于bailian-cli集成，生成完整的视频文案
"""

import subprocess
import json
import logging
from typing import Dict, Optional

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class TextEnhancer:
    """文本增强器，使用LLM扩展用户输入"""

    def __init__(self):
        """初始化文本增强器"""
        self.available = self._check_bl_available()

    def _check_bl_available(self) -> bool:
        """检查bailian-cli是否可用"""
        try:
            result = subprocess.run(['bl', '--help'],
                                  capture_output=True,
                                  text=True,
                                  timeout=10)
            return result.returncode == 0
        except Exception as e:
            logger.warning(f"⚠️  bailian-cli不可用: {e}")
            return False

    def enhance_text(self, user_input: str,
                    target_duration: str = "30秒",
                    style: str = "轻松活泼",
                    platform: str = "抖音") -> Dict[str, any]:
        """
        增强用户输入文本

        Args:
            user_input: 用户的简短描述
            target_duration: 目标时长
            style: 文案风格
            platform: 目标平台

        Returns:
            dict: {
                'success': bool,
                'enhanced_text': str,
                'original_input': str,
                'word_count': int,
                'estimated_duration': str
            }
        """
        if not self.available:
            return self._fallback_enhance(user_input, target_duration)

        logger.info(f"🤖 使用LLM增强文本: '{user_input[:30]}...'")

        try:
            # 构建LLM提示词
            prompt = self._build_enhancement_prompt(
                user_input, target_duration, style, platform
            )

            # 调用bailian-cli
            result = subprocess.run([
                'bl', 'text', 'chat',
                '--model', 'qwen-max',
                '--system', '你是一个专业的短视频文案创作助手。',
                '--message', prompt,
                '--output', 'json'
            ], capture_output=True, text=True, timeout=60)

            if result.returncode == 0:
                # 解析LLM响应
                enhanced_text = self._parse_llm_response(result.stdout)

                if enhanced_text:
                    logger.info("✅ LLM文本增强成功")
                    return {
                        'success': True,
                        'enhanced_text': enhanced_text,
                        'original_input': user_input,
                        'word_count': len(enhanced_text),
                        'estimated_duration': self._estimate_duration(enhanced_text)
                    }
                else:
                    logger.warning("⚠️  LLM响应解析失败，使用备选方案")
                    return self._fallback_enhance(user_input, target_duration)
            else:
                logger.warning(f"⚠️  LLM调用失败: {result.stderr}")
                return self._fallback_enhance(user_input, target_duration)

        except subprocess.TimeoutExpired:
            logger.warning("⚠️  LLM调用超时，使用备选方案")
            return self._fallback_enhance(user_input, target_duration)
        except Exception as e:
            logger.warning(f"⚠️  LLM处理出错: {e}，使用备选方案")
            return self._fallback_enhance(user_input, target_duration)

    def _build_enhancement_prompt(self, user_input: str,
                                  target_duration: str,
                                  style: str,
                                  platform: str) -> str:
        """构建LLM增强提示词"""

        prompt = f"""你是一个专业的短视频文案创作助手。用户需要为{platform}平台创作一个约{target_duration}的视频文案。

用户的核心想法：{user_input}

请根据用户的想法，扩展成完整、吸引人的短视频文案。要求：
1. 保持原有的核心信息和意图
2. 语言{style}，适合短视频平台
3. 结构完整：包含开场吸引、内容展开、结尾引导
4. 语言简洁有力，适合口语表达
5. 总时长控制在{target_duration}左右
6. 直接输出文案内容，不要解释或说明

请输出完整的文案："""

        return prompt

    def _parse_llm_response(self, llm_output: str) -> Optional[str]:
        """解析LLM响应"""
        try:
            # 尝试解析JSON响应
            if llm_output.strip().startswith('{'):
                data = json.loads(llm_output)
                if 'choices' in data and len(data['choices']) > 0:
                    message = data['choices'][0].get('message', {})
                    content = message.get('content', '')
                    return content.strip()
            else:
                # 直接文本响应
                return llm_output.strip()
        except json.JSONDecodeError:
            # 不是JSON格式，直接返回文本
            return llm_output.strip()
        except Exception as e:
            logger.warning(f"⚠️  LLM响应解析出错: {e}")
            return None

    def _fallback_enhance(self, user_input: str,
                        target_duration: str) -> Dict[str, any]:
        """备选文本增强方案"""
        logger.info("🔄 使用备选文本增强方案")

        # 简单的文本扩展策略
        enhanced_parts = []

        # 开场
        openings = [
            "欢迎来到我的频道！",
            "大家好，今天分享一个实用技巧，",
            "这个内容太有价值了，一定要看到最后，"
        ]
        enhanced_parts.append(openings[len(user_input) % len(openings)])

        # 用户内容
        enhanced_parts.append(user_input)

        # 结尾
        endings = [
            "关注我获取更多干货！",
            "点赞收藏，下期见！",
            "记得分享给需要的朋友！"
        ]
        enhanced_parts.append(endings[len(user_input) % len(endings)])

        enhanced_text = " ".join(enhanced_parts)

        return {
            'success': True,
            'enhanced_text': enhanced_text,
            'original_input': user_input,
            'word_count': len(enhanced_text),
            'estimated_duration': target_duration,
            'method': 'fallback'
        }

    def _estimate_duration(self, text: str) -> str:
        """估算文本朗读时长"""
        # 中文朗读速度约200字/分钟
        word_count = len(text)
        minutes = word_count / 200
        seconds = int(minutes * 60)

        if seconds < 30:
            return f"{seconds}秒"
        elif seconds < 120:
            return f"{seconds // 60}分{seconds % 60}秒"
        else:
            return f"{seconds // 60}分钟"


def main():
    """测试文本增强功能"""
    print("🚀 测试文本增强功能")

    enhancer = TextEnhancer()

    # 测试输入
    test_inputs = [
        "分享三个AI工具",
        "如何快速学习编程",
        "制作美食教程"
    ]

    for user_input in test_inputs:
        print(f"\n📝 原始输入: '{user_input}'")

        result = enhancer.enhance_text(
            user_input,
            target_duration="30秒",
            style="轻松活泼",
            platform="抖音"
        )

        if result['success']:
            print(f"✅ 增强结果:")
            print(f"   文案: {result['enhanced_text']}")
            print(f"   字数: {result['word_count']}")
            print(f"   预计时长: {result['estimated_duration']}")
        else:
            print(f"❌ 增强失败")


if __name__ == "__main__":
    main()
