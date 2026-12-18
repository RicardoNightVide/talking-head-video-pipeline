#!/usr/bin/env python3
"""Strict, fail-closed validator for a presenter-first visual edit plan."""
from __future__ import annotations
import argparse, json, sys
from pathlib import Path

TREATMENTS = {"speaker", "overlay", "split", "pip", "cover", "cutaway"}
CAMERA = {"locked", "push_in", "pull_out", "pan_x", "pan_y", "reframe_cut"}
VISUALS = {"none", "callout", "diagram", "scientific_illustration", "paper_cut", "chart", "timeline", "comparison", "real_broll", "generated_video", "screenshot"}
BEATS = {"hook", "claim", "proof", "explain", "example", "payoff", "cta", "transition"}
EPS = 1e-6


def valid_box(box):
    if not isinstance(box, dict) or not all(isinstance(box.get(k), (int, float)) and not isinstance(box.get(k), bool) for k in ("x", "y", "w", "h")):
        return False
    x, y, w, h = (float(box[k]) for k in ("x", "y", "w", "h"))
    return 0 <= x <= 1 and 0 <= y <= 1 and 0 < w <= 1 and 0 < h <= 1 and x + w <= 1.0001 and y + h <= 1.0001


def area(box):
    return max(0.0, box["w"]) * max(0.0, box["h"])


def intersection(a, b):
    x1, y1 = max(a["x"], b["x"]), max(a["y"], b["y"])
    x2, y2 = min(a["x"] + a["w"], b["x"] + b["w"]), min(a["y"] + a["h"], b["y"] + b["h"])
    return max(0.0, x2 - x1) * max(0.0, y2 - y1)


def overlap_ratio(a, b):
    denom = min(area(a), area(b))
    return intersection(a, b) / denom if denom else 0.0


def fail(errors, msg):
    errors.append(msg)


def active_regions(regions, start, end):
    return [r for r in regions if max(start, r.get("start_sec", 0)) < min(end, r.get("end_sec", 0))]


def camera_view(point):
    scale = float(point["scale"])
    return {
        "x": max(0.0, float(point["cx"]) - 0.5 / scale),
        "y": max(0.0, float(point["cy"]) - 0.5 / scale),
        "w": min(1.0, 1.0 / scale),
        "h": min(1.0, 1.0 / scale),
    }


def crop_window_fits(point, margin=0.002):
    """Return False when the requested focal point would clamp at a source edge."""
    scale = float(point["scale"])
    if scale <= 1.001:
        return True  # full-frame source has no crop window to clamp
    half = 0.5 / scale
    cx, cy = float(point["cx"]), float(point["cy"])
    return (
        cx - half >= -margin and cx + half <= 1.0 + margin and
        cy - half >= -margin and cy + half <= 1.0 + margin
    )


def subject_fits_crop(region, point, margin=0.005):
    view = camera_view(point)
    b = region["box"]
    return (
        b["x"] >= view["x"] - margin and b["y"] >= view["y"] - margin and
        b["x"] + b["w"] <= view["x"] + view["w"] + margin and
        b["y"] + b["h"] <= view["y"] + view["h"] + margin
    )


