#!/usr/bin/env python3
"""下载 faster-whisper 模型到流水线目录（串行、可重试、可复现）。

用法:
    python3 setup_model.py                     默认 large-v3-turbo
    python3 setup_model.py --model small      轻量兜底模型
    python3 setup_model.py --out /path        自定义 models 根目录

设计要点（来自真实踩坑）:
- 默认走 hf-mirror.com 国内镜像；huggingface.co 主站不通
- 禁用 Xet 与并发下载；镜像不支持 Range 请求，并发会触发 429
- 文件严格串行下载，失败指数退避重试
- 只写 models/ 目录，不改动其他组件
"""
from __future__ import annotations

import argparse
import os
import sys
import time
from pathlib import Path

MODEL_REPOS = {
    "large-v3-turbo": "mobiuslabsgmbh/faster-whisper-large-v3-turbo",
    "large-v3": "Systran/faster-whisper-large-v3",
    "medium": "Systran/faster-whisper-medium",
    "small": "Systran/faster-whisper-small",
    "tiny": "Systran/faster-whisper-tiny",
}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", default="large-v3-turbo", choices=sorted(MODEL_REPOS))
    parser.add_argument("--mirror", default=os.environ.get("HF_ENDPOINT", "https://hf-mirror.com"))
    parser.add_argument("--out", default=None, help="models 根目录；默认跟随 VIDEO_PIPELINE_HOME")
    parser.add_argument("--force", action="store_true", help="模型已存在也重新校验/补缺文件")
    args = parser.parse_args()

    os.environ["HF_ENDPOINT"] = args.mirror
    os.environ["HF_HUB_DISABLE_XET"] = "1"
    os.environ["HF_HUB_DISABLE_IMPLICIT_TOKEN"] = "1"

    try:
        from huggingface_hub import hf_hub_download, list_repo_files
    except ImportError:
        print("ERROR: 缺少 huggingface_hub。必须用流水线 venv 的 Python 运行本脚本：", file=sys.stderr)
        print("  <commands.transcribe_python> scripts/setup_model.py --model large-v3-turbo", file=sys.stderr)
        print("  系统 python3 通常没有该依赖（check_env.py 是纯标准库，可用系统 python3）。", file=sys.stderr)
        return 2

    # 与 check_env.py / transcribe_local.py 保持同一根目录解析规则
    env_root = os.environ.get("VIDEO_PIPELINE_HOME")
    default_root = (Path(env_root).expanduser() / "models" if env_root else
                    Path.home() / ".workbuddy" / "video-pipeline" / "models")
    root = Path(args.out).expanduser() if args.out else default_root
    target = root / args.model
    target.mkdir(parents=True, exist_ok=True)
    repo = MODEL_REPOS[args.model]
    print("repo={} target={}".format(repo, target), flush=True)

    # 已下载完整则直接返回（幂等，重复跑不联网）；--force 可强制重新校验补缺
    if not args.force and (target / "model.bin").is_file() and (target / "config.json").is_file():
        print("SKIP 模型已存在: {}".format(target), flush=True)
        print("DONE model_dir={}".format(target), flush=True)
        return 0

    files = []
    for attempt in range(8):
        try:
            files = [
                name for name in list_repo_files(repo)
                if "/" not in name and not name.endswith((".gitattributes", "README.md"))
            ]
            break
        except Exception as exc:
            print("list retry {}: {}".format(attempt, str(exc)[:130]), flush=True)
            time.sleep(8 + attempt * 5)
    if not files:
        print("FAILED: 无法获取模型文件清单", flush=True)
        return 2
    print("files: {}".format(files), flush=True)

    failed = []
    for name in files:
        for attempt in range(8):
            try:
                downloaded = hf_hub_download(
                    repo_id=repo, filename=name, local_dir=str(target))
                size = Path(downloaded).stat().st_size if Path(downloaded).is_file() else 0
                print("OK {} ({:.1f} MB)".format(name, size / 1024 / 1024), flush=True)
                break
            except Exception as exc:
                print("retry {} {}: {}".format(attempt, name, str(exc)[:130]), flush=True)
                time.sleep(8 + attempt * 6)
        else:
            failed.append(name)
        time.sleep(2)

    if failed:
        print("FAILED files: {}".format(failed), flush=True)
        return 1
    print("DONE model_dir={}".format(target), flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
