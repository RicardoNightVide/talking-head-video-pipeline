#!/usr/bin/env python3
"""Validate a full-screen knowledge illustration / paper-cut scene spec."""
import argparse, json, sys
from pathlib import Path

def valid_box(b):
    if not isinstance(b, dict): return False
    vals=[b.get(k) for k in ("x","y","w","h")]
    if not all(isinstance(v,(int,float)) and not isinstance(v,bool) for v in vals): return False
    x,y,w,h=vals
    return 0<=x<=1 and 0<=y<=1 and 0<w<=1 and 0<h<=1 and x+w<=1.0001 and y+h<=1.0001

def overlap(a,b):
    x=max(0,min(a["x"]+a["w"],b["x"]+b["w"])-max(a["x"],b["x"]))
    y=max(0,min(a["y"]+a["h"],b["y"]+b["h"])-max(a["y"],b["y"]))
    return x*y

def validate(d):
    e=[]; w=[]
    if d.get("version")!="1.0": e.append("version must be 1.0")
    for k in ("id","concept","spoken_anchor","learner_takeaway"):
        if not isinstance(d.get(k),str) or len(d[k].strip())<(3 if k=="concept" else 1): e.append(f"{k} is required")
    if d.get("diagram_type") not in {"process","cycle","cause_effect","timeline","comparison","curve","hierarchy","anatomy","spatial_map","paper_cut"}: e.append("diagram_type is invalid")
    if d.get("factual_status") not in {"from_speech","verified_source","illustrative"}: e.append("factual_status must be explicit")
    if d.get("canvas") != [540,960]: e.append("canvas must be [540,960]")
    bg=d.get("background",{})
    if not isinstance(bg.get("opacity"),(int,float)) or bg["opacity"]<.98: e.append("background must be opaque (opacity >=0.98)")
    cap=d.get("caption_safe_zone")
    if not valid_box(cap): e.append("caption_safe_zone must be a normalized box")
    components=d.get("components")
    if not isinstance(components,list) or len(components)<3: e.append("at least 3 visual components are required")
    else:
        ids=set()
        for i,c in enumerate(components):
            if not isinstance(c,dict): e.append(f"components[{i}] must be object"); continue
            if not isinstance(c.get("id"),str) or not c["id"]: e.append(f"components[{i}].id is required")
            elif c["id"] in ids: e.append(f"duplicate component id {c['id']}")
            ids.add(c.get("id"))
            if not valid_box(c.get("box")): e.append(f"components[{i}].box must be a normalized box")
            if not isinstance(c.get("visual_role"),str) or not c["visual_role"].strip(): e.append(f"components[{i}].visual_role is required")
            if isinstance(cap,dict) and valid_box(c.get("box")) and overlap(c["box"],cap)>0.001: e.append(f"components[{i}] overlaps caption safe zone")
    beats=d.get("motion_beats")
    if not isinstance(beats,list) or len(beats)<2: e.append("at least 2 meaningful motion_beats are required")
    else:
        last=-1
        for i,b in enumerate(beats):
            if not isinstance(b,dict) or not isinstance(b.get("at_sec"),(int,float)) or b["at_sec"]<last: e.append(f"motion_beats[{i}] has invalid time order")
            else: last=b["at_sec"]
            if not isinstance(b.get("action"),str) or not b["action"].strip(): e.append(f"motion_beats[{i}].action is required")
    if d.get("return_to_speaker") is not True: e.append("return_to_speaker must be true")
    if d.get("background",{}).get("opacity",0)<.98: e.append("background opacity must be >=0.98")
    return e,w

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("scene",type=Path); ap.add_argument("--json",action="store_true")
    args=ap.parse_args()
    try: d=json.loads(args.scene.read_text(encoding="utf-8"))
    except Exception as x: print(json.dumps({"status":"fail","errors":[str(x)],"warnings":[]})); return 2
    e,w=validate(d); out={"status":"fail" if e else "pass","errors":e,"warnings":w}
    print(json.dumps(out,ensure_ascii=False,indent=2) if args.json else ("PASS" if not e else "FAIL")+"\n"+"\n".join(e+w))
    return 1 if e else 0
if __name__=="__main__": sys.exit(main())