def validate(plan):
    errors, warnings = [], []
    if not isinstance(plan, dict):
        return ["root must be an object"], warnings
    if plan.get("version") != "6.0.0":
        fail(errors, "version must be 6.0.0")
    project = plan.get("project")
    if not isinstance(project, dict):
        return ["project must be an object"], warnings
    duration = project.get("duration_sec")
    if not isinstance(duration, (int, float)) or isinstance(duration, bool) or duration <= 0:
        fail(errors, "project.duration_sec must be a positive number")
        duration = 0
    canvas = project.get("canvas")
    if not (isinstance(canvas, list) and len(canvas) == 2 and all(isinstance(x, int) and x > 0 for x in canvas)):
        fail(errors, "project.canvas must be [positive_width, positive_height]")
    cap = project.get("caption_safe_zone")
    if not valid_box(cap):
        fail(errors, "project.caption_safe_zone must be a normalized box inside 0..1")
        cap = {"x": 0, "y": .80, "w": 1, "h": .20}
    regions = project.get("subject_regions")
    if not isinstance(regions, list):
        fail(errors, "project.subject_regions must be an array (empty only when no person is visible)")
        regions = []
    for i, reg in enumerate(regions):
        if not isinstance(reg, dict):
            fail(errors, f"subject_regions[{i}] must be an object")
            continue
        if not valid_box(reg.get("box")):
            fail(errors, f"subject_regions[{i}].box must be a normalized box")
        if not (isinstance(reg.get("start_sec"), (int, float)) and isinstance(reg.get("end_sec"), (int, float)) and reg["start_sec"] < reg["end_sec"]):
            fail(errors, f"subject_regions[{i}] has invalid time range")
        if not (isinstance(reg.get("confidence"), (int, float)) and 0 <= reg["confidence"] <= 1):
            fail(errors, f"subject_regions[{i}].confidence must be 0..1")
    max_zoom = project.get("max_zoom", 1.15)
    if not isinstance(max_zoom, (int, float)) or max_zoom < 1 or max_zoom > 1.25:
        fail(errors, "project.max_zoom must be between 1.0 and 1.25")
        max_zoom = 1.15

    shots = plan.get("shots")
    if not isinstance(shots, list) or not shots:
        return errors + ["shots must be a non-empty array"], warnings

    seen, last_start, last_end = set(), -1.0, 0.0
    visible_duration, camera_events = 0.0, 0
    cover_total, cutaway_total = 0.0, 0.0
    has_cover = False
    for i, shot in enumerate(shots):
        p = f"shots[{i}]"
        if not isinstance(shot, dict):
            fail(errors, f"{p} must be an object")
            continue
        required = ("id", "start_sec", "end_sec", "beat", "treatment", "spoken_anchor", "takeaway", "visual_reason", "speaker_visible", "camera", "visual", "overlays")
        for k in required:
            if k not in shot:
                fail(errors, f"{p}.{k} is required")
        sid = shot.get("id")
        if not isinstance(sid, str) or not sid:
            fail(errors, f"{p}.id must be a non-empty string")
        elif sid in seen:
            fail(errors, f"duplicate shot id: {sid}")
        else:
            seen.add(sid)
        start, end = shot.get("start_sec"), shot.get("end_sec")
        if not (isinstance(start, (int, float)) and isinstance(end, (int, float)) and not isinstance(start, bool) and not isinstance(end, bool) and start >= 0 and end > start):
            fail(errors, f"{p} has invalid start_sec/end_sec")
            continue
        if duration and end > duration + .05:
            fail(errors, f"{p} exceeds project duration")
        if i and start < last_start - EPS:
            fail(errors, f"{p} is not sorted by start_sec")
        if i and start < last_end - .02:
            fail(errors, f"{p} overlaps previous shot; use one continuous timeline")
        if i and start > last_end + .08:
            fail(errors, f"{p} leaves an unexplained timeline gap ({start-last_end:.3f}s)")
        last_start, last_end = start, end
        dur = end - start

        treatment = shot.get("treatment")
        if treatment not in TREATMENTS:
            fail(errors, f"{p}.treatment must be one of {sorted(TREATMENTS)}")
        if shot.get("beat") not in BEATS:
            fail(errors, f"{p}.beat is invalid")
        for k in ("spoken_anchor", "takeaway"):
            if not isinstance(shot.get(k), str) or len(shot[k].strip()) < 2:
                fail(errors, f"{p}.{k} must be meaningful text")
        reason = shot.get("visual_reason", "")
        if treatment != "speaker" and (not isinstance(reason, str) or len(reason.strip()) < 12):
            fail(errors, f"{p}: non-speaker treatment needs a specific visual_reason (>=12 chars)")

        speaker_visible = shot.get("speaker_visible")
        if not isinstance(speaker_visible, bool):
            fail(errors, f"{p}.speaker_visible must be boolean")
        elif speaker_visible:
            visible_duration += dur
        if treatment in {"speaker", "overlay", "split", "pip"} and speaker_visible is not True:
            fail(errors, f"{p}: {treatment} requires speaker_visible=true")
        if treatment in {"cover", "cutaway"} and speaker_visible is not False:
            fail(errors, f"{p}: {treatment} must set speaker_visible=false")

        camera = shot.get("camera")
        if not isinstance(camera, dict):
            fail(errors, f"{p}.camera must be an object")
            camera = {}
        move = camera.get("movement")
        if move not in CAMERA:
            fail(errors, f"{p}.camera.movement must be one of {sorted(CAMERA)}")
        fr, to = camera.get("from"), camera.get("to")
        point_ok = lambda q: isinstance(q, dict) and all(isinstance(q.get(k), (int, float)) and not isinstance(q.get(k), bool) for k in ("scale", "cx", "cy")) and 1 <= q["scale"] <= 1.25 and 0 <= q["cx"] <= 1 and 0 <= q["cy"] <= 1
        if not point_ok(fr) or not point_ok(to):
            fail(errors, f"{p}.camera.from/to must contain scale 1..1.25 and normalized cx/cy")
        else:
            if max(fr["scale"], to["scale"]) > max_zoom + EPS:
                fail(errors, f"{p}: zoom {max(fr['scale'], to['scale']):.3f} exceeds project.max_zoom {max_zoom:.3f}")
            if not crop_window_fits(fr) or not crop_window_fits(to):
                fail(errors, f"{p}: camera focal point pushes crop outside source bounds and would clamp")
            scale_delta = to["scale"] - fr["scale"]
            dx, dy = to["cx"] - fr["cx"], to["cy"] - fr["cy"]
            if move == "push_in" and scale_delta < .02:
                fail(errors, f"{p}: push_in must increase scale by >=0.02")
            if move == "pull_out" and scale_delta > -.02:
                fail(errors, f"{p}: pull_out must decrease scale by >=0.02")
            if move == "pan_x":
                if abs(dx) < .03:
                    fail(errors, f"{p}: pan_x must shift crop center by >=0.03")
                if min(fr["scale"], to["scale"]) < 1.04:
                    fail(errors, f"{p}: pan_x needs scale >=1.04; at 1.0x the full-frame crop cannot move")
                if abs(scale_delta) > .005:
                    fail(errors, f"{p}: pan_x should keep scale constant; use push_in/pull_out for zoom")
            if move == "pan_y":
                if abs(dy) < .03:
                    fail(errors, f"{p}: pan_y must shift crop center by >=0.03")
                if min(fr["scale"], to["scale"]) < 1.04:
                    fail(errors, f"{p}: pan_y needs scale >=1.04; at 1.0x the full-frame crop cannot move")
                if abs(scale_delta) > .005:
                    fail(errors, f"{p}: pan_y should keep scale constant; use push_in/pull_out for zoom")
            if move == "reframe_cut" and abs(scale_delta) + abs(dx) + abs(dy) < .04:
                fail(errors, f"{p}: reframe_cut must create a visible framing change")
            if move == "locked" and abs(scale_delta) + abs(dx) + abs(dy) > .002:
                fail(errors, f"{p}: locked movement must have identical from/to values")
            if move not in {"locked", "reframe_cut"} and abs(scale_delta) + abs(dx) + abs(dy) > .02:
                camera_events += 1
            elif move == "reframe_cut":
                camera_events += 1
            if treatment in {"cover", "cutaway"} and move != "locked":
                fail(errors, f"{p}: camera movement on a full-frame cover/cutaway is meaningless; use locked")
            if speaker_visible and move in {"pan_x", "pan_y", "reframe_cut", "push_in", "pull_out"}:
                active = active_regions(regions, start, end)
                reliable = [r for r in active if isinstance(r.get("confidence"), (int, float)) and r["confidence"] >= .65 and valid_box(r.get("box"))]
                if not reliable:
                    fail(errors, f"{p}: camera reframing requires a reliable subject region (confidence >=0.65)")
                else:
                    for region in reliable:
                        if not subject_fits_crop(region, fr) or not subject_fits_crop(region, to):
                            fail(errors, f"{p}: camera crop would cut off protected presenter region; reduce zoom or adjust focal point")

        visual = shot.get("visual")
        if not isinstance(visual, dict):
            fail(errors, f"{p}.visual must be an object")
            visual = {}
        kind, opacity = visual.get("kind"), visual.get("opacity")
        if kind not in VISUALS:
            fail(errors, f"{p}.visual.kind is invalid")
        if not isinstance(visual.get("purpose"), str):
            fail(errors, f"{p}.visual.purpose must be a string")
        source = visual.get("source")
        if source not in {"none", "user", "local", "search", "generated", "vector"}:
            fail(errors, f"{p}.visual.source is invalid")
        if kind == "real_broll" and source not in {"user", "local", "search"}:
            fail(errors, f"{p}: real_broll source must be user, local or search")
        if kind == "generated_video" and source != "generated":
            fail(errors, f"{p}: generated_video must declare source=generated")
        if source == "search" and not visual.get("source_uri"):
            fail(errors, f"{p}: searched assets must include source_uri/provenance")
        if not isinstance(opacity, (int, float)) or isinstance(opacity, bool) or not 0 <= opacity <= 1:
            fail(errors, f"{p}.visual.opacity must be 0..1")
        if treatment == "speaker":
            if kind != "none" or shot.get("overlays"):
                fail(errors, f"{p}: speaker treatment must not carry B-roll/graphics; use overlay for a purposeful element")
        if treatment in {"overlay", "split", "pip"}:
            if not visual.get("asset_ref"):
                fail(errors, f"{p}: {treatment} requires a visual.asset_ref")
            items = shot.get("overlays")
            if not isinstance(items, list):
                fail(errors, f"{p}.overlays must be an array")
                items = []
            if treatment in {"overlay", "split", "pip"} and not items:
                fail(errors, f"{p}: {treatment} must define positioned layout boxes")
            if len(items) > 2:
                fail(errors, f"{p}: max 2 positioned elements; stacked card piles are forbidden")
            hero = [x for x in items if isinstance(x, dict) and x.get("role") == "hero"]
            if items and len(hero) != 1:
                fail(errors, f"{p}: {treatment} requires exactly one hero element")
            for j, item in enumerate(items):
                box = item.get("box") if isinstance(item, dict) else None
                if not valid_box(box):
                    fail(errors, f"{p}.overlays[{j}].box must be a normalized box")
                    continue
                if overlap_ratio(box, cap) > .01:
                    fail(errors, f"{p}.overlays[{j}] overlaps caption safe zone")
                if treatment in {"overlay", "split"}:
                    active = active_regions(regions, start, end)
                    if not active:
                        fail(errors, f"{p}: no subject-safe region; {treatment} is forbidden without reliable person detection")
                    for reg in active:
                        if reg.get("confidence", 0) < .65 or reg.get("max_faces", 1) > 1:
                            fail(errors, f"{p}: subject detection is uncertain or multi-person; use speaker/cover")
                        elif valid_box(reg.get("box")) and overlap_ratio(box, reg["box"]) > .01:
                            fail(errors, f"{p}.overlays[{j}] overlaps protected subject region; it would cover the presenter")
            if treatment == "overlay":
                if kind in {"none", "real_broll", "generated_video"}:
                    fail(errors, f"{p}: overlay is for a callout/graphic, never floating B-roll video")
                if visual.get("full_frame") is True:
                    fail(errors, f"{p}: overlay cannot be full-frame")
            if treatment == "split" and visual.get("full_frame") is not False:
                fail(errors, f"{p}: split requires separate non-overlapping panels, not a full-frame overlay")
            if treatment == "pip":
                if visual.get("full_frame") is not True or kind in {"none", "callout"}:
                    fail(errors, f"{p}: pip needs a full-frame main visual beneath a visible presenter bubble")
                for item in items:
                    b = item.get("box", {}) if isinstance(item, dict) else {}
                    if valid_box(b) and not (0.16 <= b["w"] <= .42 and 0.10 <= b["h"] <= .28):
                        fail(errors, f"{p}: pip speaker bubble must occupy a compact 16–42% × 10–28% of the canvas")
        elif treatment == "cover":
            has_cover = True
            cover_total += dur
            if visual.get("full_frame") is not True:
                fail(errors, f"{p}: cover must be full_frame=true")
            if not isinstance(opacity, (int, float)) or opacity < .98:
                fail(errors, f"{p}: cover background must be opaque (opacity >=0.98); translucent cards are not cover")
            if kind not in {"diagram", "scientific_illustration", "paper_cut", "chart", "timeline", "comparison", "screenshot"}:
                fail(errors, f"{p}: cover needs a knowledge-visual kind (diagram/illustration/paper_cut/chart/...)")
            if not visual.get("asset_ref"):
                fail(errors, f"{p}: cover requires a real composition or asset_ref")
            if visual.get("factual_status") == "needs_verification":
                fail(errors, f"{p}: unverified factual content cannot be presented as scientific explanation")
            if dur > 14.0:
                fail(errors, f"{p}: one cover shot may not exceed 14 seconds; split into understandable chapters")
            if dur > 9.0:
                warnings.append(f"{p}: cover lasts {dur:.1f}s; ensure there is progressive visual development")
            if kind == "paper_cut" and (visual.get("layer_count", 0) < 3 or visual.get("motion_beats", 0) < 2):
                fail(errors, f"{p}: paper_cut requires >=3 independently moving layers and >=2 meaningful motion beats")
            if kind == "scientific_illustration" and visual.get("factual_status") != "illustrative":
                fail(errors, f"{p}: constructed scientific illustration must be labeled illustrative")
            if not shot.get("return_to_speaker"):
                fail(errors, f"{p}: cover must declare return_to_speaker=true")
            if shot.get("overlays"):
                fail(errors, f"{p}: cover is a single full-screen scene; do not pile floating overlays on it")
        elif treatment == "cutaway":
            cutaway_total += dur
            if visual.get("full_frame") is not True:
                fail(errors, f"{p}: cutaway must be a full-frame insert, not a floating card")
            if not isinstance(opacity, (int, float)) or opacity < .98:
                fail(errors, f"{p}: cutaway must fully replace the A-roll background")
            if kind not in {"real_broll", "generated_video", "screenshot", "scientific_illustration"}:
                fail(errors, f"{p}: cutaway needs real B-roll, generated scene, screenshot or illustration")
            if not visual.get("asset_ref"):
                fail(errors, f"{p}: cutaway requires asset_ref")
            if len(reason.strip()) < 12:
                fail(errors, f"{p}: cutaway needs a specific reason tied to the spoken scene")
            if not shot.get("return_to_speaker"):
                fail(errors, f"{p}: cutaway must declare return_to_speaker=true")
            if dur > 8.0:
                fail(errors, f"{p}: a B-roll cutaway may not exceed 8 seconds without a chapter/return")
            if shot.get("overlays"):
                fail(errors, f"{p}: cutaway must not contain floating overlay cards")
        if kind in {"real_broll", "generated_video", "scientific_illustration", "paper_cut", "diagram", "chart", "timeline", "comparison", "screenshot"} and treatment != "speaker":
            if len(str(visual.get("purpose", "")).strip()) < 8:
                fail(errors, f"{p}: visual purpose is too vague; describe what the viewer learns")
        if treatment in {"cover", "cutaway"}:
            if i + 1 >= len(shots):
                fail(errors, f"{p}: full-frame takeover cannot be the final shot; it must return to speaker")
            elif shots[i + 1].get("treatment") != "speaker":
                fail(errors, f"{p}: full-frame takeover must return directly to speaker in the next shot")

    if shots:
        if abs(float(shots[0].get("start_sec", -1)) - 0) > .05:
            fail(errors, "first shot must start at 0")
        if abs(last_end - duration) > .12:
            fail(errors, f"last shot ends at {last_end:.3f}s but project duration is {duration:.3f}s")
    visibility = visible_duration / duration if duration else 0
    target = project.get("speaker_visibility_target", .70)
    if visibility < target:
        warnings.append(f"speaker visibility {visibility:.1%} is below target {target:.1%}")
    if visibility < .50:
        fail(errors, f"speaker is visible only {visibility:.1%}; this is no longer a presenter-first video")
    if camera_events < 2:
        warnings.append(f"only {camera_events} explicit camera events; expected purposeful push/pull/pan/reframe in a talking-head edit")
    if has_cover and not any(s.get("treatment") == "speaker" and s.get("start_sec", 0) > 0 for s in shots):
        fail(errors, "full-screen knowledge covers must be followed by a presenter return")
    if cutaway_total > duration * .20:
        warnings.append(f"B-roll cutaways occupy {cutaway_total / duration:.1%}; check that the speaker remains the visual anchor")
    return errors, warnings


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("plan", type=Path)
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()
    try:
        plan = json.loads(args.plan.read_text(encoding="utf-8"))
    except Exception as exc:
        out = {"status": "fail", "errors": [f"cannot read JSON: {exc}"], "warnings": []}
        print(json.dumps(out, ensure_ascii=False, indent=2))
        return 2
    errors, warnings = validate(plan)
    out = {"status": "fail" if errors else "pass", "errors": errors, "warnings": warnings}
    print(json.dumps(out, ensure_ascii=False, indent=2) if args.json else ("PASS" if not errors else "FAIL") + "\n" + "\n".join(errors + warnings))
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
