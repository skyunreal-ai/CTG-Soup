#!/usr/bin/env python3
"""从 GitHub Release 更新 CTG 控制台（console/ 目录）。"""
from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import time
import urllib.request
from pathlib import Path

ROOT = Path("/www/wwwroot/panel9999")
REPO = "skyunreal-ai/CTG-Soup"


def main() -> int:
    if len(sys.argv) != 2 or not re.fullmatch(r"[0-9A-Za-z._-]{1,32}", sys.argv[1]):
        print("用法: update_console.py <tag>")
        return 2
    tag = sys.argv[1]
    req = urllib.request.Request(
        f"https://api.github.com/repos/{REPO}/releases/tags/{tag}",
        headers={"User-Agent": "ctg-panel", "Accept": "application/vnd.github+json"},
    )
    with urllib.request.urlopen(req, timeout=25) as resp:
        release = json.load(resp)
    print(f"发行版 {release.get('tag_name')} · {release.get('published_at')}")

    tmp = Path(tempfile.mkdtemp(prefix="ctg-console-"))
    archive = tmp / "release.tgz"
    urllib.request.urlretrieve(release["tarball_url"], archive)
    with tarfile.open(archive) as tf:
        tf.extractall(tmp / "src")
    base = next((tmp / "src").iterdir())
    console = base / "console"
    if not console.is_dir():
        print("错误：该发行版不包含 console/ 目录，无法更新控制台")
        return 1

    backup = ROOT / "backups" / f"console-{time.strftime('%Y%m%d-%H%M%S')}"
    backup.mkdir(parents=True, exist_ok=True)
    for name in ("app.py", "VERSION", "requirements.txt", "static"):
        src = ROOT / name
        if not src.exists():
            continue
        if src.is_dir():
            shutil.copytree(src, backup / name)
        else:
            shutil.copy2(src, backup / name)
    print(f"已备份到 {backup}")

    shutil.copy2(console / "app.py", ROOT / "app.py")
    target_static = ROOT / "static"
    if target_static.exists():
        shutil.rmtree(target_static)
    shutil.copytree(console / "static", target_static)
    for name in ("VERSION", "requirements.txt"):
        if (console / name).exists():
            shutil.copy2(console / name, ROOT / name)
    print("已写入 app.py / static / VERSION")

    req_file = ROOT / "requirements.txt"
    if req_file.exists():
        print("安装依赖…")
        subprocess.run([str(ROOT / "venv/bin/pip"), "install", "-q", "-r", str(req_file)], check=False)

    print("重启 ctg-panel…")
    subprocess.Popen(["sh", "-c", "sleep 2; systemctl restart ctg-panel"], start_new_session=True)
    print("完成，页面会在几秒后重新可用")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
