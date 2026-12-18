#!/usr/bin/env python3
"""Resolve ffmpeg/ffprobe robustly for Doubao/WorkBuddy on macOS and other hosts."""
from __future__ import annotations
import os, shutil, platform
from pathlib import Path

def resolve_tool(name: str, explicit: str | None = None) -> str:
    env_key = "VIDEO_PIPELINE_" + name.upper()
    candidates = []
    if explicit:
        candidates.append(Path(explicit).expanduser())
    if os.environ.get(env_key):
        candidates.append(Path(os.environ[env_key]).expanduser())
    root = Path(os.environ.get("VIDEO_PIPELINE_HOME", str(Path.home()/".workbuddy"/"video-pipeline"))).expanduser()
    suffix = ".exe" if platform.system().lower() == "windows" else ""
    candidates += [
        root/"bin"/(name+suffix),
        Path.home()/"WorkBuddy"/"2026-12-01-14-33-38"/"neuron-video"/(name+suffix),
        Path("/usr/local/bin")/(name+suffix),
        Path("/opt/homebrew/bin")/(name+suffix),
    ]
    found = shutil.which(name)
    if found:
        candidates.append(Path(found))
    for p in candidates:
        if p.is_file() and os.access(p, os.X_OK):
            return str(p.resolve())
    searched = ", ".join(str(p) for p in candidates)
    raise FileNotFoundError(f"{name} not found. Searched: {searched}. Set {env_key} or --{name}.")
