#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""v4.3 deterministic camera crop executor. Standard library only; FFmpeg is runtime dependency."""
import argparse
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

CODECS = {"libx264", "h264_videotoolbox"}
MOTIONS = {"locked", "push_in", "pull_out"}
FRAMINGS = {"wide", "medium", "close", "detail"}

def validate(plan):
    errors = []
    if not isinstance(plan, dict) or plan.get("version") != "1.0":
        return ["plan must be an object with version 1.0"]
    src = plan.get("source_file")
    if not isinstance(src, str) or not src:
        errors.append("source_file is required")
    out = plan.get("output")
    if not isinstance(out, dict):
        errors.append("output must be an object")
        out = {}
    for k in ("width", "height", "fps"):
        if not isinstance(out.get(k), int) or isinstance(out.get(k), bool) or out[k] <= 0:
            errors.append("output." + k + " must be a positive integer")
    codec = out.get("video_codec", "libx264")
    if codec not in CODECS:
        errors.append("unsupported video_codec")
    shots = plan.get("shots")
    if not isinstance(shots, list) or not shots:
        return errors + ["shots must be a non-empty array"]
    seen, last_end = set(), 0.0
    for i, s in enumerate(shots):
        tag = "shots[%d]" % i
        if not isinstance(s, dict):
            errors.append(tag + " must be an object")
            continue
        sid = s.get("id")
        if not isinstance(sid, str) or not re.match(r"^[A-Za-z0-9_-]+$", sid):
            errors.append(tag + " invalid id")
        elif sid in seen:
            errors.append(tag + " duplicate id")
        seen.add(sid)
        a, b = s.get("start_sec"), s.get("end_sec")
        if not isinstance(a, (int, float)) or isinstance(a, bool) or not isinstance(b, (int, float)) or isinstance(b, bool) or a < 0 or b <= a:
            errors.append(tag + " invalid time range")
        else:
            if a < last_end - 0.04:
                errors.append(tag + " overlaps previous shot")
            last_end = b
        if s.get("framing") not in FRAMINGS:
            errors.append(tag + " invalid framing")
        for k in ("center_x", "center_y"):
            v = s.get(k)
            if not isinstance(v, (int, float)) or isinstance(v, bool) or not 0 <= v <= 1:
                errors.append(tag + " " + k + " must be 0..1")
        for k in ("zoom_start", "zoom_end"):
            v = s.get(k)
            if not isinstance(v, (int, float)) or isinstance(v, bool) or not 1 <= v <= 1.8:
                errors.append(tag + " " + k + " must be 1..1.8")
        motion = s.get("motion", "locked")
        if motion not in MOTIONS:
            errors.append(tag + " invalid motion")
        elif isinstance(s.get("zoom_start"), (int, float)) and isinstance(s.get("zoom_end"), (int, float)):
            z0, z1 = float(s["zoom_start"]), float(s["zoom_end"])
            if motion == "locked" and abs(z1-z0) > 0.001:
                errors.append(tag + " locked motion requires equal zoom_start and zoom_end")
            elif motion == "push_in" and z1 < z0:
                errors.append(tag + " push_in requires zoom_end >= zoom_start")
            elif motion == "pull_out" and z1 > z0:
                errors.append(tag + " pull_out requires zoom_end <= zoom_start")
    return errors

def ffmpeg_filter(shot, width, height, fps, frames=None):
    # Coordinates are normalized against the source frame. Zoom is digital crop only,
    # never a claim of a real second camera angle.
    z0 = float(shot["zoom_start"])
    z1 = float(shot["zoom_end"])
    cx = float(shot["center_x"])
    cy = float(shot["center_y"])
    duration = float(shot["end_sec"]) - float(shot["start_sec"])
    frames = max(1, int(frames if frames is not None else round(duration * fps)))
    if abs(z1 - z0) < 0.001:
        z = z0
        crop = "crop=iw/{z}:ih/{z}:max(0,min(iw-iw/{z},(iw-iw/{z})*{cx})):max(0,min(ih-ih/{z},(ih-ih/{z})*{cy}))".format(z=z, cx=cx, cy=cy)
        return crop + ",scale={}:{}:flags=lanczos,fps={},setsar=1".format(width, height, fps)
    # zoompan animates a smooth digital push/pull while keeping the requested focal point.
    inc = (z1 - z0) / frames
    z_expr = "min(max({:.6f}+on*{:.9f},1),1.8)".format(z0, inc)
    x_expr = "iw/2-(iw/zoom/2)+({:.5f}-0.5)*(iw-iw/zoom)".format(cx)
    y_expr = "ih/2-(ih/zoom/2)+({:.5f}-0.5)*(ih-ih/zoom)".format(cy)
    return "zoompan=z='{}':x='{}':y='{}':d=1:s={}x{}:fps={}".format(z_expr, x_expr, y_expr, width, height, fps)

