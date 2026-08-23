#!/usr/bin/env python3
"""
快速TTS测试 - 验证Kokoro安装和基本功能
"""

import sys
import time

def test_kokoro():
    """测试Kokoro TTS"""
    print("🔧 测试Kokoro TTS...")

    try:
        from kokoro import TTS
        print("✅ Kokoro导入成功")

        tts = TTS()
        print("✅ TTS初始化成功")

        test_text = "欢迎来到我的频道"
        print(f"🎙️  测试文本: '{test_text}'")

        start_time = time.time()
        audio, duration = tts.generate(test_text, lang='zh')
        elapsed = time.time() - start_time

        print(f"✅ 音频生成成功!")
        print(f"   时长: {duration}ms")
        print(f"   处理时间: {elapsed:.2f}s")
        print(f"   音频大小: {len(audio)} bytes")

        # 保存测试音频
        import os
        os.makedirs("outputs", exist_ok=True)
        with open("outputs/test_audio.mp3", 'wb') as f:
            f.write(audio)
        print(f"💾 音频已保存: outputs/test_audio.mp3")

        return True

    except ImportError as e:
        print(f"❌ Kokoro导入失败: {e}")
        print("💡 请安装Kokoro: pip install kokoro")
        return False
    except Exception as e:
        print(f"❌ TTS测试失败: {e}")
        return False

def test_alternative_tts():
    """测试备选TTS方案"""
    print("\n🔄 测试备选TTS方案...")

    try:
        import edge_tts
        print("✅ Edge TTS可用")

        # 生成测试音频
        import asyncio
        communicate = edge_tts.Communicate("测试语音", "zh-CN-XiaoxiaoNeural")
        asyncio.run(communicate.save("outputs/edge_test.mp3"))
        print("✅ Edge TTS测试音频已保存")

        return True

    except ImportError:
        print("⚠️  Edge TTS未安装")
        print("💡 可以安装: pip install edge-tts")
        return False
    except Exception as e:
        print(f"❌ Edge TTS测试失败: {e}")
        return False

def main():
    """主函数"""
    print("🚀 TTS快速测试")
    print("=" * 40)

    # 测试Kokoro
    kokoro_ok = test_kokoro()

    if not kokoro_ok:
        print("\n⚠️  Kokoro不可用，测试备选方案...")
        test_alternative_tts()

    print("\n" + "=" * 40)
    print("🎯 下一步: 根据测试结果决定TTS方案")

if __name__ == "__main__":
    main()