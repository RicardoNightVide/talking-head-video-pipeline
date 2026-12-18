#!/usr/bin/env python3
"""Convert SRT to ASS with the V6 branded, lightly animated subtitle treatment.

The output keeps cue timing and wording, adds a short fade at cue boundaries, and
uses a semi-transparent company-blue backing box. It does not alter the source SRT.
"""
from __future__ import annotations
import argparse
import re
from pathlib import Path

TIME = re.compile(r"^(\d{2}):(\d{2}):(\d{2})[,.](\d{3})$")

def ass_time(value: str) -> str:
    m = TIME.match(value.strip())
    if not m:
        raise ValueError("Invalid SRT timestamp: " + value)
    h, minute, sec, ms = map(int, m.groups())
    total_cs = round(((h * 3600 + minute * 60 + sec) * 1000 + ms) / 10)
    hours, rem = divmod(total_cs, 360000)
    minutes, rem = divmod(rem, 6000)
    seconds, centis = divmod(rem, 100)
    return f"{hours}:{minutes:02d}:{seconds:02d}.{centis:02d}"

def clean_text(value: str) -> str:
    value = re.sub(r"<br\s*/?>", lambda _match: r"\N", value, flags=re.I)
    value = re.sub(r"</?(?:i|b|u)>", "", value, flags=re.I)
    value = re.sub(r"<[^>]+>", "", value)
    value = value.replace("{", r"\{").replace("}", r"\}")
    return value.replace("\n", r"\N").strip()

def convert(srt_text: str, width: int = 1080, height: int = 1920,
            fade_ms: int = 90) -> str:
    if width < 1 or height < 1:
        raise ValueError("Canvas dimensions must be positive")
    if fade_ms < 0 or fade_ms > 500:
        raise ValueError("fade_ms must be between 0 and 500")
    blocks = re.split(r"\n\s*\n", srt_text.strip())
    events = []
    for block in blocks:
        lines = block.replace("\r", "").split("\n")
        ti = next((i for i, line in enumerate(lines) if " --> " in line), None)
        if ti is None:
            continue
        start, end = [x.strip() for x in lines[ti].split(" --> ", 1)]
        text = clean_text("\n".join(lines[ti + 1:]))
        if not text:
            continue
        start_ass, end_ass = ass_time(start), ass_time(end)
        # Prevent fade durations exceeding very short cue lengths.
        def ms_of(t):
            h, m, rest = t.split(":")
            s, cs = rest.split(".")
            return ((int(h)*3600 + int(m)*60 + int(s))*100 + int(cs))*10
        duration = max(0, ms_of(end_ass) - ms_of(start_ass))
        fade = min(fade_ms, duration // 3)
        tag = f"{{\\fad({fade},{fade})}}" if fade else ""
        events.append(f"Dialogue: 0,{start_ass},{end_ass},V6Brand,,0,0,0,,{tag}{text}")
    header = f"""[Script Info]
; V6 branded subtitles - generated from the supplied SRT
ScriptType: v4.00+
WrapStyle: 2
ScaledBorderAndShadow: yes
PlayResX: {width}
PlayResY: {height}

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: V6Brand,Noto Sans CJK SC,{max(28,round(height*0.030))},&H00FFFFFF,&H00FFFFFF,&H00A24D00,&H77A24D00,-1,0,0,0,100,100,0,0,3,0,0,2,{round(width*0.07)},{round(width*0.07)},{round(height*0.11)},1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    return header + "\n".join(events) + ("\n" if events else "")

def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--srt", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--width", type=int, default=1080)
    ap.add_argument("--height", type=int, default=1920)
    ap.add_argument("--fade-ms", type=int, default=90)
    args = ap.parse_args()
    text = convert(args.srt.read_text(encoding="utf-8-sig"), args.width, args.height, args.fade_ms)
    if not text.split("[Events]", 1)[-1].strip():
        raise SystemExit("SRT contains no valid subtitle cues")
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(text, encoding="utf-8")
    print(f"ASS written: {args.out} ({text.count('Dialogue: ')} cues)")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