def build_commands(plan, ffmpeg, out_dir):
    src = Path(plan["source_file"]).expanduser().resolve()
    out = plan["output"]
    width, height, fps = out["width"], out["height"], out["fps"]
    codec = out.get("video_codec", "libx264")
    commands = []
    for shot in plan["shots"]:
        # Quantize every boundary against the global timeline, not each shot duration.
        # This prevents independent per-shot rounding from accumulating frame drift.
        start, end = float(shot["start_sec"]), float(shot["end_sec"])
        start_frame = round(start * fps)
        end_frame = round(end * fps)
        frame_count = max(1, end_frame - start_frame)
        aligned_start = start_frame / fps
        aligned_duration = frame_count / fps
        dest = out_dir / (shot["id"] + ".mp4")
        vf = ffmpeg_filter(shot, width, height, fps, frame_count)
        cmd = [ffmpeg, "-hide_banner", "-y", "-ss", "{:.9f}".format(aligned_start), "-i", str(src),
               "-an", "-vf", vf, "-frames:v", str(frame_count),
               "-c:v", codec]
        if codec == "libx264":
            cmd += ["-preset", "medium", "-crf", "18"]
        elif codec == "h264_videotoolbox":
            cmd += ["-q:v", "65"]
        cmd += ["-pix_fmt", "yuv420p", "-r", str(fps), "-movflags", "+faststart", str(dest)]
        commands.append({"shot_id": shot["id"], "source_start_frame": start_frame,
                         "source_end_frame_exclusive": end_frame, "frame_count": frame_count,
                         "duration_sec": round(aligned_duration, 9),
                         "requested_start_sec": start, "requested_end_sec": end,
                         "output": str(dest), "command": cmd})
    return commands

def build_report(plan, commands, ffmpeg, rendered=False):
    width, height, fps = plan["output"]["width"], plan["output"]["height"], plan["output"]["fps"]
    expected_total_frames = max(round(float(s["end_sec"]) * fps) for s in plan["shots"])
    return {"status": "rendered" if rendered else "plan_ready", "ffmpeg": ffmpeg,
            "source_file": str(Path(plan["source_file"]).expanduser().resolve()),
            "width": width, "height": height, "fps": fps,
            "expected_total_frames": expected_total_frames,
            "sum_of_shot_frames": sum(x["frame_count"] for x in commands),
            "frame_alignment": "global_boundaries",
            "shots": commands, "rendered": bool(rendered)}

