#!/usr/bin/env python3
"""本地 Whisper 转写：媒体文件 -> 与 video-use 兼容的 words JSON。

用法:
    python3 transcribe_local.py input.mp4
    python3 transcribe_local.py input.mp4 --output take.words.json --model large-v3-turbo
    python3 transcribe_local.py input.mp4 --language zh --beam-size 5

输出契约（下游 pack_transcripts.py / render.py / timeline_view.py 直接可读）:
    {"words": [{"type":"word","text":"...","start":0.0,"end":0.3},
               {"type":"spacing","text":" ","start":0.3,"end":0.5}, ...],
     "text": "...", "language": "zh", "duration": 12.3, "model": "..."}

关键设计:
- 内置 PyAV >= 19 兼容补丁（该版本移除了 metadata_errors 参数，
  而 faster-whisper 1.2.x 的 audio.py 仍会传它）；补丁幂等、进程级
- 模型优先读 $VIDEO_PIPELINE_HOME/models/<model> 本地目录，避免联网
- 词间空隙写成 spacing 条目，下游才能按 >=0.5s 静音断句
- 纯本地，零 API key、零网络请求（模型已下载时）
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path


def apply_av_patch():
    """PyAV >= 19 移除 metadata_errors；剥掉该参数以兼容 faster-whisper。"""
    try:
        import av
    except ImportError:
        return False
    if getattr(av.open, "_pipeline_patched", False):
        return True
    original = av.open

    def patched_open(*args, **kwargs):
        kwargs.pop("metadata_errors", None)
        return original(*args, **kwargs)

    patched_open._pipeline_patched = True
    av.open = patched_open
    return True


def resolve_model(name, override):
    """解析模型位置，兼容三种传法（消除 SKILL.md 里 commands.whisper_model 的歧义）：
      1) --model-dir / override 显式路径
      2) --model 传绝对路径目录（check_env.commands.whisper_model 就是这种）
      3) --model 传模型名，落到 $VIDEO_PIPELINE_HOME/models/<name>
    """
    candidate = override or name
    p = Path(candidate).expanduser()
    if p.is_absolute() and (p / "model.bin").is_file():
        return str(p)
    if override:
        return override
    root = Path(os.environ.get("VIDEO_PIPELINE_HOME",
                              str(Path.home() / ".workbuddy" / "video-pipeline")))
    local = root / "models" / name
    if (local / "model.bin").is_file():
        return str(local)
    return name


def transcribe(input_path, model_path, language, beam_size, vad, device, compute_type):
    from faster_whisper import WhisperModel

    model = WhisperModel(model_path, device=device, compute_type=compute_type)
    kwargs = {
        "beam_size": beam_size,
        "word_timestamps": True,
        "vad_filter": vad,
    }
    if language and language != "auto":
        kwargs["language"] = language
    if vad:
        kwargs["vad_parameters"] = {"min_silence_duration_ms": 500}

    segments, info = model.transcribe(input_path, **kwargs)
    raw_words = []
    for segment in segments:
        for word in segment.words:
            text = (word.word or "").strip()
            if not text:
                continue
            raw_words.append({
                "type": "word",
                "text": text,
                "start": round(float(word.start), 3),
                "end": round(float(word.end), 3),
                "speaker_id": None,
            })
    return raw_words, info


def with_spacing(raw_words):
    result = []
    previous_end = None
    for word in raw_words:
        if previous_end is not None and word["start"] > previous_end:
            result.append({
                "type": "spacing",
                "text": " ",
                "start": round(previous_end, 3),
                "end": round(word["start"], 3),
            })
        result.append(word)
        previous_end = word["end"]
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("input", help="音视频文件路径")
    parser.add_argument("--output", default=None, help="输出 JSON 路径")
    parser.add_argument("--model", default="large-v3-turbo")
    parser.add_argument("--model-dir", default=None, help="模型目录绝对路径")
    parser.add_argument("--language", default="zh", help="zh / en / auto")
    parser.add_argument("--beam-size", type=int, default=5)
    parser.add_argument("--no-vad", action="store_true", help="关闭 VAD 过滤")
    parser.add_argument("--device", default="cpu")
    parser.add_argument("--compute-type", default="int8")
    args = parser.parse_args()

    source = Path(args.input).expanduser()
    if not source.is_file():
        print("ERROR: 输入文件不存在: {}".format(source), file=sys.stderr)
        return 2

    os.environ.setdefault("HF_ENDPOINT", "https://hf-mirror.com")
    os.environ.setdefault("HF_HUB_DISABLE_XET", "1")
    apply_av_patch()

    model_path = resolve_model(args.model, args.model_dir)
    print("model={} input={}".format(model_path, source), file=sys.stderr)
    raw_words, info = transcribe(
        str(source), model_path, args.language, args.beam_size,
        not args.no_vad, args.device, args.compute_type)

    words = with_spacing(raw_words)
    payload = {
        "words": words,
        "text": "".join(w["text"] for w in raw_words),
        "language": getattr(info, "language", args.language),
        "duration": round(float(getattr(info, "duration", 0.0)), 3),
        "model": args.model,
        "source": str(source),
    }
    output = Path(args.output).expanduser() if args.output else source.with_suffix(".words.json")
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print("WORDS={} DURATION={}s OUTPUT={}".format(
        len(raw_words), payload["duration"], output), file=sys.stderr)
    print(str(output))
    return 0


if __name__ == "__main__":
    sys.exit(main())
