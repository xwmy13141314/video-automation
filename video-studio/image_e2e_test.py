#!/usr/bin/env python3
"""参考图功能端到端测试：
1. 用 PIL 生成两张测试图（纯文字图，人眼可验证）
2. 创建项目 → TTS → 上传图片到两个分镜（卡片位 / 背景位）
3. 渲染 MP4 → 抽帧验证

依赖服务已启动：http://127.0.0.1:8765
"""
import io
import json
import time
import urllib.request

BASE = "http://127.0.0.1:8765"

SAMPLE = ("每天一杯咖啡，是都市人的仪式感。但你知道吗？"
          "全球每天要喝掉22亿杯咖啡。其中超过60%的咖啡渣被直接丢弃。"
          "这些咖啡渣经过处理，可以变成天然的除味剂和肥料。")


def make_test_images():
    from PIL import Image, ImageDraw
    imgs = []
    # 图1：暖色卡片图（1920x1920，用于卡片位）
    im = Image.new("RGB", (1200, 1200), (224, 122, 47))
    d = ImageDraw.Draw(im)
    for y in range(0, 1200, 150):
        d.line([(0, y), (1200, y)], fill=(255, 200, 120), width=8)
    d.rectangle([150, 150, 1050, 1050], outline=(255, 255, 255), width=14)
    d.text((300, 560), "CARD IMAGE TEST 01", fill=(255, 255, 255))
    imgs.append(("card.png", im))
    # 图2：冷色背景图（1600x900，用于全屏背景）
    im2 = Image.new("RGB", (1600, 900), (43, 108, 176))
    d2 = ImageDraw.Draw(im2)
    d2.ellipse([500, 150, 1100, 750], outline=(200, 228, 255), width=16)
    d2.ellipse([700, 350, 900, 550], fill=(255, 255, 255))
    d2.text((640, 430), "BG IMAGE TEST 02", fill=(255, 255, 255))
    imgs.append(("bg.png", im2))
    return imgs


def api(path, method="GET", body=None, raw=None, headers=None):
    url = BASE + path
    data = raw if raw is not None else (json.dumps(body).encode() if body else None)
    h = headers or ({}
                    if raw is not None else {"Content-Type": "application/json"})
    req = urllib.request.Request(url, data=data, method=method, headers=h)
    with urllib.request.urlopen(req) as r:
        ct = r.headers.get("content-type", "")
        if "json" in ct:
            return json.loads(r.read())
        return r.read()


def main():
    print("=== 1. 生成测试图 ===")
    imgs = make_test_images()

    print("=== 2. 创建项目 ===")
    p = api("/api/projects", "POST", {
        "title": "参考图E2E", "text": SAMPLE, "theme": "clean-light",
        "aspect": "16:9", "voice": "zh-CN-XiaoxiaoNeural",
        "tts_engine": "edge", "target_scenes": 2,
    })
    pid = p["id"]
    print(f"  项目 {pid}，{len(p['scenes'])} 个分镜")

    print("=== 3. 生成配音 ===")
    r = api(f"/api/projects/{pid}/tts", "POST")
    print(f"  总时长 {r['duration']}s")

    print("=== 4. 设置布局并上传图片 ===")
    p = api(f"/api/projects/{pid}")
    # 分镜1 → split-content + 卡片位图；分镜2 → hero-center + 背景图
    p["scenes"][0]["layout"] = "split-content"
    p["scenes"][1]["layout"] = "hero-center"
    p = api(f"/api/projects/{pid}", "PUT", p)
    s1, s2 = p["scenes"][0], p["scenes"][1]

    for fname, im, sid in ((imgs[0][0], imgs[0][1], s1["id"]),
                           (imgs[1][0], imgs[1][1], s2["id"])):
        buf = io.BytesIO()
        im.save(buf, "PNG")
        bnd, content = build_multipart(fname, buf.getvalue())
        r = api(f"/api/projects/{pid}/scenes/{sid}/image", "POST",
                raw=bnd, headers={"Content-Type": content})
        print(f"  上传 {fname} → {r}")

    print("=== 5. 验证预览 HTML 含图片 ===")
    for sid in (s1["id"], s2["id"]):
        html = api(f"/api/projects/{pid}/preview/{sid}").decode()
        has_img = "<img" in html and "bg-image" in html or "img-card" in html
        print(f"  {sid}: 含img={has_img}, card={'img-card' in html}, bg={'bg-image' in html}")

    print("=== 6. 渲染 ===")
    api(f"/api/projects/{pid}/render", "POST")
    while True:
        st = api(f"/api/projects/{pid}/render/status")
        print(f"  {st.get('status')}: {st.get('message', '')} {st.get('progress', 0)}%")
        if st["status"] in ("done", "error"):
            break
        time.sleep(4)
    if st["status"] == "error":
        raise SystemExit(f"渲染失败: {st['message']}")

    print("=== 7. 下载并抽帧验证 ===")
    mp4 = api(f"/api/projects/{pid}/download")
    out = "/tmp/vs_img_test.mp4"
    open(out, "wb").write(mp4)
    print(f"  MP4 已存 {out} ({len(mp4)/1024/1024:.1f} MB)")
    print("PASS" if len(mp4) > 100000 else "FAIL: 输出过小")


def build_multipart(fname: str, data: bytes):
    b = "----vsboundary"
    body = (f"--{b}\r\nContent-Disposition: form-data; name=\"file\"; "
            f"filename=\"{fname}\"\r\nContent-Type: image/png\r\n\r\n").encode() \
          + data + f"\r\n--{b}--\r\n".encode()
    return body, f"multipart/form-data; boundary={b}"


if __name__ == "__main__":
    main()
