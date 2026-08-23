#!/usr/bin/env python3
"""
数据结构模块 - 定义视频自动化的核心数据结构
包括剧本、分镜、模板等数据模型
"""

from dataclasses import dataclass, field, asdict
from typing import List, Dict, Optional, Any
from datetime import datetime
import json


@dataclass
class Scene:
    """
    分镜数据结构
    表示视频中的单个分镜/场景
    """
    id: str                    # 分镜ID，如 'scene1', 'scene2'
    role: str                  # 分镜角色: 'opening', 'content', 'ending'
    voiceover: str             # 配音文本
    subtitle: str              # 画面字幕(精简版)
    template: str              # 模板名称: 'hero-center', 'split-content', etc.
    audio_path: Optional[str] = None    # TTS音频文件路径
    duration: Optional[int] = None      # 音频时长(毫秒)
    start_time: Optional[int] = None     # 在总视频中的开始时间(毫秒)
    metadata: Dict[str, Any] = field(default_factory=dict)  # 额外元数据

    def to_dict(self) -> Dict:
        """转换为字典"""
        return asdict(self)

    def to_json(self) -> str:
        """转换为JSON字符串"""
        return json.dumps(self.to_dict(), ensure_ascii=False, indent=2)

    @classmethod
    def from_dict(cls, data: Dict) -> 'Scene':
        """从字典创建实例"""
        return cls(**data)

    def validate(self) -> bool:
        """验证分镜数据有效性"""
        if not self.id:
            raise ValueError("分镜ID不能为空")
        if not self.role:
            raise ValueError("分镜角色不能为空")
        if self.role not in ['opening', 'content', 'ending']:
            raise ValueError(f"无效的分镜角色: {self.role}")
        if not self.voiceover:
            raise ValueError("配音文本不能为空")
        if not self.template:
            raise ValueError("模板名称不能为空")
        return True


@dataclass
class Script:
    """
    剧本数据结构
    表示完整的视频剧本，包含多个分镜
    """
    meta: Dict[str, Any] = field(default_factory=dict)  # 元数据
    scenes: List[Scene] = field(default_factory=list)    # 分镜列表
    created_at: str = field(default_factory=lambda: datetime.now().isoformat())
    updated_at: str = field(default_factory=lambda: datetime.now().isoformat())
    version: str = "1.0"

    def __post_init__(self):
        """初始化后处理"""
        if not self.meta:
            self.meta = {
                'total_duration': '15-30s',
                'scene_count': len(self.scenes),
                'target_resolution': '1080p',
                'fps': 30
            }

    def add_scene(self, scene: Scene) -> None:
        """添加分镜"""
        scene.validate()
        self.scenes.append(scene)
        self._update_meta()

    def _update_meta(self) -> None:
        """更新元数据"""
        self.meta['scene_count'] = len(self.scenes)
        self.updated_at = datetime.now().isoformat()

    def get_total_duration(self) -> int:
        """计算总时长(毫秒)"""
        total = 0
        for scene in self.scenes:
            if scene.duration:
                total += scene.duration
        return total

    def to_dict(self) -> Dict:
        """转换为字典"""
        return {
            'meta': self.meta,
            'scenes': [scene.to_dict() for scene in self.scenes],
            'created_at': self.created_at,
            'updated_at': self.updated_at,
            'version': self.version
        }

    def to_json(self) -> str:
        """转换为JSON字符串"""
        return json.dumps(self.to_dict(), ensure_ascii=False, indent=2)

    def save(self, filepath: str) -> None:
        """保存到文件"""
        with open(filepath, 'w', encoding='utf-8') as f:
            f.write(self.to_json())

    @classmethod
    def from_dict(cls, data: Dict) -> 'Script':
        """从字典创建实例"""
        scenes = [Scene.from_dict(scene_data) for scene_data in data.get('scenes', [])]
        return cls(
            meta=data.get('meta', {}),
            scenes=scenes,
            created_at=data.get('created_at'),
            updated_at=data.get('updated_at'),
            version=data.get('version', '1.0')
        )

    @classmethod
    def from_json(cls, json_str: str) -> 'Script':
        """从JSON字符串创建实例"""
        data = json.loads(json_str)
        return cls.from_dict(data)

    @classmethod
    def load(cls, filepath: str) -> 'Script':
        """从文件加载"""
        with open(filepath, 'r', encoding='utf-8') as f:
            return cls.from_json(f.read())

    def validate(self) -> bool:
        """验证剧本有效性"""
        if len(self.scenes) == 0:
            raise ValueError("剧本至少需要一个分镜")

        roles = [scene.role for scene in self.scenes]
        if 'opening' not in roles:
            raise ValueError("剧本缺少开场分镜")
        if 'ending' not in roles:
            raise ValueError("剧本缺少结尾分镜")

        for scene in self.scenes:
            scene.validate()

        return True

    def get_scene_by_id(self, scene_id: str) -> Optional[Scene]:
        """根据ID获取分镜"""
        for scene in self.scenes:
            if scene.id == scene_id:
                return scene
        return None

    def get_scenes_by_role(self, role: str) -> List[Scene]:
        """根据角色获取分镜列表"""
        return [scene for scene in self.scenes if scene.role == role]


