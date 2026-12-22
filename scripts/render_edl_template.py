#!/usr/bin/env python3
"""[模板] 按保守 EDL 从原片渲染干净版成片。

⚠️ 参考实现，不能直接复用数值：WORK / SRC / KEEPS 来自一次真实交付，
   必须按本次素材重新核定（silencedetect -35dB 与 -45dB 交叉验证 +
   probe_segments.py 的 VAD 分句）。完整决策流程见
   references/pipeline-stage-a.md 第 1.5 / 1.6 步。
   关键坑：-ss 必须放在 -i 之前（文件内注释有实测说明）。

背景：auto-editor 默认音量阈值对偏轻的口播原片（-31.8 LUFS）过于激进，
实测会误切轻声字（"假学习"->"假学"、"讲给你听"->"讲给你"）。
本脚本改用 silencedetect + VAD 转写人工核定的保留段，只删长空白与确认的重说，
所有 0.2-0.7s 自然换气 100% 保留，不切任何语音字。

改 KEEPS 列表（原片时间轴，秒）即可重渲；无需改动其他逻辑。
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

HOME = Path.home()
FF = str(HOME / ".workbuddy" / "video-pipeline" / "bin" / "ffmpeg")
FP = str(HOME / ".workbuddy" / "video-pipeline" / "bin" / "ffprobe")
WORK = Path(__file__).resolve().parent
SRC = WORK / "00_source_clean.mp4"

# 原片时间轴上的保留段（秒）。删除的区间：
#   [0, 8.25)      片头空白 + 场记嘀咕"再往下滑一下" + 长停顿
#   [34.08, 36.38) 第一遍"教授他人能逼他自己"（说了一半重来）
#   [39.88, 60.70) "在我们有点慢了" + 长停顿 + 第一遍"…作业写完还能讲完" + 长停顿
#   [68.58, 70.04) 片尾空白
KEEPS = [
    (8.25, 34.08),
    (36.38, 39.88),
    (60.70, 68.58),
]

FADE = 0.03          # 每段 30ms 音频淡入淡出，防爆音
CRF = "15"           # 高画质，尽量贴近原片
BITRATE = "192k"     # AAC 48kHz 立体声


def run(cmd, **kw):
    p = subprocess.run(cmd, capture_output=True, text=True, **kw)
    if p.returncode != 0:
        print("FAILED:", " ".join(map(str, cmd)), file=sys.stderr)
        print((p.stderr or "")[-2500:], file=sys.stderr)
        sys.exit(1)
    return p


def probe_duration(path):
    out = run([FP, "-v", "error", "-show_entries", "format=duration",
               "-of", "csv=p=0", str(path)]).stdout.strip()
    return float(out)


def main():
    print("源片:", SRC, " 时长:", probe_duration(SRC))
    seg_files = []
    for i, (start, end) in enumerate(KEEPS):
        dur = end - start
        out = WORK / ("02_seg%d.mp4" % i)
        af = "afade=t=in:st=0:d={f},afade=t=out:st={o:.3f}:d={f}".format(
            f=FADE, o=max(0.0, dur - FADE))
        # ⚠️ -ss 必须放在 -i 之前（输入 seek）。实测放在 -i 之后时，
        # 本机 ffmpeg 会把 -t 解释成"停止于输入时间戳"而非"输出时长"，
        # 导致实际只取到 (dur - start) 秒，余下用静音填充，音频整段丢失。
        cmd = [
            FF, "-y", "-ss", "%.3f" % start, "-i", str(SRC),
            "-t", "%.3f" % dur,
            "-map", "0:v:0", "-map", "0:a:0",
            "-c:v", "libx264", "-preset", "medium", "-crf", CRF,
            "-pix_fmt", "yuv420p", "-r", "30000/1001",
            "-c:a", "aac", "-b:a", BITRATE, "-ar", "48000", "-ac", "2",
            "-af", af, "-movflags", "+faststart", str(out),
        ]
        print("  seg%d  %.2f-%.2f (%.2fs) ..." % (i, start, end, dur), flush=True)
        run(cmd)
        print("     实际 %.3fs" % probe_duration(out), flush=True)
        seg_files.append(out)

    listfile = WORK / "02_concat_list.txt"
    listfile.write_text("".join("file '%s'\n" % f for f in seg_files), encoding="utf-8")
    concat = WORK / "02_concat.mp4"
    print("拼接（无损 copy）...", flush=True)
    run([FF, "-y", "-f", "concat", "-safe", "0", "-i", str(listfile),
         "-c", "copy", "-movflags", "+faststart", str(concat)])
    print("  拼接时长 %.3fs" % probe_duration(concat), flush=True)

    # 两遍线性响度归一化：保真度高于单遍动态（不做动态压缩）
    print("响度测量（pass 1）...", flush=True)
    p1 = run([FF, "-hide_banner", "-i", str(concat),
              "-af", "loudnorm=I=-14:TP=-1.2:LRA=11:print_format=json",
              "-f", "null", "-"])
    blocks = re.findall(r"\{\s*\"input_i\".*?\}", p1.stderr, re.S)
    if not blocks:
        print("无法解析 loudnorm 测量结果", file=sys.stderr)
        print(p1.stderr[-2000:], file=sys.stderr)
        sys.exit(1)
    m = json.loads(blocks[-1])
    measured = {
        "I": m["input_i"], "TP": m["input_tp"], "LRA": m["input_lra"],
        "thresh": m["input_thresh"], "offset": m["target_offset"],
    }
    print("  measured:", measured, flush=True)

    af2 = ("loudnorm=I=-14:TP=-1.2:LRA=11"
           ":measured_I={I}:measured_TP={TP}:measured_LRA={LRA}"
           ":measured_thresh={thresh}:offset={offset}"
           ":linear=true:print_format=summary").format(**measured)
    final = WORK / "03_干净版成片.mp4"
    print("响度归一化 + 封装（pass 2，视频 copy 不重编码）...", flush=True)
    run([FF, "-y", "-i", str(concat), "-af", af2,
         "-c:v", "copy", "-c:a", "aac", "-b:a", BITRATE,
         "-ar", "48000", "-ac", "2", "-movflags", "+faststart", str(final)])
    print("  成片时长 %.3fs" % probe_duration(final), flush=True)
    print("DONE:", final, flush=True)


if __name__ == "__main__":
    main()
