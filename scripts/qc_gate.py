#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""口播视频流水线 · 成片一次性质检门禁（v3.6 新增）

把过去分多次手敲的 ffprobe / blackdetect / silencedetect / ebur128 /
抽帧审核 / 底部一致性专项，收成一条确定性命令，避免「渲完 → 发现问题 →
再诊断 → 再重渲」的返工循环。

用法:
    python3 qc_gate.py --video B-roll成片_高清版.mp4 \
        --audio-src 03_干净版成片.mp4 \
        --width 1080 --height 1920 --fps 30 --tag hd \
        --out-dir renders --json

    # 只做核心探针（无 Pillow 的环境自动降级，像素级检查记为 skipped）
    python3 qc_gate.py --video out.mp4 --width 540 --height 960 --fps 15 --json

约束:
- 只读视频，不修改成片；只在 --out-dir 写 JSON 与审核拼图
- ffmpeg / ffprobe 默认取 ~/.workbuddy/video-pipeline/bin/，可用 --ffmpeg/--ffprobe 覆盖
- Pillow 可选：缺失时跳过像素级检查与拼图，并在 JSON 标 skipped
- status=fail 时退出码 1，禁止交付，先按 findings.fix 修

退出码: 0 = pass, 1 = fail(有 error), 2 = 参数/工具/探测错误
"""
from __future__ import annotations

import argparse
import json
import re
import shutil
import statistics
import subprocess
import sys
from pathlib import Path

try:
    from PIL import Image, ImageDraw, ImageFont  # noqa: F401
    HAS_PIL = True
except ImportError:
    HAS_PIL = False

DEFAULT_BIN = Path.home() / ".workbuddy" / "video-pipeline" / "bin"


def probe_json(ffprobe: str, path: Path) -> dict:
    p = subprocess.run([ffprobe, "-v", "error", "-show_streams", "-show_format", "-of", "json", str(path)],
                       capture_output=True, text=True)
    if p.returncode != 0:
        raise RuntimeError(f"ffprobe 失败: {p.stderr[-600:]}")
    return json.loads(p.stdout)


def run_cap(cmd: list[str]) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, capture_output=True, text=True)


def font(size: int):
    for p in ("/System/Library/Fonts/Helvetica.ttc", "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"):
        if Path(p).exists():
            try:
                return ImageFont.truetype(p, size)
            except Exception:
                pass
    return ImageFont.load_default()


def make_sheet(ffmpeg: str, video: Path, out: Path, times: list[float],
               cols: int, cw: int, ch: int, label_h: int, name: str) -> dict:
    """按时间点抽帧拼 contact sheet。"""
    tmp = out / f"_qc_frames_{name}"
    if tmp.exists():
        for p in tmp.glob("*.png"):
            p.unlink()
    else:
        tmp.mkdir(parents=True)
    paths = []
    for i, t in enumerate(times):
        p = tmp / f"t{i:03d}.png"
        r = run_cap([ffmpeg, "-y", "-ss", f"{t:.3f}", "-i", str(video),
                     "-frames:v", "1", "-vf", f"scale={cw}:{ch}", str(p)])
        if r.returncode == 0 and p.exists():
            paths.append((t, p))
    rows = (len(paths) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * cw, max(1, rows) * (ch + label_h)), "#dfe7f2")
    d = ImageDraw.Draw(sheet)
    f = font(16)
    for i, (t, p) in enumerate(paths):
        x, y = (i % cols) * cw, (i // cols) * (ch + label_h)
        d.text((x + 6, y + 2), f"t={t:.2f}s", fill="#102a4c", font=f)
        sheet.paste(Image.open(p).convert("RGB"), (x, y + label_h))
    dest = out / f"audit_{name}.png"
    sheet.save(dest)
    shutil.rmtree(tmp, ignore_errors=True)
    return dict(image=str(dest), frames=len(paths))


def bottom_consistency(ffmpeg: str, video: Path, out: Path, W: int, H: int, tag: str) -> dict:
    """v3.5 专项：密集抽帧验证底部无纯黑且颜色恒定（黑条忽有忽无的根治验收）。"""
    tmp = out / f"_qc_bottom_{tag}"
    if tmp.exists():
        for p in tmp.glob("*.png"):
            p.unlink()
    else:
        tmp.mkdir(parents=True)
    r = run_cap([ffmpeg, "-y", "-i", str(video), "-vf", "fps=4",
                 "-start_number", "0", str(tmp / "f_%04d.png")])
    if r.returncode != 0:
        return dict(status="error", message=r.stderr[-400:])
    files = sorted(tmp.glob("f_*.png"))
    if not files:
        return dict(status="error", message="未抽到帧")
    y0, y1 = int(H * 0.90), int(H * 0.99)
    black_ratios, samples = [], []
    for p in files:
        im = Image.open(p).convert("RGB")
        px = im.load()
        nb = tot = 0
        for y in range(y0, y1, 4):
            for x in range(0, W, 6):
                cr, cg, cb = px[x, y][:3]
                tot += 1
                if cr < 38 and cg < 38 and cb < 38:
                    nb += 1
        black_ratios.append(nb / tot)
        samples.append(px[W // 2, int(H * 0.948)][:3])
    spread = [round(statistics.pstdev([s[i] for s in samples]), 2) for i in range(3)]
    # 底部时间拼图（肉眼看有没有忽有忽无的横带）
    CW, CH, cols = 135, 45, 10
    rows = (len(files) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * (CW + 4), rows * (CH + 18)), "#d9dee6")
    d = ImageDraw.Draw(sheet)
    f = font(12)
    for i, p in enumerate(files):
        im = Image.open(p).convert("RGB")
        crop = im.crop((0, int(H * 0.78), W, H)).resize((CW, CH))
        rr, cc = divmod(i, cols)
        x, y = cc * (CW + 4), rr * (CH + 18)
        d.text((x + 2, y + 1), f"{i / 4:.2f}s", fill="#102a4c", font=f)
        sheet.paste(crop, (x, y + 16))
    tl = out / f"diag_bottom_timeline_{tag}.png"
    sheet.save(tl)
    shutil.rmtree(tmp, ignore_errors=True)
    return dict(status="checked", frames=len(files), y0=y0, y1=y1,
                max_black_ratio=round(max(black_ratios), 4),
                mean_black_ratio=round(sum(black_ratios) / len(black_ratios), 4),
                center_sample=list(samples[len(samples) // 2]),
                center_color_stdev=spread, timeline_image=str(tl))


def main() -> int:
    ap = argparse.ArgumentParser(description="成片一次性质检门禁（v3.6）")
    ap.add_argument("--video", required=True, help="待质检成片")
    ap.add_argument("--audio-src", help="阶段 A 干净版成片（用于时长对齐校验）")
    ap.add_argument("--width", type=int, default=1080)
    ap.add_argument("--height", type=int, default=1920)
    ap.add_argument("--fps", type=float, default=30)
    ap.add_argument("--tag", default="qc", help="产物文件名后缀")
    ap.add_argument("--out-dir", default=".", help="JSON 与审核图输出目录")
    ap.add_argument("--seams", nargs="*", type=float, default=[], help="接缝秒数，额外抽前后帧")
    ap.add_argument("--ffmpeg", default=str(DEFAULT_BIN / "ffmpeg"))
    ap.add_argument("--ffprobe", default=str(DEFAULT_BIN / "ffprobe"))
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()

    FF, FP = args.ffmpeg, args.ffprobe
    if not Path(FF).exists():
        FF = shutil.which("ffmpeg") or FF
    if not Path(FP).exists():
        FP = shutil.which("ffprobe") or FP
    video = Path(args.video)
    out = Path(args.out_dir)
    if not video.exists():
        print(json.dumps(dict(status="fail", error=f"成片不存在: {video}"), ensure_ascii=False, indent=2))
        return 2
    if not out.exists():
        out.mkdir(parents=True)

    try:
        info = probe_json(FP, video)
    except Exception as e:
        print(json.dumps(dict(status="fail", error=str(e)), ensure_ascii=False, indent=2))
        return 2

    vs = next((s for s in info["streams"] if s["codec_type"] == "video"), None)
    au = next((s for s in info["streams"] if s["codec_type"] == "audio"), None)
    if not vs or not au:
        print(json.dumps(dict(status="fail", error="缺少视频流或音频流"), ensure_ascii=False, indent=2))
        return 2

    def frac(v):
        try:
            a, b = str(v).split("/")
            return float(a) / float(b)
        except Exception:
            return None

    dur = float(info["format"]["duration"])
    r_fps, a_fps = frac(vs.get("r_frame_rate")), frac(vs.get("avg_frame_rate"))
    findings = []

    def err(rule, msg, fix):
        findings.append(dict(rule=rule, severity="error", message=msg, fix=fix))

    def warn(rule, msg, fix):
        findings.append(dict(rule=rule, severity="warning", message=msg, fix=fix))

    # --- 规格 ---
    if vs["width"] != args.width or vs["height"] != args.height:
        err("resolution", f"分辨率 {vs['width']}x{vs['height']} != {args.width}x{args.height}",
            "高清用 --resolution=portrait --quality high --fps 30；composition 保持 540x960")
    if r_fps is None or abs(r_fps - args.fps) > 0.01 or a_fps is None or abs(a_fps - args.fps) > 0.01:
        err("frame_rate", f"r_fps={vs.get('r_frame_rate')} avg_fps={vs.get('avg_frame_rate')}，期望 {args.fps}",
            "concat 必须 filter_complex 重编码并显式 -r；不要用 concat demuxer -c copy（会错乱成 45/1）")
    if vs.get("pix_fmt") != "yuv420p":
        warn("pix_fmt", f"pix_fmt={vs.get('pix_fmt')}", "建议 yuv420p 保证播放器兼容")

    # --- 解码 / 黑段 / 静音 / 响度 ---
    dec = run_cap([FF, "-v", "error", "-i", str(video), "-f", "null", "-"])
    decode_ok = dec.returncode == 0 and not dec.stderr.strip()
    if not decode_ok:
        err("decode", f"完整解码失败: {dec.stderr[-300:]}", "重新拼接，检查分段是否损坏")

    blk = run_cap([FF, "-i", str(video), "-vf", "blackdetect=d=0.1:pix_th=0.10", "-an", "-f", "null", "-"])
    n_black = len(re.findall(r"black_start", blk.stderr))
    if n_black:
        err("black_segments", f"检出 {n_black} 段黑帧",
            "body 改 #eef4fc + 拼接阶段叠恒定底板；别用 opacity:0 的全屏黑底")

    sil = run_cap([FF, "-i", str(video), "-af", "silencedetect=noise=-45dB:d=0.8", "-f", "null", "-"])
    n_sil = len(re.findall(r"silence_start", sil.stderr))
    if n_sil > 2:
        err("long_silences", f"检出 {n_sil} 段 >=0.8s 长静音", "检查音轨是否贴回阶段 A 完整音轨")
    elif n_sil:
        warn("long_silences", f"检出 {n_sil} 段 >=0.8s 静音（可能是自然换气）", "连播确认，不必返工")

    ebu = run_cap([FF, "-i", str(video), "-filter_complex", "ebur128", "-f", "null", "-"])
    iv = re.findall(r"I:\s*(-?[\d.]+) LUFS", ebu.stderr)
    lufs = float(iv[-1]) if iv else None
    if lufs is None:
        warn("loudness", "未解析到 integrated LUFS", "确认 ebur128 输出格式")
    elif abs(lufs - (-14.0)) > 1.5:
        err("loudness", f"integrated {lufs} LUFS 偏离 -14 超过 1.5", "阶段 A 两遍线性 loudnorm I=-14 TP=-1.2 LRA=11")

    # --- 时长对齐（v3.4 修过的末尾无声画面） ---
    align = None
    if args.audio_src and Path(args.audio_src).exists():
        try:
            ai = probe_json(FP, Path(args.audio_src))
            ad = float(ai["format"]["duration"])
            align = dict(video_duration=round(dur, 3), audio_src_duration=round(ad, 3),
                         delta=round(dur - ad, 3))
            if abs(dur - ad) > 0.06:
                err("duration_align", f"视频 {dur:.3f}s 与音轨 {ad:.3f}s 相差 {abs(dur-ad):.3f}s",
                    "贴音轨时加 -t <干净版时长> -shortest，或用 -c:v libx264 重编码对齐；别留 -c:v copy 的尾部残帧")
        except Exception as e:
            warn("duration_align", f"音轨探测失败: {e}", "确认 --audio-src 可读")

    # --- 底部一致性专项（v3.5 黑条验收） ---
    bottom = dict(status="skipped", reason="Pillow 不可用")
    if HAS_PIL:
        # 用 ffprobe 探测到的真实宽高，不要用 --width/--height 期望值：
        # 传错尺寸时底部采样区会跟着错位，给出误导性的「黑条复现」结论
        bottom = bottom_consistency(FF, video, out, vs["width"], vs["height"], args.tag)
        if bottom.get("status") == "error":
            warn("bottom_consistency", bottom.get("message", ""), "确认 ffmpeg 可抽帧")
        else:
            if bottom["max_black_ratio"] > 0.02:
                err("bottom_consistency",
                    f"底部近黑占比峰值 {bottom['max_black_ratio']} > 0.02，黑条可能复现",
                    "拼接阶段无条件叠加恒定公司蓝底板（overlay=...:shortest=1），并确认 body 非 #000")
            if max(bottom["center_color_stdev"]) > 5.0:
                err("bottom_consistency",
                    f"底部中心点颜色标准差 {bottom['center_color_stdev']} > 5，底部仍在跳变",
                    "底板必须不透明、恒定、不参与任何淡入淡出动画")

    # --- 审核拼图 ---
    audits = {}
    if HAS_PIL:
        times = sorted(set([round(0.8 + 2.5 * i, 2) for i in range(15) if 0.8 + 2.5 * i < dur - 0.05]
                           + [round(s + d, 2) for s in args.seams for d in (-0.10, 0.10)
                              if 0 < s + d < dur - 0.05]))
        audits["full_timeline"] = make_sheet(FF, video, out, times, 4, 270, 480, 24, f"full_timeline_{args.tag}")
        caps = sorted(set([round(min(dur - 0.1, t), 2) for t in
                           [dur * f for f in (0.08, 0.28, 0.48, 0.67, 0.88)]]))
        audits["captions"] = make_sheet(FF, video, out, caps, 2, 540, 960, 0, f"captions_{args.tag}")

    errs = [f for f in findings if f["severity"] == "error"]
    result = dict(
        status="fail" if errs else "pass",
        file=str(video), tag=args.tag,
        spec=dict(width=vs["width"], height=vs["height"], duration=round(dur, 3),
                  size_bytes=video.stat().st_size,
                  r_frame_rate=vs.get("r_frame_rate"), avg_frame_rate=vs.get("avg_frame_rate"),
                  nb_frames=vs.get("nb_frames"), pix_fmt=vs.get("pix_fmt"),
                  audio=dict(codec=au.get("codec_name"), sample_rate=au.get("sample_rate"),
                             channels=au.get("channels"))),
        checks=dict(decode_ok=decode_ok, black_segments=n_black, long_silences=n_sil,
                    integrated_lufs=lufs, duration_align=align,
                    bottom_consistency=bottom, audits=audits,
                    pillow=HAS_PIL),
        summary=dict(errors=len(errs), warnings=len(findings) - len(errs)),
        findings=findings,
        next_action=("禁止交付，按 findings.fix 修复后重跑" if errs else "质检通过，可交付"),
    )
    (out / f"qc_gate_{args.tag}.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print(f"[{result['status'].upper()}] {video.name} | errors={result['summary']['errors']} "
              f"warnings={result['summary']['warnings']}")
        for f in findings:
            print(f"  {f['severity']:<7} {f['rule']:<20} {f['message']}")
            print(f"          fix: {f['fix']}")
        print(f"  JSON: {out / f'qc_gate_{args.tag}.json'}")
        print(result["next_action"])
    return 0 if result["status"] == "pass" else 1


if __name__ == "__main__":
    sys.exit(main())
