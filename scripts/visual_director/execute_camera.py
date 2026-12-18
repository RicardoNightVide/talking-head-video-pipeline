#!/usr/bin/env python3
"""Render real digital camera moves over a clean A-roll MP4 using FFmpeg.

Input/output audio is deliberately omitted. The final locked voice track must be
added once after the visual timeline (including covers/cutaways) is assembled.
"""
from __future__ import annotations
import argparse, json, math, shutil, subprocess, sys
from pathlib import Path
from media_tool_resolver import resolve_tool


def run(cmd: list[str]) -> subprocess.CompletedProcess[str]:
    p = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    if p.returncode:
        raise RuntimeError(
            f"command failed ({p.returncode}): {' '.join(map(str, cmd))}\n{p.stderr[-5000:]}"
        )
    return p


def probe(path: Path, ffprobe: str = "ffprobe") -> dict:
    p = run([ffprobe, "-v", "error", "-show_streams", "-show_format", "-of", "json", str(path)])
    data = json.loads(p.stdout)
    v = next((s for s in data.get("streams", []) if s.get("codec_type") == "video"), None)
    if not v:
        raise ValueError("input has no video stream")
    frame_rate = v.get("avg_frame_rate", "30/1")
    if "/" in frame_rate:
        n, d = frame_rate.split("/", 1)
        fps = float(n) / max(float(d), 1e-9)
    else:
        fps = float(frame_rate)
    return {
        "width": int(v["width"]), "height": int(v["height"]), "fps": fps,
        "duration": float(data.get("format", {}).get("duration", v.get("duration", 0))),
    }


def _expr_number(v: float) -> str:
    return f"{float(v):.8f}"


def _smooth(progress: str) -> str:
    # FFmpeg expression commas are protected by the surrounding single quotes
    # in crop_filter().
    u = f"min(max(({progress}),0),1)"
    return f"(({u})*({u})*(3-2*({u})))"


def _lerp(a: float, b: float, e: str) -> str:
    return f"({_expr_number(a)}+({_expr_number(b-a)})*({e}))"


def crop_filter(camera: dict, duration: float, out_w: int, out_h: int, fps: int) -> str:
    """Build a frame-evaluated zoompan expression for real zoom and pan.

    FFmpeg's crop filter in modern builds evaluates x/y per frame but fixes
    width/height at initialization. That makes crop-based push-ins silently
    fail. zoompan evaluates zoom and focal position for every output frame.
    """
    a, b = camera["from"], camera["to"]
    movement = camera["movement"]
    easing = camera.get("easing", "smoothstep")

    for point in (a, b):
        scale = float(point["scale"])
        if scale > 1.001:
            half = 0.5 / scale
            if (float(point["cx"]) - half < -0.002 or float(point["cx"]) + half > 1.002 or
                    float(point["cy"]) - half < -0.002 or float(point["cy"]) + half > 1.002):
                raise ValueError("camera focal point exceeds crop bounds; refusing a clamped/no-op move")
    if movement == "pan_x":
        if min(float(a["scale"]), float(b["scale"])) < 1.04:
            raise ValueError("pan_x requires scale >=1.04; 1.0x has no crop area to pan")
        if abs(float(b["scale"]) - float(a["scale"])) > 0.005:
            raise ValueError("pan_x must keep scale constant")
    if movement == "pan_y":
        if min(float(a["scale"]), float(b["scale"])) < 1.04:
            raise ValueError("pan_y requires scale >=1.04; 1.0x has no crop area to pan")
        if abs(float(b["scale"]) - float(a["scale"])) > 0.005:
            raise ValueError("pan_y must keep scale constant")

    if movement == "locked":
        z = _expr_number(a["scale"])
        cx, cy = _expr_number(a["cx"]), _expr_number(a["cy"])
    elif movement == "reframe_cut":
        z = _expr_number(b["scale"])
        cx, cy = _expr_number(b["cx"]), _expr_number(b["cy"])
    else:
        progress = f"on/({max(duration, 1e-6):.8f}*{fps})"
        e = _smooth(progress) if easing == "smoothstep" else f"min(max(({progress}),0),1)"
        z = _lerp(a["scale"], b["scale"], e)
        cx, cy = _lerp(a["cx"], b["cx"], e), _lerp(a["cy"], b["cy"], e)

    x = f"max(0,min(iw-iw/({z}),({cx})*iw-iw/(2*({z}))))"
    y = f"max(0,min(ih-ih/({z}),({cy})*ih-ih/(2*({z}))))"
    # zoompan 'on' is the frame counter local to this filtered segment.
    # d=1 preserves one output frame per input frame; fps is explicit.
    return (
        f"zoompan=z='{z}':x='{x}':y='{y}':d=1:s={out_w}x{out_h}:fps={fps},"
        f"setsar=1,format=yuv420p"
    )