def main():
    ap = argparse.ArgumentParser(description="Compile or render executable per-shot digital camera moves")
    ap.add_argument("plan", nargs="?")
    ap.add_argument("--ffmpeg", default=shutil.which("ffmpeg"))
    ap.add_argument("--ffprobe", default=shutil.which("ffprobe"))
    ap.add_argument("--self-test", action="store_true")
    ap.add_argument("--out-dir", default="camera_shots")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--render", action="store_true")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    if a.self_test:
        sample = {"version":"1.0","source_file":"x.mp4","output":{"width":1080,"height":1920,"fps":30},
                  "shots":[{"id":"a","start_sec":0,"end_sec":2,"framing":"medium","center_x":0.5,"center_y":0.5,"zoom_start":1.0,"zoom_end":1.1,"motion":"push_in"}]}
        bad = dict(sample); bad["shots"] = [dict(sample["shots"][0], center_x=2)]
        frame_sample = dict(sample)
        frame_sample["shots"] = [
            {"id":"a","start_sec":0,"end_sec":1.01,"framing":"medium","center_x":0.5,"center_y":0.5,"zoom_start":1.0,"zoom_end":1.1,"motion":"push_in"},
            {"id":"b","start_sec":1.01,"end_sec":2.02,"framing":"medium","center_x":0.5,"center_y":0.5,"zoom_start":1.1,"zoom_end":1.0,"motion":"pull_out"}]
        frame_commands = build_commands(frame_sample, "ffmpeg", Path("/tmp/camera-selftest"))
        frame_report = build_report(frame_sample, frame_commands, "ffmpeg")
        frame_ok = ([x["frame_count"] for x in frame_commands] == [30, 31]
                    and frame_report["fps"] == 30
                    and frame_report["expected_total_frames"] == 61
                    and frame_report["sum_of_shot_frames"] == 61)
        ok = not validate(sample) and bool(validate(bad)) and frame_ok
        print(json.dumps({"status":"pass" if ok else "fail",
                          "message":"camera plan validation, global frame alignment and report generation",
                          "frame_test":frame_report if not frame_ok else "pass"},ensure_ascii=False))
        return 0 if ok else 1
    try:
        plan = json.loads(Path(a.plan).read_text(encoding="utf-8"))
    except Exception as exc:
        print(json.dumps({"status": "fail", "errors": [str(exc)]}, ensure_ascii=False))
        return 2
    errors = validate(plan)
    if errors:
        print(json.dumps({"status": "fail", "errors": errors}, ensure_ascii=False, indent=2))
        return 1
    if not a.ffmpeg:
        print(json.dumps({"status": "blocked", "errors": ["ffmpeg not found; pass --ffmpeg with an absolute path"]}, ensure_ascii=False))
        return 2
    out_dir = Path(a.out_dir).expanduser().resolve()
    commands = build_commands(plan, a.ffmpeg, out_dir)
    if a.render:
        if codec := plan["output"].get("video_codec", "libx264"):
            enc = subprocess.run([a.ffmpeg, "-hide_banner", "-encoders"], capture_output=True, text=True)
            if enc.returncode != 0 or codec not in enc.stdout:
                print(json.dumps({"status":"blocked","errors":["requested encoder not available: "+codec]},ensure_ascii=False))
                return 2
        source = Path(plan["source_file"]).expanduser()
        if not source.is_file():
            print(json.dumps({"status": "fail", "errors": ["source file not found: " + str(source)]}, ensure_ascii=False))
            return 2
        if not a.ffprobe:
            print(json.dumps({"status":"blocked","errors":["ffprobe not found; pass --ffprobe with an absolute path"]},ensure_ascii=False))
            return 2
        out_dir.mkdir(parents=True, exist_ok=True)
        for item in commands:
            proc = subprocess.run(item["command"], capture_output=True, text=True)
            if proc.returncode:
                print(json.dumps({"status": "fail", "shot_id": item["shot_id"], "stderr": proc.stderr[-2000:]}, ensure_ascii=False))
                return 1
            probe = subprocess.run([a.ffprobe,"-v","error","-count_frames","-show_streams","-show_format","-of","json",item["output"]],capture_output=True,text=True)
            if probe.returncode:
                print(json.dumps({"status":"fail","shot_id":item["shot_id"],"stderr":probe.stderr[-1000:]},ensure_ascii=False))
                return 1
            media = json.loads(probe.stdout)
            video = next((x for x in media.get("streams",[]) if x.get("codec_type")=="video"),None)
            duration = float(media.get("format",{}).get("duration",0))
            expected = item["duration_sec"]
            actual_frames = int(video.get("nb_read_frames", -1)) if video else -1
            actual_fps = video.get("r_frame_rate") if video else None
            if (not video or video.get("width") != width or video.get("height") != height
                    or actual_frames != item["frame_count"]
                    or abs(duration-expected)>(1.0/fps + 0.005)):
                print(json.dumps({"status":"fail","shot_id":item["shot_id"],
                                  "expected_frames":item["frame_count"],"actual_frames":actual_frames,
                                  "actual_fps":actual_fps,"actual_duration":duration,
                                  "errors":["rendered dimensions/frame-count/duration mismatch"]},ensure_ascii=False))
                return 1
    width, height, fps = plan["output"]["width"], plan["output"]["height"], plan["output"]["fps"]
    payload = build_report(plan, commands, a.ffmpeg, rendered=a.render)
    if a.render:
        missing = [item["output"] for item in commands if not Path(item["output"]).is_file() or Path(item["output"]).stat().st_size == 0]
        if missing:
            payload["status"] = "fail"
            payload["errors"] = ["render output missing or empty: " + p for p in missing]
            print(json.dumps(payload, ensure_ascii=False, indent=2))
            return 1
        report_path = out_dir / "camera-execution-report.json"
        report_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        payload["report"] = str(report_path)
    print(json.dumps(payload, ensure_ascii=False, indent=2) if a.json or a.dry_run or a.render else "Camera execution plan ready: {} shots".format(len(commands)))
    return 0

if __name__ == "__main__":
    sys.exit(main())
