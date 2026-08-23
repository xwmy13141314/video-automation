#!/usr/bin/env python3
"""
剧本编辑器 - 文本到3分镜的智能转换
支持LLM分镜切分和手动编辑
"""

import re
import json
import logging
from typing import List, Dict, Optional, Tuple
from data_structures import Scene, Script, create_default_three_scene_script

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class ScriptEditor:
    """
    剧本编辑器类
    负责将用户文本转换为结构化的视频剧本
    """

    def __init__(self):
        self.llm_enabled = False  # 是否启用LLM分镜（需要API密钥）

    def parse_text_to_scenes(self, text: str) -> List[Scene]:
        """
        将用户文本解析为3个分镜

        Args:
            text: 用户输入的完整文本

        Returns:
            List[Scene]: 3个分镜的列表
        """
        logger.info(f"📝 解析文本: '{text[:30]}...'")

        # 清理文本
        clean_text = self._clean_text(text)

        # 智能切分为3个部分
        sections = self._split_into_three_sections(clean_text)

        # 创建分镜对象
        scenes = []
        roles = ['opening', 'content', 'ending']

        for i, (section_text, role) in enumerate(zip(sections, roles), 1):
            scene = Scene(
                id=f'scene{i}',
                role=role,
                voiceover=section_text,
                subtitle=self._extract_subtitle(section_text),
                template=self._select_template(role)
            )
            scenes.append(scene)
            logger.info(f"✅ 分镜{i}: {role} - '{section_text[:20]}...'")

        return scenes

    def _clean_text(self, text: str) -> str:
        """清理文本，移除多余空白和标点"""
        # 移除多余空白
        text = re.sub(r'\s+', ' ', text)
        # 移除首尾空白
        text = text.strip()
        return text

    def _split_into_three_sections(self, text: str) -> List[str]:
        """
        将文本智能切分为3个部分：开场、内容、结尾

        简化策略：将文本按大致比例分配
        """
        total_length = len(text)

        if total_length < 20:
            # 文本太短，分成3个部分
            return [text, "内容", "结尾"]

        # 简单的3段分配
        part1_end = total_length // 3
        part2_end = 2 * total_length // 3

        # 在标点符号附近切分，避免在字中间切断
        section1 = self._split_at_punctuation(text[:part1_end + 10])
        remaining1 = text[len(section1):]

        section2 = self._split_at_punctuation(remaining1[:len(remaining1)//2 + 10])
        section3 = remaining1[len(section2):] or "结尾内容"

        # 确保每段都有内容
        sections = [
            section1 or "开场内容",
            section2 or "中间内容",
            section3 or "结尾内容"
        ]

        return sections

    def _split_at_punctuation(self, text: str) -> str:
        """在最近的标点符号处切分文本"""
        if not text:
            return text

        # 查找最后一个标点符号
        punctuation_positions = []
        for i, char in enumerate(text):
            if char in '。！!?，,、':
                punctuation_positions.append(i)

        if punctuation_positions:
            # 在最后一个标点符号后切分
            split_pos = punctuation_positions[-1] + 1
            return text[:split_pos]

        return text

    def _distribute_sentences(self, sentences: List[str], target_count: int) -> List[str]:
        """将句子均匀分配到目标数量的部分"""
        if not sentences:
            return [""] * target_count

        result = []
        sentences_per_part = max(1, len(sentences) // target_count)

        for i in range(target_count):
            start_idx = i * sentences_per_part
            end_idx = start_idx + sentences_per_part if i < target_count - 1 else len(sentences)
            part_sentences = sentences[start_idx:end_idx]
            result.append(''.join(part_sentences) + '。' if part_sentences else '')

        return result

    def _intelligent_distribute(self, sentences: List[str], target_count: int) -> List[str]:
        """智能分配句子到3个部分"""
        total_count = len(sentences)

        if total_count <= 3:
            # 句子少，手动分配
            return self._distribute_sentences(sentences, target_count)

        # 更多句子时的智能分配
        opening_end = max(1, total_count // 3)
        content_end = total_count - max(1, total_count // 4)

        sections = [
            ''.join(sentences[:opening_end]) + (sentences[opening_end-1][-1] if sentences[opening_end-1] else '。'),
            ''.join(sentences[opening_end:content_end]) + (sentences[content_end-1][-1] if content_end > opening_end and sentences[content_end-1] else '。'),
            ''.join(sentences[content_end:]) + (sentences[-1][-1] if sentences else '。')
        ]

        # 确保每个部分都有内容
        for i in range(len(sections)):
            if not sections[i] or sections[i] == '。':
                sections[i] = "..." + sections[i] if sections[i] != '。' else "..."

        return sections

    def _extract_subtitle(self, text: str, max_length: int = 15) -> str:
        """
        从配音文本提取精简的字幕

        Args:
            text: 原始配音文本
            max_length: 字幕最大字符数

        Returns:
            str: 精简的字幕文本
        """
        if not text:
            return ""

        # 移除标点符号，保留核心词汇
        clean_text = re.sub(r'[^\w\s]', '', text)
        words = clean_text.split()

        if len(words) <= max_length:
            return ' · '.join(words)

        # 取前max_length个词
        selected_words = words[:max_length]
        return ' · '.join(selected_words) + '...'

    def _select_template(self, role: str) -> str:
        """根据分镜角色选择合适的模板"""
        template_map = {
            'opening': 'hero-center',
            'content': 'split-content',
            'ending': 'hero-center'
        }
        return template_map.get(role, 'hero-center')

    def create_script_from_text(self, text: str) -> Script:
        """
        从用户文本创建完整的剧本

        Args:
            text: 用户输入的完整文本

        Returns:
            Script: 完整的剧本对象
        """
        logger.info("🎬 创建剧本...")

        # 解析分镜
        scenes = self.parse_text_to_scenes(text)

        # 创建剧本对象
        script = Script()
        for scene in scenes:
            script.add_scene(scene)

        logger.info(f"✅ 剧本创建完成: {len(scenes)} 个分镜")
        return script

    def edit_scene(self, script: Script, scene_id: str,
                  voiceover: Optional[str] = None,
                  subtitle: Optional[str] = None,
                  template: Optional[str] = None) -> Script:
        """
        编辑指定分镜的内容

        Args:
            script: 原始剧本
            scene_id: 要编辑的分镜ID
            voiceover: 新的配音文本
            subtitle: 新的字幕文本
            template: 新的模板名称

        Returns:
            Script: 更新后的剧本
        """
        scene = script.get_scene_by_id(scene_id)
        if not scene:
            logger.error(f"❌ 找不到分镜: {scene_id}")
            return script

        if voiceover:
            scene.voiceover = voiceover
            logger.info(f"✅ 更新配音: '{voiceover[:20]}...'")

        if subtitle:
            scene.subtitle = subtitle
            logger.info(f"✅ 更新字幕: '{subtitle}'")

        if template:
            scene.template = template
            logger.info(f"✅ 更新模板: '{template}'")

        script.updated_at = datetime.now().isoformat()
        return script

    def validate_script(self, script: Script) -> Tuple[bool, List[str]]:
        """
        验证剧本的完整性和合理性

        Args:
            script: 要验证的剧本

        Returns:
            (is_valid, issues): 验证结果和问题列表
        """
        issues = []

        try:
            # 基本验证
            if len(script.scenes) == 0:
                issues.append("剧本至少需要一个分镜")

            # 角色验证
            roles = [scene.role for scene in script.scenes]
            if 'opening' not in roles:
                issues.append("剧本缺少开场分镜")
            if 'ending' not in roles:
                issues.append("剧本缺少结尾分镜")

            # 文本长度验证
            for scene in script.scenes:
                if len(scene.voiceover) > 200:
                    issues.append(f"分镜 {scene.id} 文本过长: {len(scene.voiceover)} 字")
                if len(scene.subtitle) > 30:
                    issues.append(f"分镜 {scene.id} 字幕过长: {len(scene.subtitle)} 字")

            # 模板验证
            from data_structures import TEMPLATE_CONFIGS
            for scene in script.scenes:
                if scene.template not in TEMPLATE_CONFIGS:
                    issues.append(f"分镜 {scene.id} 使用了未知模板: {scene.template}")

        except Exception as e:
            issues.append(f"验证过程出错: {str(e)}")

        is_valid = len(issues) == 0
        return is_valid, issues

    def optimize_script(self, script: Script) -> Script:
        """
        优化剧本，自动调整不合理的地方

        Args:
            script: 原始剧本

        Returns:
            Script: 优化后的剧本
        """
        logger.info("🔧 优化剧本...")

        # 优化字幕长度
        for scene in script.scenes:
            if len(scene.subtitle) > 15:
                scene.subtitle = self._extract_subtitle(scene.voiceover)
                logger.info(f"✅ 优化分镜 {scene.id} 的字幕长度")

        # 确保模板适用
        for scene in script.scenes:
            appropriate_template = self._select_template(scene.role)
            if scene.template != appropriate_template:
                logger.info(f"✅ 调整分镜 {scene.id} 模板: {scene.template} → {appropriate_template}")
                scene.template = appropriate_template

        script.updated_at = datetime.now().isoformat()
        logger.info("✅ 剧本优化完成")
        return script


def create_sample_script() -> Script:
    """创建示例剧本"""
    editor = ScriptEditor()

    sample_text = """
    欢迎来到我的AI工具频道，今天分享三个超级实用的AI工具，
    它们能帮你提高10倍工作效率，让你事半功倍完成各种任务，
    关注我获取更多AI技巧和干货。
    """

    return editor.create_script_from_text(sample_text)


def main():
    """主测试函数"""
    print("🚀 剧本编辑器测试")
    print("=" * 50)

    # 创建编辑器
    editor = ScriptEditor()

    # 测试文本解析
    test_text = "欢迎来到我的AI工具频道，今天分享三个超级实用的AI工具，关注我获取更多技巧"

    print(f"\n📝 测试文本: '{test_text}'")

    # 创建剧本
    script = editor.create_script_from_text(test_text)

    print(f"\n✅ 剧本创建成功!")
    print(f"   分镜数量: {len(script.scenes)}")
    print(f"   总时长: {script.get_total_duration()/1000:.1f}秒")

    # 显示分镜详情
    print(f"\n📋 分镜详情:")
    for scene in script.scenes:
        print(f"   {scene.id}: {scene.role} - '{scene.voiceover[:30]}...'")

    # 验证剧本
    is_valid, issues = editor.validate_script(script)
    if is_valid:
        print(f"\n✅ 剧本验证通过")
    else:
        print(f"\n⚠️  剧本存在问题:")
        for issue in issues:
            print(f"   - {issue}")

    # 优化剧本
    optimized_script = editor.optimize_script(script)

    # 保存剧本
    import os
    os.makedirs("outputs", exist_ok=True)
    optimized_script.save("outputs/generated_script.json")
    print(f"\n💾 剧本已保存: outputs/generated_script.json")

    print("\n" + "=" * 50)
    print("🎉 测试完成!")


if __name__ == "__main__":
    from datetime import datetime
    main()