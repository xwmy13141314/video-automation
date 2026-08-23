#!/usr/bin/env python3
"""
多分镜剧本编辑器 - 支持可配置分镜数量的剧本生成
MVP版本支持3分镜，完整版支持N分镜（3-20+）
"""

import re
import json
import logging
from typing import List, Dict, Optional, Tuple
from datetime import datetime
from data_structures import Scene, Script

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class MultiSceneEditor:
    """
    多分镜剧本编辑器
    支持灵活的分镜数量和智能文本切分
    """

    def __init__(self, default_scene_count: int = 3):
        """
        初始化编辑器

        Args:
            default_scene_count: 默认分镜数量，默认为3（MVP）
        """
        self.default_scene_count = default_scene_count
        self.min_scene_count = 1
        self.max_scene_count = 50  # 实用上限

        # 模板配置
        self.template_sequence = [
            'hero-center',      # 开场：中心大标题
            'split-content',    # 内容1：左右分屏
            'stat-highlight',   # 内容2：数据高亮
            'split-content',    # 内容3：左右分屏
            'hero-center'       # 结尾：中心大标题
        ]

    def create_script_from_text(self, text: str,
                                scene_count: Optional[int] = None) -> Script:
        """
        从文本创建多分镜剧本

        Args:
            text: 用户输入的文本
            scene_count: 指定分镜数量，None则使用默认值

        Returns:
            Script: 完整的剧本对象
        """
        if scene_count is None:
            scene_count = self.default_scene_count

        # 验证分镜数量
        scene_count = self._validate_scene_count(scene_count)

        logger.info(f"🎬 创建 {scene_count} 分镜剧本...")

        # 清理和切分文本
        clean_text = self._clean_text(text)
        text_sections = self._split_text_to_sections(clean_text, scene_count)

        # 创建分镜对象
        scenes = self._create_scenes_from_sections(text_sections)

        # 创建剧本
        script = Script()
        for scene in scenes:
            script.add_scene(scene)

        logger.info(f"✅ 剧本创建完成: {len(scenes)} 个分镜")
        return script

    def _validate_scene_count(self, count: int) -> int:
        """验证并调整分镜数量"""
        if count < self.min_scene_count:
            logger.warning(f"⚠️  分镜数量过少，调整为 {self.min_scene_count}")
            return self.min_scene_count
        if count > self.max_scene_count:
            logger.warning(f"⚠️  分镜数量过多，调整为 {self.max_scene_count}")
            return self.max_scene_count
        return count

    def _clean_text(self, text: str) -> str:
        """清理文本"""
        # 移除多余空白
        text = re.sub(r'\s+', ' ', text)
        # 移除首尾空白
        text = text.strip()
        return text

    def _split_text_to_sections(self, text: str, section_count: int) -> List[str]:
        """
        智能切分文本到指定数量的部分

        策略：
        1. 优先在标点符号处切分
        2. 确保每部分都有合理的内容长度
        3. 开场和结尾部分相对较短，中间部分相对均衡
        """
        total_length = len(text)

        if total_length < 20:
            # 文本太短，重复填充
            return [text] * section_count

        # 计算每部分的大致长度
        section_lengths = self._calculate_section_lengths(total_length, section_count)

        sections = []
        current_pos = 0

        for i, target_length in enumerate(section_lengths):
            # 确定切分位置（在标点符号附近）
            end_pos = min(current_pos + target_length + 10, total_length)

            if i < section_count - 1:  # 不是最后一部分
                section_text = self._split_at_punctuation(
                    text[current_pos:end_pos],
                    prefer_end=True
                )
            else:  # 最后一部分，取所有剩余文本
                section_text = text[current_pos:]

            sections.append(section_text or f"分镜{i+1}内容")
            current_pos += len(section_text)

        return sections

    def _calculate_section_lengths(self, total_length: int, section_count: int) -> List[int]:
        """
        计算各部分的理想长度

        开场和结尾相对较短，中间部分均衡分配
        """
        if section_count <= 2:
            # 1-2个分镜，平均分配
            return [total_length // section_count] * section_count

        # 3+分镜的分配策略
        # 开场和结尾各占15%，中间均衡分配剩余70%
        intro_length = int(total_length * 0.15)
        ending_length = int(total_length * 0.15)
        middle_total = total_length - intro_length - ending_length
        middle_count = section_count - 2
        middle_length = middle_total // middle_count if middle_count > 0 else 0

        lengths = [intro_length] + [middle_length] * middle_count + [ending_length]

        # 确保总长度正确
        current_total = sum(lengths)
        if current_total != total_length:
            # 调整最后一个部分
            lengths[-1] += total_length - current_total

        return lengths

    def _split_at_punctuation(self, text: str, prefer_end: bool = False) -> str:
        """
        在合适的标点符号处切分文本
        """
        if not text:
            return text

        # 查找所有标点符号位置
        punctuation_positions = []
        for i, char in enumerate(text):
            if char in '。！!?？':
                punctuation_positions.append(i)

        if not punctuation_positions:
            # 没有句号等强标点，尝试逗号
            for i, char in enumerate(text):
                if char in '，,、；;':
                    punctuation_positions.append(i)

        if punctuation_positions:
            if prefer_end:
                # 优先在最后一个标点处切分
                split_pos = punctuation_positions[-1] + 1
            else:
                # 在中间位置的标点处切分
                mid_index = len(punctuation_positions) // 2
                split_pos = punctuation_positions[mid_index] + 1

            return text[:split_pos]

        return text

    def _create_scenes_from_sections(self, sections: List[str]) -> List[Scene]:
        """从文本部分创建分镜对象"""
        scenes = []
        total_scenes = len(sections)

        for i, section_text in enumerate(sections):
            # 确定分镜角色
            if i == 0:
                role = 'opening'
            elif i == total_scenes - 1:
                role = 'ending'
            else:
                role = 'content'

            # 选择模板
            template = self._select_template(role, i, total_scenes)

            # 创建分镜
            scene = Scene(
                id=f'scene{i+1}',
                role=role,
                voiceover=section_text,
                subtitle=self._extract_subtitle(section_text),
                template=template
            )
            scenes.append(scene)
            logger.info(f"✅ 分镜{i+1}: {role} - '{section_text[:20]}...'")

        return scenes

    def _select_template(self, role: str, index: int, total: int) -> str:
        """
        根据分镜角色和位置选择合适的模板

        模板轮换策略确保视觉多样性
        """
        if role in ['opening', 'ending']:
            return 'hero-center'

        # 中间内容分镜轮换使用不同模板
        content_templates = ['split-content', 'stat-highlight']
        template_index = (index - 1) % len(content_templates)  # -1跳过开场
        return content_templates[template_index]

    def _extract_subtitle(self, text: str, max_length: int = 15) -> str:
        """从配音文本提取精简的字幕"""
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

    def add_scene(self, script: Script, text: str, role: str = 'content') -> Script:
        """
        向现有剧本添加新分镜

        Args:
            script: 原始剧本
            text: 新分镜的文本
            role: 分镜角色

        Returns:
            Script: 更新后的剧本
        """
        new_scene_id = f'scene{len(script.scenes) + 1}'
        scene = Scene(
            id=new_scene_id,
            role=role,
            voiceover=text,
            subtitle=self._extract_subtitle(text),
            template=self._select_template(role, len(script.scenes), len(script.scenes) + 1)
        )

        script.add_scene(scene)
        logger.info(f"✅ 添加新分镜: {new_scene_id}")

        return script

    def remove_scene(self, script: Script, scene_id: str) -> Script:
        """
        从剧本中移除指定分镜

        Args:
            script: 原始剧本
            scene_id: 要移除的分镜ID

        Returns:
            Script: 更新后的剧本
        """
        original_count = len(script.scenes)
        script.scenes = [s for s in script.scenes if s.id != scene_id]

        if len(script.scenes) < original_count:
            logger.info(f"✅ 移除分镜: {scene_id}")
            # 重新编号分镜ID
            self._renumber_scenes(script)
        else:
            logger.warning(f"⚠️  未找到分镜: {scene_id}")

        return script

    def _renumber_scenes(self, script: Script):
        """重新编号剧本中的所有分镜"""
        for i, scene in enumerate(script.scenes, 1):
            scene.id = f'scene{i}'

    def optimize_scene_timing(self, script: Script,
                             target_duration: int = 30000) -> Script:
        """
        优化分镜时长分配

        Args:
            script: 原始剧本
            target_duration: 目标总时长（毫秒）

        Returns:
            Script: 优化后的剧本
        """
        logger.info(f"🔧 优化分镜时长分配，目标: {target_duration}ms")

        # 简单策略：根据文本长度分配时长
        total_text_length = sum(len(s.voiceover) for s in script.scenes)

        if total_text_length == 0:
            return script

        for scene in script.scenes:
            # 按文本长度比例分配时长
            text_ratio = len(scene.voiceover) / total_text_length
            scene.duration = int(target_duration * text_ratio)

            # 确保最小时长
            if scene.duration < 2000:  # 最少2秒
                scene.duration = 2000

        logger.info("✅ 时长优化完成")
        return script


def create_sample_scripts():
    """创建各种示例剧本"""
    editor = MultiSceneEditor()

    # 3分镜示例（MVP）
    sample_texts = {
        '3_scene_mvp': "欢迎来到我的AI工具频道，今天分享三个超级实用的AI工具，它们能帮你提高10倍工作效率，关注我获取更多技巧",

        '5_scene_extended': """欢迎来到我的AI工具频道！
        今天我要分享几个超级实用的AI工具。
        第一个工具能帮你快速生成文案，节省大量时间。
        第二个工具可以自动设计精美的图片。
        关注我获取更多AI技巧和干货！""",

        '10_scene_full': """欢迎来到我的频道！
        这里每天分享最新的AI工具和技巧。
        第一个工具是文本生成助手。
        第二个是智能图像编辑器。
        第三个是自动视频制作工具。
        第四个是智能数据分析平台。
        第五个是AI编程助手。
        这些工具都能大幅提升你的工作效率。
        重要的是要学会正确使用它们。
        关注我，每天学习新技能！
        下期见！"""
    }

    scripts = {}
    for name, text in sample_texts.items():
        scene_count = int(name.split('_')[0])
        script = editor.create_script_from_text(text, scene_count)
        scripts[name] = script
        print(f"✅ 创建 {name}: {len(script.scenes)} 个分镜")

    return scripts


def main():
    """测试多分镜编辑器"""
    print("🚀 多分镜剧本编辑器测试")
    print("=" * 60)

    editor = MultiSceneEditor(default_scene_count=3)

    # 测试不同分镜数量
    test_configs = [
        (1, "单分镜测试"),
        (3, "三分镜MVP测试"),
        (5, "五分镜扩展测试"),
        (10, "十分镜完整测试")
    ]

    for scene_count, description in test_configs:
        print(f"\n📝 {description} ({scene_count}分镜)")
        print("-" * 40)

        test_text = "这是一个测试文本，用于验证多分镜剧本编辑器的功能。我们会测试不同分镜数量的切分效果，确保每个分镜都有合理的内容分配。"

        script = editor.create_script_from_text(test_text, scene_count)

        print(f"✅ 创建成功: {len(script.scenes)} 个分镜")
        print(f"   总文本长度: {len(test_text)} 字符")

        for scene in script.scenes:
            print(f"   {scene.id}: {scene.role} - '{scene.voiceover[:30]}...' ({len(scene.voiceover)}字符)")

    # 测试剧本操作
    print(f"\n🔧 测试剧本操作")
    print("-" * 40)

    script = editor.create_script_from_text("测试文本", 3)
    print(f"原始剧本: {len(script.scenes)} 个分镜")

    # 添加分镜
    script = editor.add_scene(script, "新增的内容分镜", "content")
    print(f"添加后: {len(script.scenes)} 个分镜")

    # 移除分镜
    script = editor.remove_scene(script, "scene3")
    print(f"移除后: {len(script.scenes)} 个分镜")

    # 时长优化
    script = editor.optimize_scene_timing(script, 30000)
    print(f"优化后总时长: {script.get_total_duration()}ms")

    print("\n" + "=" * 60)
    print("🎉 测试完成！")


if __name__ == "__main__":
    main()
