#!/usr/bin/env python3
"""End-to-end regression: prove zoom and pan alter a static frame, not just JSON."""
from __future__ import annotations
import json, shutil, subprocess, sys, tempfile
from pathlib import Path
from media_tool_resolver import resolve_tool

ROOT = Path(__file__).resolve().parents[1]
EXEC = Path(__file__).with_name("execute_camera.py")


def run(cmd):
    p = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    if p.returncode:
        raise RuntimeError(p.stderr[-3000:])
    return p


def write_ppm(path: Path, w=540, h=960):
    # A static high-frequency grid/gradient makes crop/zoom movement measurable.
    with path.open("wb") as f:
        f.write(f"P6\n{w} {h}\n255\n".encode("ascii"))
        for y in range(h):
            row = bytearray()
            for x in range(w):
                grid = 255 if ((x // 40) + (y // 40)) % 2 else 35
                row.extend((grid, (x * 255) // (w - 1), (y * 255) // (h - 1)))
            f.write(row)


def read_ppm(path: Path):
    data = path.read_bytes()
    parts = data.split(b"\n", 3)
    if len(parts) != 4 or parts[0] != b"P6":
        raise ValueError("invalid PPM frame")
    w, h = map(int, parts[1].split())
    raw = parts[3]
    return w, h, raw


def mean_diff(a, b):
    if len(a) != len(b):
        raise ValueError("frame sizes differ")
    return sum(abs(x-y) for x, y in zip(a, b)) / len(a)


def main():
    try:
        ffmpeg = resolve_tool("ffmpeg")
        ffprobe = resolve_tool("ffprobe")
    except FileNotFoundError as exc:
        raise SystemExit(f"SKIP: {exc}")
    with tempfile.TemporaryDirectory(prefix="visual-director-camera-test-") as tmp:
        d = Path(tmp)
        still, source, plan_path, output = d/"pattern.ppm", d/"source.mp4", d/"plan.json", d/"camera.mp4"
        write_ppm(still)
        run([ffmpeg, "-hide_banner", "-loglevel", "error", "-loop", "1", "-framerate", "30", "-i", str(still), "-t", "4", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-preset", "ultrafast", "-y", str(source)])
        plan = {
            "version": "6.0.0",
            "project": {"source_file": str(source), "duration_sec": 4, "canvas": [540, 960], "caption_safe_zone": {"x": 0.04, "y": 0.80, "w": 0.92, "h": 0.17}, "subject_regions": [], "speaker_visibility_target": 0.0, "max_zoom": 1.15},
            "shots": [
                {"id": "push", "start_sec": 0, "end_sec": 2, "speaker_visible": False, "camera": {"movement": "push_in", "from": {"scale": 1, "cx": 0.5, "cy": 0.5}, "to": {"scale": 1.12, "cx": 0.5, "cy": 0.5}, "easing": "smoothstep"}},
                {"id": "pan", "start_sec": 2, "end_sec": 4, "speaker_visible": False, "camera": {"movement": "pan_x", "from": {"scale": 1.12, "cx": 0.5, "cy": 0.5}, "to": {"scale": 1.12, "cx": 0.54, "cy": 0.5}, "easing": "smoothstep"}}
            ]
        }
        plan_path.write_text(json.dumps(plan), encoding="utf-8")
        run([sys.executable, str(EXEC), "--video", str(source), "--plan", str(plan_path), "--out", str(output), "--fps", "30", "--crf", "18", "--preset", "ultrafast", "--ffmpeg", ffmpeg, "--ffprobe", ffprobe])
        samples = {}
        for key, t in (("push_a", "0.05"), ("push_b", "1.95"), ("pan_a", "2.05"), ("pan_b", "3.95")):
            frame = d/f"{key}.ppm"
            run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-ss", t, "-i", str(output), "-frames:v", "1", "-f", "image2", "-vcodec", "ppm", "-y", str(frame)])
            samples[key] = read_ppm(frame)
        push_delta = mean_diff(samples["push_a"][2], samples["push_b"][2])
        pan_delta = mean_diff(samples["pan_a"][2], samples["pan_b"][2])
        receipt = json.loads(output.with_suffix(".mp4.camera-receipt.json").read_text(encoding="utf-8"))
        if receipt.get("status") != "pass" or receipt.get("camera_events") != 2:
            raise SystemExit("FAIL: camera execution receipt did not record both events")
        # Encoded H.264 noise is far below these thresholds on this static image.
        if push_delta < 3.0:
            raise SystemExit(f"FAIL: push-in was not visibly applied (mean pixel delta {push_delta:.2f})")
        if pan_delta < 3.0:
            raise SystemExit(f"FAIL: horizontal pan was not visibly applied (mean pixel delta {pan_delta:.2f})")
        print(json.dumps({"status": "pass", "push_mean_pixel_delta": round(push_delta, 2), "pan_mean_pixel_delta": round(pan_delta, 2), "camera_events": receipt["camera_events"], "rendered": receipt["rendered"]}, indent=2))


if __name__ == "__main__":
    try:
        main()
    except (RuntimeError, ValueError, OSError, KeyError) as exc:
        print(f"FAIL: {exc}", file=sys.stderr)
        sys.exit(1)
