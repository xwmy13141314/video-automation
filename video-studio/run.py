#!/usr/bin/env python3
"""Video Studio 启动入口

用法：
  python run.py            # 启动服务，打开 http://localhost:8765
  python run.py --install  # 首次运行：安装依赖 + Playwright Chromium

本入口会自动使用 WorkBuddy 隔离 Python 环境（如果存在），并优先使用国内镜像安装 Chromium。
"""
import os
import shutil
import sys
from pathlib import Path


MANAGED_PYTHON = "/Users/rocky/.workbuddy/binaries/python/versions/3.13.12/bin/python3"
MANAGED_VENV = "/Users/rocky/.workbuddy/binaries/python/envs/default"


def venv_python() -> str:
    return os.path.join(MANAGED_VENV, "bin", "python3")


def python_executable() -> str:
    # 依赖（含 playwright）装在 venv 里，优先返回 venv
    for candidate in (venv_python(), MANAGED_PYTHON):
        if Path(candidate).exists():
            return candidate
    return sys.executable


def deps_missing() -> list:
    missing = []
    for mod in ("fastapi", "uvicorn", "edge_tts", "jinja2"):
        try:
            __import__(mod)
        except ImportError:
            missing.append(mod)
    return missing


def ensure_deps():
    missing = deps_missing()
    if missing:
        print(f"缺少依赖：{missing}")
        print("请运行：pip install -r requirements.txt")
        sys.exit(1)


def ensure_playwright():
    try:
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            p.chromium.launch().close()
        return True
    except Exception:
        return False


def main():
    # 优先使用国内镜像下载 Chromium
    os.environ.setdefault("PLAYWRIGHT_DOWNLOAD_HOST", "https://cdn.npmmirror.com/binaries/playwright")

    # 当前解释器缺依赖时，自动切换到 WorkBuddy venv 重新执行
    # （sys.executable 判断保证最多切换一次，不会无限循环）
    if deps_missing() and sys.executable != venv_python() and Path(venv_python()).exists():
        print("当前 Python 缺少依赖，切换到 WorkBuddy 环境重启…")
        sys.stdout.flush()
        os.execv(venv_python(), [venv_python(), *sys.argv])

    if "--install" in sys.argv:
        import subprocess
        print("安装 Playwright Chromium（约 100MB，仅首次）…")
        subprocess.run([python_executable(), "-m", "playwright", "install", "chromium"], check=True)
        print("安装完成")
        return

    ensure_deps()
    if not ensure_playwright():
        print("检测到 Playwright Chromium 未安装，正在自动安装…")
        import subprocess
        subprocess.run([python_executable(), "-m", "playwright", "install", "chromium"], check=True)

    print("\n  Video Studio 已启动 → http://localhost:8765\n")
    import uvicorn
    uvicorn.run("app.main:app", host="127.0.0.1", port=8765, log_level="warning")


if __name__ == "__main__":
    main()
