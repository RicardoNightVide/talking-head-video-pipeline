#!/usr/bin/env python3
"""Create and verify an isolated OpenCV runtime for V6 subject analysis.

This script does not modify Doubao's Python environment or reuse MCP environments.
It installs packages only into the dedicated venv under VIDEO_PIPELINE_HOME.
"""
from __future__ import annotations
import argparse
import json
import os
import platform
import subprocess
import sys
import venv
from pathlib import Path

CASCADE_NAME = "haarcascade_frontalface_alt2.xml"

def run(cmd: list[str]) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, text=True, stdout=subprocess.PIPE,
                          stderr=subprocess.STDOUT, check=False)

def verify(python: Path) -> dict:
    code = r"""
import json, sys
try:
    import numpy
    import cv2
except Exception as exc:
    print(json.dumps({"ok": False, "stage": "import", "error": repr(exc)}))
    raise SystemExit(2)
cascade = __import__("pathlib").Path(cv2.data.haarcascades) / "haarcascade_frontalface_alt2.xml"
if not cascade.is_file():
    print(json.dumps({"ok": False, "stage": "cascade_file", "error": str(cascade)}))
    raise SystemExit(3)
detector = cv2.CascadeClassifier(str(cascade))
if detector.empty():
    print(json.dumps({"ok": False, "stage": "cascade_load", "error": str(cascade)}))
    raise SystemExit(4)
print(json.dumps({"ok": True, "python": sys.version.split()[0],
                  "numpy": numpy.__version__, "opencv": cv2.__version__,
                  "cascade": str(cascade), "cascade_loadable": True}))
"""
    p = run([str(python), "-c", code])
    try:
        payload = json.loads(p.stdout.strip().splitlines()[-1])
    except Exception:
        payload = {"ok": False, "stage": "verify", "error": p.stdout[-3000:]}
    payload["returncode"] = p.returncode
    return payload

def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--python", default=sys.executable,
                    help="Python interpreter used only to create the isolated venv")
    ap.add_argument("--venv", type=Path,
                    default=Path(os.environ.get("VIDEO_PIPELINE_HOME",
                         str(Path.home() / ".workbuddy" / "video-pipeline"))) / "vision-venv")
    ap.add_argument("--no-install", action="store_true",
                    help="Only verify an existing dedicated venv; do not create or install")
    args = ap.parse_args()
    base = Path(args.venv).expanduser()
    py = base / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    if not args.no_install:
        if not Path(args.python).expanduser().exists():
            print(json.dumps({"status":"fail","stage":"interpreter",
                              "error":f"Python interpreter not found: {args.python}"}, ensure_ascii=False))
            return 2
        base.parent.mkdir(parents=True, exist_ok=True)
        if not py.exists():
            venv.EnvBuilder(with_pip=True, clear=False).create(base)
        install = run([str(py), "-m", "pip", "install", "--upgrade",
                       "pip", "numpy", "opencv-python-headless>=4.8,<5"])
        if install.returncode:
            print(json.dumps({"status":"fail","stage":"install",
                              "python":str(py),"log":install.stdout[-5000:]}, ensure_ascii=False, indent=2))
            return 3
    if not py.exists():
        print(json.dumps({"status":"fail","stage":"venv_missing",
                          "error":f"Dedicated environment not found: {py}"}, ensure_ascii=False))
        return 4
    result = verify(py)
    result.update({"status":"pass" if result.get("ok") else "fail",
                   "venv_python":str(py), "host_arch":platform.machine()})
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result.get("ok") else 5

if __name__ == "__main__":
    raise SystemExit(main())
