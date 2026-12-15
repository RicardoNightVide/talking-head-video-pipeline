#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Validate V5 shot plans and quantize every boundary on one global frame grid."""
import argparse
import json
import math
import re
from pathlib import Path

VISUALS={"presenter","presenter_overlay","image_broll","screen_evidence","infographic","full_frame_graphic"}
MOTIONS={"locked","push_in","pull_out"}
TRANSITIONS={"hard_cut","match_object","graphic_reveal","return_to_presenter","cut_on_action","dissolve"}
CODECS={"libx264","h264_videotoolbox"}
REQUIRED=("id","start_sec","end_sec","spoken_anchor","purpose","visual_type","presenter_state",
          "camera_motion","zoom_start","zoom_end","center_x","center_y","transition",
          "asset_paths","continuity_from")

def is_number(value):
    return isinstance(value,(int,float)) and not isinstance(value,bool) and math.isfinite(value)

def quantize(plan):
    fps=plan["output"]["fps"]
    shots=[]
    for s in plan["shots"]:
        start=round(float(s["start_sec"])*fps)
        end=round(float(s["end_sec"])*fps)
        shots.append({**s,"start_frame":start,"end_frame_exclusive":end,"frame_count":end-start})
    return {"version":"5.0","fps":fps,"duration_frames":round(plan["duration_sec"]*fps),
            "frame_alignment":"global_boundaries","shots":shots}

def validate(plan,check_assets=False):
    errors,warnings=[],[]
    if not isinstance(plan,dict) or plan.get("version")!="5.0":
        return ["plan version must be 5.0"],warnings
    source=plan.get("source_video")
    if not isinstance(source,str) or not source.strip():
        errors.append("source_video must be a non-empty path")
    output=plan.get("output")
    if not isinstance(output,dict):
        return errors+["output must be an object"],warnings
    for key in ("width","height","fps"):
        v=output.get(key)
        if not isinstance(v,int) or isinstance(v,bool) or v<=0:
            errors.append("output.%s must be a positive integer"%key)
    if output.get("video_codec","libx264") not in CODECS:
        errors.append("output.video_codec must be libx264 or h264_videotoolbox")
    duration=plan.get("duration_sec")
    if not is_number(duration) or duration<=0:
        errors.append("duration_sec must be a positive finite number")
    shots=plan.get("shots")
    if not isinstance(shots,list) or not shots:
        return errors+["shots must be a non-empty array"],warnings
    if errors:
        return errors,warnings
    fps=output["fps"]
    expected=round(duration*fps)
    previous_end=0
    seen=set()
    graphic_frames=0
    visual_types=set()
    for i,s in enumerate(shots):
        tag="shots[%d]"%i
        if not isinstance(s,dict):
            errors.append(tag+" must be an object")
            continue
        missing=[k for k in REQUIRED if k not in s]
        if missing:
            errors.append(tag+" missing "+", ".join(missing))
            continue
        sid=s["id"]
        if not isinstance(sid,str) or not re.fullmatch(r"[A-Za-z0-9_-]+",sid) or sid in seen:
            errors.append(tag+" id must be unique and use letters/numbers/_/-")
        seen.add(sid)
        a,b=s["start_sec"],s["end_sec"]
        if not is_number(a) or not is_number(b) or a<0 or b<=a:
            errors.append(tag+" invalid time range")
            continue
        sf,ef=round(a*fps),round(b*fps)
        if sf!=previous_end:
            errors.append("%s timeline gap/overlap: expected start frame %d, got %d"%(tag,previous_end,sf))
        if ef<=sf:
            errors.append(tag+" duration is shorter than one frame")
        if ef>expected:
            errors.append(tag+" exceeds project duration")
        previous_end=ef
        if not isinstance(s["visual_type"],str) or s["visual_type"] not in VISUALS:
            errors.append(tag+" invalid visual_type")
        else:
            visual_types.add(s["visual_type"])
        motion=s["camera_motion"]
        if not isinstance(motion,str) or motion not in MOTIONS:
            errors.append(tag+" invalid camera_motion")
        z0,z1=s["zoom_start"],s["zoom_end"]
        if not is_number(z0) or not is_number(z1) or not (1.0<=z0<=1.8 and 1.0<=z1<=1.8):
            errors.append(tag+" zoom must be finite and between 1.0 and 1.8")
        elif motion=="locked" and abs(z1-z0)>0.001:
            errors.append(tag+" locked requires equal zoom values")
        elif motion=="push_in" and z1<z0:
            errors.append(tag+" push_in requires zoom_end >= zoom_start")
        elif motion=="pull_out" and z1>z0:
            errors.append(tag+" pull_out requires zoom_end <= zoom_start")
        for key in ("center_x","center_y"):
            if not is_number(s[key]) or not 0<=s[key]<=1:
                errors.append(tag+" %s must be a finite number in 0..1"%key)
        if not isinstance(s["transition"],str) or s["transition"] not in TRANSITIONS:
            errors.append(tag+" invalid transition")
        if not isinstance(s["asset_paths"],list) or any(not isinstance(p,str) or not p for p in s["asset_paths"]):
            errors.append(tag+" asset_paths must be an array of non-empty paths")
        elif check_assets:
            for p in s["asset_paths"]:
                if not Path(p).is_file():
                    errors.append(tag+" asset missing: "+p)
        if s["visual_type"]=="full_frame_graphic":
            graphic_frames+=max(0,ef-sf)
    if previous_end!=expected:
        errors.append("shots end at frame %d, expected %d"%(previous_end,expected))
    ratio=graphic_frames/max(expected,1)
    if ratio>0.34:
        warnings.append("full_frame_graphic ratio %.1f%% exceeds the short-form guide of 34%%"%(ratio*100))
    if len(shots)>9:
        warnings.append("more than 9 shots in a 40-50s clip; check for over-editing")
    if len(visual_types)<2:
        warnings.append("only one visual family; check whether visual storytelling needs more variety")
    return errors,warnings