# 预定义的模板配置
TEMPLATE_CONFIGS = {
    'hero-center': {
        'name': '中心大标题',
        'description': '适用于开场、结尾，大标题居中显示',
        'duration_range': (3000, 8000),  # 3-8秒
        'max_text_length': 20
    },
    'split-content': {
        'name': '左右分屏内容',
        'description': '适用于工具介绍、要点列举',
        'duration_range': (5000, 12000),  # 5-12秒
        'max_text_length': 50
    },
    'stat-highlight': {
        'name': '数据高亮',
        'description': '适用于数据展示、重点强调',
        'duration_range': (4000, 10000),  # 4-10秒
        'max_text_length': 30
    }
}


def get_template_info(template_name: str) -> Optional[Dict]:
    """获取模板信息"""
    return TEMPLATE_CONFIGS.get(template_name)


def validate_template_for_scene(scene: Scene) -> bool:
    """验证分镜与模板的兼容性"""
    template_info = get_template_info(scene.template)
    if not template_info:
        raise ValueError(f"未知模板: {scene.template}")

    # 检查文本长度
    if len(scene.voiceover) > template_info['max_text_length'] * 2:  # 粗略估计
        raise ValueError(f"文本过长，不适合模板 {scene.template}")

    return True


# 工厂函数：创建默认的三分镜剧本
def create_default_three_scene_script(opening_text: str,
                                     content_text: str,
                                     ending_text: str) -> Script:
    """
    创建默认的三分镜剧本

    Args:
        opening_text: 开场文本
        content_text: 内容文本
        ending_text: 结尾文本

    Returns:
        Script: 完整的剧本对象
    """
    script = Script()

    # 开场分镜
    script.add_scene(Scene(
        id='scene1',
        role='opening',
        voiceover=opening_text,
        subtitle=_extract_subtitle(opening_text),
        template='hero-center'
    ))

    # 内容分镜
    script.add_scene(Scene(
        id='scene2',
        role='content',
        voiceover=content_text,
        subtitle=_extract_subtitle(content_text),
        template='split-content'
    ))

    # 结尾分镜
    script.add_scene(Scene(
        id='scene3',
        role='ending',
        voiceover=ending_text,
        subtitle=_extract_subtitle(ending_text),
        template='hero-center'
    ))

    return script


def _extract_subtitle(text: str, max_length: int = 15) -> str:
    """从配音文本提取精简的字幕"""
    # 移除标点符号和空格，保留核心词汇
    import re
    cleaned = re.sub(r'[^\w\s]', '', text)
    words = cleaned.split()

    if len(words) <= max_length:
        return ' · '.join(words)

    # 取前max_length个词
    return ' · '.join(words[:max_length]) + '...'


def main():
    """测试数据结构"""
    print("🚀 测试数据结构...")

    # 创建测试剧本
    script = create_default_three_scene_script(
        "欢迎来到我的AI工具频道",
        "今天分享三个超级实用的AI工具",
        "关注我获取更多技巧"
    )

    print(f"✅ 创建剧本: {len(script.scenes)} 个分镜")
    print(f"总时长预计: {script.get_total_duration()/1000:.1f}秒")

    # 保存剧本
    script.save("outputs/test_script.json")
    print("✅ 剧本已保存到 outputs/test_script.json")

    # 加载剧本
    loaded_script = Script.load("outputs/test_script.json")
    print(f"✅ 加载剧本: {len(loaded_script.scenes)} 个分镜")

    # 验证剧本
    loaded_script.validate()
    print("✅ 剧本验证通过")


if __name__ == "__main__":
    main()