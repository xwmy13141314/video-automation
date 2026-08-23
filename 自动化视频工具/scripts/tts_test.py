#!/usr/bin/env python3
"""
TTS引擎测试脚本
测试Kokoro TTS的基本功能、音频质量和确定性
"""

import sys
import os
import hashlib
import time
from pathlib import Path

def test_kokoro_basic():
    """测试Kokoro TTS基本功能"""
    print("🔧 测试Kokoro TTS基本功能...")

    try:
        from kokoro import TTS
        print("✅ Kokoro导入成功")

        # 初始化TTS
        tts = TTS()
        print("✅ TTS初始化成功")

        # 测试文本生成
        test_texts = [
            "欢迎来到我的频道",
            "今天分享三个AI工具",
            "关注我获取更多"
        ]

        results = []
        for i, text in enumerate(test_texts, 1):
            try:
                start_time = time.time()
                audio, duration = tts.generate(text, lang='zh')
                elapsed = time.time() - start_time

                # 计算音频哈希用于确定性验证
                audio_hash = hashlib.md5(audio).hexdigest()

                results.append({
                    'text': text,
                    'duration': duration,
                    'elapsed': elapsed,
                    'hash': audio_hash,
                    'audio_size': len(audio)
                })

                print(f"✅ 测试 {i}/{len(test_texts)}: '{text[:10]}...' → {duration}ms ({elapsed:.2f}s)")

            except Exception as e:
                print(f"❌ 测试 {i} 失败: {e}")
                return False

        return results

    except ImportError as e:
        print(f"❌ Kokoro导入失败: {e}")
        print("💡 请运行: pip install kokoro-tts")
        return False
    except Exception as e:
        print(f"❌ TTS初始化失败: {e}")
        return False

def test_determinism(tts, text="测试文本", repeat=3):
    """测试TTS确定性 - 相同输入应该产生相同输出"""
    print(f"\n🎯 测试确定性 (重复{repeat}次)...")

    hashes = []
    durations = []

    for i in range(repeat):
        audio, duration = tts.generate(text, lang='zh')
        audio_hash = hashlib.md5(audio).hexdigest()
        hashes.append(audio_hash)
        durations.append(duration)
        print(f"  第{i+1}次: hash={audio_hash[:8]}..., duration={duration}ms")

    # 验证所有哈希相同
    if len(set(hashes)) == 1:
        print("✅ 确定性验证通过 - 所有输出完全相同")
        return True
    else:
        print("❌ 确定性验证失败 - 输出不一致")
        return False

def test_audio_quality(tts):
    """测试音频质量"""
    print("\n🔊 测试音频质量...")

    test_cases = [
        ("短文本", "欢迎关注"),
        ("中文句子", "今天分享三个超级实用的AI工具"),
        ("长文本", "欢迎来到我的AI工具频道，今天分享三个能帮你提高10倍工作效率的AI工具，关注我获取更多技巧")
    ]

    for name, text in test_cases:
        try:
            audio, duration = tts.generate(text, lang='zh')

            # 保存测试音频文件
            output_dir = Path("outputs/test_audio")
            output_dir.mkdir(parents=True, exist_ok=True)

            filename = output_dir / f"{name}_{int(time.time())}.mp3"
            with open(filename, 'wb') as f:
                f.write(audio)

            print(f"✅ {name}: {duration}ms → {filename}")

        except Exception as e:
            print(f"❌ {name}测试失败: {e}")

def main():
    """主测试函数"""
    print("🚀 Kokoro TTS 引擎测试")
    print("=" * 50)

    # 基本功能测试
    results = test_kokoro_basic()
    if not results:
        print("\n❌ 基本功能测试失败，请检查Kokoro安装")
        sys.exit(1)

    print(f"\n📊 基本测试结果:")
    print(f"  平均处理时间: {sum(r['elapsed'] for r in results)/len(results):.2f}s")
    print(f"  平均音频时长: {sum(r['duration'] for r in results)/len(results):.0f}ms")

    # 确定性测试
    from kokoro import TTS
    tts = TTS()

    if test_determinism(tts):
        print("✅ 确定性验证通过")
    else:
        print("❌ 确定性验证失败 - 这是个严重问题！")

    # 音频质量测试
    test_audio_quality(tts)

    print("\n" + "=" * 50)
    print("🎉 测试完成！请检查 outputs/test_audio/ 目录听音频质量")

if __name__ == "__main__":
    main()