def sample_plan():
    base={"spoken_anchor":"anchor","purpose":"purpose","presenter_state":"full_frame",
          "camera_motion":"locked","zoom_start":1.0,"zoom_end":1.0,"center_x":0.5,"center_y":0.5,
          "transition":"hard_cut","asset_paths":[],"continuity_from":"previous"}
    return {"version":"5.0","source_video":"clean_cut.mp4","output":{"width":1080,"height":1920,"fps":30},
            "duration_sec":2.02,"shots":[
             dict(base,id="a",start_sec=0,end_sec=1.01,visual_type="presenter"),
             dict(base,id="b",start_sec=1.01,end_sec=2.02,visual_type="infographic",presenter_state="voiceover",transition="graphic_reveal")]}

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--plan")
    ap.add_argument("--out",default="timeline.json")
    ap.add_argument("--check-assets",action="store_true")
    ap.add_argument("--self-test",action="store_true")
    a=ap.parse_args()
    if a.self_test:
        p=sample_plan()
        errors,_=validate(p)
        t=quantize(p)
        bad=json.loads(json.dumps(p))
        bad["shots"][1]["start_sec"]=0.98
        bad_errors,_=validate(bad)
        motion=json.loads(json.dumps(p))
        motion["shots"][0]["zoom_end"]=1.1
        motion_errors,_=validate(motion)
        ok=(not errors and [x["frame_count"] for x in t["shots"]]==[30,31]
            and t["duration_frames"]==61 and bool(bad_errors) and bool(motion_errors))
        print(json.dumps({"status":"pass" if ok else "fail","frame_counts":[x["frame_count"] for x in t["shots"]],
                          "global_frames":t["duration_frames"],"gap_negative_test":bool(bad_errors),
                          "motion_negative_test":bool(motion_errors)},ensure_ascii=False))
        return 0 if ok else 1
    if not a.plan:
        ap.error("--plan is required unless --self-test is used")
    plan=json.loads(Path(a.plan).read_text(encoding="utf-8"))
    errors,warnings=validate(plan,a.check_assets)
    result={"status":"fail" if errors else "pass_with_warnings" if warnings else "pass",
            "errors":errors,"warnings":warnings}
    if not errors:
        timeline=quantize(plan)
        Path(a.out).write_text(json.dumps(timeline,ensure_ascii=False,indent=2),encoding="utf-8")
        result["timeline_file"]=str(Path(a.out).resolve())
        result["frame_alignment"]="global_boundaries"
        result["duration_frames"]=timeline["duration_frames"]
    print(json.dumps(result,ensure_ascii=False,indent=2))
    return 1 if errors else 0
if __name__=="__main__":
    raise SystemExit(main())
