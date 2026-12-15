#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Validate V5 shot plans and quantize all boundaries on one global frame grid."""
import argparse
import json
import math
from pathlib import Path

VISUALS = {"presenter", "presenter_overlay", "image_broll", "screen_evidence", "infographic", "full_frame_graphic"}
MOTIONS = {"locked", "push_in", "pull_out"}
TRANSITIONS = {"hard_cut", "match_object", "graphic_reveal", "return_to_presenter", "cut_on_action", "dissolve"}
REQUIRED = ("id", "start_sec", "end_sec", "spoken_anchor", "purpose", "visual_type",
            "presenter_state", "camera_motion", "zoom_start", "zoom_end",
            "center_x", "center_y", "transition", "asset_paths", "continuity_from")

def quantize(plan):
    fps = plan["output"]["fps"]
    shots = []
    previous_end = 0
    for s in plan["shots"]:
        start = round(float(s["start_sec"]) * fps)
        end = round(float(s["end_sec"]) * fps)
        shots.append({**s, "start_frame": start, "end_frame_exclusive": end,
                      "frame_count": end - start, "duration_frames": (end-start)})
        previous_end = end
    return {"version": "5.0", "fps": fps, "duration_frames": round(plan["duration_sec"] * fps),
            "frame_alignment": "global_boundaries", "shots": shots}

def validate(plan, check_assets=False):
    errors, warnings = [], []
    if not isinstance(plan, dict) or plan.get("version") != "5.0":
        return ["plan version must be 5.0"], warnings
    output = plan.get("output", {})
    for key in ("width", "height", "fps"):
        if not isinstance(output.get(key), int) or output[key] <= 0:
            errors.append("output.%s must be a positive integer" % key)
    duration = plan.get("duration_sec")
    if not isinstance(duration, (int, float)) or not math.isfinite(duration) or duration <= 0:
        errors.append("duration_sec must be positive")
    shots = plan.get("shots")
    if not isinstance(shots, list) or not shots:
        return errors + ["shots must be a non-empty array"], warnings
    if errors:
        return errors, warnings
    fps = output["fps"]
    prev_end = 0
    seen = set()
    full_graphic_frames = 0
    visual_types = set()
    for i, s in enumerate(shots):
        tag = "shots[%d]" % i
        for key in REQUIRED:
            if key not in s:
                errors.append("%s missing %s" % (tag, key))
        if any(key not in s for key in REQUIRED):
            continue
        sid = s["id"]
        if not isinstance(sid, str) or not sid or sid in seen:
            errors.append(tag + " id must be unique and non-empty")
        seen.add(sid)
        a, b = s["start_sec"], s["end_sec"]
        if not isinstance(a, (int, float)) or not isinstance(b, (int, float)) or b <= a or a < 0:
            errors.append(tag + " invalid time range")
            continue
        sf, ef = round(a * fps), round(b * fps)
        if sf != prev_end:
            errors.append("%s timeline gap/overlap: expected start frame %d, got %d" % (tag, prev_end, sf))
        if ef <= sf:
            errors.append(tag + " duration is shorter than one output frame")
        prev_end = ef
        if b > duration + 1.0 / fps:
            errors.append(tag + " exceeds duration_sec")
        if s["visual_type"] not in VISUALS:
            errors.append(tag + " invalid visual_type")
        visual_types.add(s["visual_type"])
        if s["camera_motion"] not in MOTIONS:
            errors.append(tag + " invalid camera_motion")
        z0, z1 = s["zoom_start"], s["zoom_end"]
        if not all(isinstance(z, (int, float)) and 1.0 <= z <= 1.8 for z in (z0, z1)):
            errors.append(tag + " zoom must be between 1.0 and 1.8")
        elif s["camera_motion"] == "locked" and abs(z1-z0) > 0.001:
            errors.append(tag + " locked requires equal zoom values")
        elif s["camera_motion"] == "push_in" and z1 < z0:
            errors.append(tag + " push_in requires zoom_end >= zoom_start")
        elif s["camera_motion"] == "pull_out" and z1 > z0:
            errors.append(tag + " pull_out requires zoom_end <= zoom_start")
        for key in ("center_x", "center_y"):
            if not isinstance(s[key], (int, float)) or not 0 <= s[key] <= 1:
                errors.append(tag + " %s must be 0..1" % key)
        if s["transition"] not in TRANSITIONS:
            errors.append(tag + " invalid transition")
        if not isinstance(s["asset_paths"], list):
            errors.append(tag + " asset_paths must be an array")
        elif check_assets:
            for p in s["asset_paths"]:
                if not Path(p).is_file():
                    errors.append(tag + " asset missing: " + str(p))
        if s["visual_type"] == "full_frame_graphic":
            full_graphic_frames += ef - sf
    expected = round(duration * fps)
    if prev_end != expected:
        errors.append("shots end at frame %d, expected %d" % (prev_end, expected))
    ratio = full_graphic_frames / max(expected, 1)
    if ratio > 0.34:
        warnings.append("full_frame_graphic ratio %.1f%% exceeds the short-form guide of 34%%" % (ratio*100))
    if len(shots) > 9:
        warnings.append("more than 9 shots in a 40-50s clip; check for over-editing")
    if len(visual_types) < 2:
        warnings.append("only one visual family; check whether visual storytelling needs more variety")
    return errors, warnings

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--plan")
    ap.add_argument("--out", default="timeline.json")
    ap.add_argument("--check-assets", action="store_true")
    ap.add_argument("--self-test", action="store_true")
    args = ap.parse_args()
    if args.self_test:
        sample = {"version":"5.0","output":{"width":1080,"height":1920,"fps":30},"duration_sec":2.02,
                  "shots":[{"id":"a","start_sec":0,"end_sec":1.01,"spoken_anchor":"a","purpose":"a","visual_type":"presenter","presenter_state":"full_frame","camera_motion":"locked","zoom_start":1.0,"zoom_end":1.0,"center_x":0.5,"center_y":0.5,"transition":"hard_cut","asset_paths":[],"continuity_from":"opening"},
                           {"id":"b","start_sec":1.01,"end_sec":2.02,"spoken_anchor":"b","purpose":"b","visual_type":"infographic","presenter_state":"voiceover","camera_motion":"locked","zoom_start":1.0,"zoom_end":1.0,"center_x":0.5,"center_y":0.5,"transition":"graphic_reveal","asset_paths":[],"continuity_from":"a"}]}
        e, _ = validate(sample)
        tl = quantize(sample)
        ok = not e and [x["frame_count"] for x in tl["shots"]] == [30,31] and tl["duration_frames"] == 61
        print(json.dumps({"status":"pass" if ok else "fail","errors":e,"frame_alignment":tl["frame_alignment"]},ensure_ascii=False))
        return 0 if ok else 1
    if not args.plan:
        ap.error("--plan is required unless --self-test is used")
    plan = json.loads(Path(args.plan).read_text(encoding="utf-8"))
    errors, warnings = validate(plan, args.check_assets)
    result = {"status":"fail" if errors else "pass_with_warnings" if warnings else "pass",
              "errors":errors,"warnings":warnings}
    if not errors:
        result["timeline"] = quantize(plan)
        Path(args.out).write_text(json.dumps(result["timeline"],ensure_ascii=False,indent=2),encoding="utf-8")
        result["timeline_file"] = str(Path(args.out).resolve())
    print(json.dumps(result,ensure_ascii=False,indent=2))
    return 1 if errors else 0

if __name__ == "__main__":
    raise SystemExit(main())
