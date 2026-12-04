#!/usr/bin/env python3
"""VAD 分段转写：拿到准确的分句边界。

何时必须用（实测踩过的坑）：
  Whisper 在无 VAD 或素材含 >=1s 长静音时，会把整段当成一个 segment，
  词级时间戳被按字符比例拉伸，完全不可靠（实测 12 个词跨 8 秒，
  中间正是 4.93s 长静音）。此时不能用 words JSON 的词时间戳定剪辑切点。
  本脚本启用 Silero VAD 输出 segment 级边界，start 可靠、落在静音里。

用法:
  <commands.transcribe_python> probe_segments.py <media> \
      --model-dir <commands.whisper_model> --language zh [--min-silence 300] \
      [--json segments.json]

输出: 每行 "序号  start-end  文本"，末尾附每个 segment 首尾词时间戳。
必须用 venv 的 python（依赖 faster_whisper / ctranslate2 / av），不能用系统 python3。
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from transcribe_local import apply_av_patch, resolve_model  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("input", help="音视频文件或 16k mono wav")
    ap.add_argument("--model", default="large-v3-turbo")
    ap.add_argument("--model-dir", default=None, help="模型目录绝对路径")
    ap.add_argument("--language", default="zh")
    ap.add_argument("--min-silence", type=int, default=300,
                    help="VAD 最短静音毫秒，默认 300")
    ap.add_argument("--json", default=None, help="可选：把分段结果写成 JSON")
    args = ap.parse_args()

    src = Path(args.input).expanduser()
    if not src.is_file():
        print("ERROR: 输入文件不存在: %s" % src, file=sys.stderr)
        return 2

    apply_av_patch()
    model_path = resolve_model(args.model, args.model_dir)
    from faster_whisper import WhisperModel

    model = WhisperModel(model_path, device="cpu", compute_type="int8")
    segments, info = model.transcribe(
        str(src), language=args.language, beam_size=5,
        word_timestamps=True, vad_filter=True,
        vad_parameters={"min_silence_duration_ms": args.min_silence,
                        "speech_pad_ms": 100},
    )
    rows = []
    for i, s in enumerate(segments):
        ws = list(s.words or [])
        first = (ws[0].word, round(float(ws[0].start), 3)) if ws else (None, None)
        last = (ws[-1].word, round(float(ws[-1].end), 3)) if ws else (None, None)
        rows.append({
            "index": i,
            "start": round(float(s.start), 3),
            "end": round(float(s.end), 3),
            "text": (s.text or "").strip(),
            "first_word": first[0], "first_start": first[1],
            "last_word": last[0], "last_end": last[1],
        })

    print("segment 数 = %d   duration = %.2f" % (len(rows), float(getattr(info, "duration", 0))))
    print()
    for r in rows:
        print("%2d  %7.2f - %7.2f  %s" % (r["index"], r["start"], r["end"], r["text"]))
    print()
    print("=== 首尾词时间戳（用于定精修切点）===")
    for r in rows:
        print(" seg%2d  first=%r@%.2f  last=%r@%.2f" % (
            r["index"], r["first_word"], r["first_start"] or 0,
            r["last_word"], r["last_end"] or 0))

    if args.json:
        out = Path(args.json).expanduser()
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps({"duration": float(getattr(info, "duration", 0)),
                                   "segments": rows}, ensure_ascii=False, indent=2),
                       encoding="utf-8")
        print("\nJSON:", out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
