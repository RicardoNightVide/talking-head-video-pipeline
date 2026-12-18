#!/usr/bin/env python3
"""Sample a talking-head video and create conservative protected subject regions.

Optional dependency: opencv-python-headless. No cloud API or model download is used.
If face detection is weak or absent, confidence remains low so overlays can be
rejected by validate_shot_plan.py instead of guessing where the presenter is.
"""
from __future__ import annotations
import argparse, json, os, sys
from pathlib import Path

def clamp(v):
    return max(0.0, min(1.0, float(v)))

def face_to_body(face, width, height):
    x, y, w, h = face
    cx = x + w / 2
    # Conservative head/shoulder envelope, deliberately larger than the face.
    bw = min(width * .78, w * 3.8)
    bh = min(height * .92, h * 6.0)
    left = max(0.0, cx - bw / 2)
    top = max(0.0, y - h * .45)
    right = min(width, cx + bw / 2)
    bottom = min(height, top + bh)
    return (left / width, top / height, (right-left) / width, (bottom-top) / height)

def union(boxes):
    if not boxes:
        return None
    x = min(b[0] for b in boxes)
    y = min(b[1] for b in boxes)
    r = max(b[0] + b[2] for b in boxes)
    bot = max(b[1] + b[3] for b in boxes)
    return {"x": round(x, 4), "y": round(y, 4), "w": round(r-x, 4), "h": round(bot-y, 4)}

def analyze(video: Path, interval: float, window: float, min_face_ratio: float, cascade_override: Path | None = None):
    video = video.expanduser().resolve()
    try:
        import cv2
    except ImportError as exc:
        raise RuntimeError("OpenCV missing. Install optional dependency: python3 -m pip install opencv-python-headless") from exc

    cap = cv2.VideoCapture(str(video))
    if not cap.isOpened():
        raise RuntimeError(f"cannot open video: {video}")
    fps = cap.get(cv2.CAP_PROP_FPS) or 0.0
    frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
    width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH) or 0)
    height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT) or 0)
    if fps <= 0 or frames <= 0 or width <= 0 or height <= 0:
        cap.release()
        raise RuntimeError("video metadata is incomplete")
    duration = frames / fps

    cascade_path = cascade_override or (Path(os.environ["V6_HAAR_CASCADE"]) if os.environ.get("V6_HAAR_CASCADE") else Path(cv2.data.haarcascades) / "haarcascade_frontalface_alt2.xml")
    if not cascade_path.is_file():
        cap.release()
        raise RuntimeError(f"face detector data file missing: {cascade_path}")
    cascade = cv2.CascadeClassifier(str(cascade_path))
    if cascade.empty():
        cap.release()
        raise RuntimeError(f"face detector unavailable: {cascade_path}")

    samples = []
    sample_every = max(1, int(round(fps * interval)))
    frame_index = 0
    while True:
        ok, frame = cap.read()
        if not ok:
            break
        if frame_index % sample_every == 0:
            t = frame_index / fps
            scale = min(1.0, 900 / max(width, height))
            resized = cv2.resize(frame, None, fx=scale, fy=scale) if scale < 1 else frame
            gray = cv2.cvtColor(resized, cv2.COLOR_BGR2GRAY)
            gray = cv2.equalizeHist(gray)
            min_size = max(24, int(min(resized.shape[:2]) * min_face_ratio))
            detected = cascade.detectMultiScale(gray, scaleFactor=1.08, minNeighbors=5, minSize=(min_size, min_size))
            boxes = []
            inv = 1.0 / scale
            for x, y, w, h in detected:
                boxes.append(face_to_body((x*inv, y*inv, w*inv, h*inv), width, height))
            samples.append({"time": round(t, 3), "boxes": boxes, "face_count": len(detected)})
        frame_index += 1
    cap.release()
    if not samples:
        raise RuntimeError("no frames could be sampled")

    # Emit time-local regions rather than one huge union across the whole film.
    # This lets a director place a panel safely when the speaker shifts position.
    regions = []
    window_start = 0.0
    while window_start < duration:
        window_end = min(duration, window_start + window)
        group = [s for s in samples if window_start <= s["time"] < window_end]
        if not group:
            window_start = window_end
            continue
        hits = sum(bool(s["boxes"]) for s in group)
        detected_ratio = hits / len(group)
        people_max = max((s["face_count"] for s in group), default=0)
        conf = min(1.0, detected_ratio * .85 + (.15 if hits >= 3 else 0.0))
        box = union([b for sample in group for b in sample["boxes"]])
        if box:
            pad_x, pad_y = .025, .035
            x, y, bw, bh = box["x"], box["y"], box["w"], box["h"]
            left, top = clamp(x-pad_x), clamp(y-pad_y)
            right, bottom = clamp(x+bw+pad_x), clamp(y+bh+pad_y)
            regions.append({"start_sec": round(window_start,3), "end_sec": round(window_end,3), "box": {"x": round(left,4), "y": round(top,4), "w": round(right-left,4), "h": round(bottom-top,4)}, "confidence": round(conf,3), "detected_sample_ratio": round(detected_ratio,3), "max_faces": people_max})
        window_start = window_end
    low_conf = any(r["confidence"] < .65 or r["max_faces"] > 1 for r in regions)
    return {
        "version": 1, "source_file": str(video.resolve()),
        "duration_sec": round(duration, 3), "canvas": [width, height],
        "sampling_interval_sec": interval, "analysis_window_sec": window,
        "samples": samples, "subject_regions": regions,
        "overlay_policy": "allowed only in a time window with confidence >= 0.65, a single clear presenter, and no overlap with protected subject/caption boxes" if regions and not low_conf else "fail-closed: uncertain or multi-person windows must not receive overlays; use clean speaker or opaque full-screen cover",
        "review_required": low_conf or not regions,
    }

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("video", type=Path)
    ap.add_argument("--interval", type=float, default=.5)
    ap.add_argument("--window", type=float, default=3.0, help="time-window size for local subject envelopes")
    ap.add_argument("--min-face-ratio", type=float, default=.035)
    ap.add_argument("--cascade", type=Path, help="optional explicit Haar cascade XML path")
    ap.add_argument("--out", type=Path)
    args=ap.parse_args()
    if args.interval < .2 or args.interval > 3:
        ap.error("--interval must be between 0.2 and 3 seconds")
    if args.window < 1 or args.window > 10:
        ap.error("--window must be between 1 and 10 seconds")
    try:
        result=analyze(args.video, args.interval, args.window, args.min_face_ratio, args.cascade)
        result["status"]="pass"
    except Exception as exc:
        failure={"status":"fail","stage":"subject_analysis","error":str(exc),"source_file":str(args.video.expanduser().resolve())}
        out=json.dumps(failure,ensure_ascii=False,indent=2)
        if args.out:
            args.out.parent.mkdir(parents=True,exist_ok=True)
            args.out.write_text(out,encoding="utf-8")
        print(out)
        return 2
    out=json.dumps(result,ensure_ascii=False,indent=2)
    if args.out:
        args.out.parent.mkdir(parents=True,exist_ok=True)
        args.out.write_text(out,encoding="utf-8")
    print(out)
    return 0

if __name__ == "__main__":
    sys.exit(main())