def validate_plan_timing(plan: dict, source_duration: float) -> None:
    shots = plan.get("shots")
    if not isinstance(shots, list) or not shots:
        raise ValueError("plan.shots must be a non-empty array")
    expected = 0.0
    for i, shot in enumerate(shots):
        start, end = float(shot["start_sec"]), float(shot["end_sec"])
        if abs(start - expected) > 0.08:
            raise ValueError(f"shot {shot.get('id', i)} does not continue timeline at {expected:.3f}s")
        if end <= start:
            raise ValueError(f"shot {shot.get('id', i)} has non-positive duration")
        expected = end
    if expected > source_duration + 0.15:
        raise ValueError(f"plan ends at {expected:.3f}s beyond source duration {source_duration:.3f}s")
    if abs(expected - float(plan["project"]["duration_sec"])) > 0.12:
        raise ValueError("last shot end does not match project.duration_sec")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--video", required=True, type=Path)
    ap.add_argument("--plan", required=True, type=Path)
    ap.add_argument("--out", required=True, type=Path)
    ap.add_argument("--fps", type=int, default=30)
    ap.add_argument("--crf", type=int, default=17)
    ap.add_argument("--preset", default="medium")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--ffmpeg", default=None, help="Explicit ffmpeg path; auto-detects WorkBuddy/Doubao local bins")
    ap.add_argument("--ffprobe", default=None, help="Explicit ffprobe path; auto-detects WorkBuddy/Doubao local bins")
    args = ap.parse_args()
    if args.fps < 1 or args.fps > 120:
        raise SystemExit("--fps must be 1..120")
    try:
        ffmpeg = resolve_tool("ffmpeg", args.ffmpeg)
        ffprobe = resolve_tool("ffprobe", args.ffprobe)
    except FileNotFoundError as exc:
        raise SystemExit(str(exc))

    video = args.video.resolve()
    plan = json.loads(args.plan.read_text(encoding="utf-8"))
    meta = probe(video, ffprobe)
    validate_plan_timing(plan, meta["duration"])
    canvas = plan["project"]["canvas"]
    out_w, out_h = map(int, canvas)
    if abs(meta["width"] / meta["height"] - out_w / out_h) > 0.01:
        raise SystemExit(
            f"aspect mismatch: input {meta['width']}x{meta['height']} vs plan {out_w}x{out_h}; "
            "use an explicit reframing stage, do not stretch"
        )

    graph: list[str] = []
    labels: list[str] = []
    receipt_shots: list[dict] = []
    camera_events = 0
    visible_duration = 0.0
    for i, shot in enumerate(plan["shots"]):
        start, end = float(shot["start_sec"]), float(shot["end_sec"])
        dur = end - start
        camera = shot["camera"]
        vf = crop_filter(camera, dur, out_w, out_h, args.fps)
        graph.append(
            f"[0:v]trim=start={start:.6f}:end={end:.6f},setpts=PTS-STARTPTS,{vf}[v{i}]"
        )
        labels.append(f"[v{i}]")
        move = camera["movement"]
        fr, to = camera["from"], camera["to"]
        changed = (
            abs(fr["scale"] - to["scale"]) +
            abs(fr["cx"] - to["cx"]) +
            abs(fr["cy"] - to["cy"])
        ) > 0.002
        applied = move != "locked" and (changed or move == "reframe_cut")
        camera_events += int(applied)
        if shot.get("speaker_visible"):
            visible_duration += dur
        receipt_shots.append({
            "id": shot["id"], "start": start, "end": end,
            "movement": move, "from": fr, "to": to,
            "speaker_visible": shot["speaker_visible"],
            "camera_event_applied": applied,
            "camera_change": {
                "scale_delta": round(to["scale"] - fr["scale"], 5),
                "cx_delta": round(to["cx"] - fr["cx"], 5),
                "cy_delta": round(to["cy"] - fr["cy"], 5),
            },
        })
    graph.append("".join(labels) + f"concat=n={len(labels)}:v=1:a=0[vout]")

    args.out.parent.mkdir(parents=True, exist_ok=True)
    receipt_path = args.out.with_suffix(args.out.suffix + ".camera-receipt.json")
    cmd = [
        ffmpeg, "-y", "-hide_banner", "-loglevel", "error", "-i", str(video),
        "-filter_complex", ";".join(graph), "-map", "[vout]", "-an",
        "-c:v", "libx264", "-preset", args.preset, "-crf", str(args.crf),
        "-r", str(args.fps), "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(args.out),
    ]
    receipt = {
        "schema": "visual-director.camera-receipt.v1",
        "status": "planned" if args.dry_run else "pending",
        "input": str(video), "output": str(args.out), "source": meta,
        "canvas": [out_w, out_h], "fps": args.fps,
        "shot_count": len(plan["shots"]), "camera_events": camera_events,
        "speaker_visibility": round(visible_duration / float(plan["project"]["duration_sec"]), 4),
        "shots": receipt_shots,
    }
    if args.dry_run:
        receipt["command"] = cmd
        print(json.dumps(receipt, ensure_ascii=False, indent=2))
        return 0

    run(cmd)
    rendered = probe(args.out, ffprobe)
    if rendered["width"] != out_w or rendered["height"] != out_h:
        raise SystemExit("rendered dimensions do not match plan canvas")
    expected_duration = float(plan["project"]["duration_sec"])
    if abs(rendered["duration"] - expected_duration) > 0.15:
        raise SystemExit(f"rendered duration drift: {rendered['duration']} vs {expected_duration}")
    if camera_events == 0:
        raise SystemExit("no camera events were executed; refusing to report success")
    receipt["status"] = "pass"
    receipt["rendered"] = rendered
    receipt_path.write_text(json.dumps(receipt, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({
        "status": "pass", "output": str(args.out), "receipt": str(receipt_path),
        "camera_events": camera_events, "rendered": rendered,
    }, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (ValueError, KeyError, RuntimeError, OSError, TypeError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        sys.exit(2)
