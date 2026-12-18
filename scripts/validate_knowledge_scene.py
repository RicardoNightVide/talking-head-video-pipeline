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
    comps=d.get("components")
    if not isinstance(comps,list) or len(comps)<3: e.append("at least 3 visual components are required"); comps=[]
    ids=set(); moving=set()
    for i,c in enumerate(comps):
        if not isinstance(c,dict): e.append(f"components[{i}] must be an object"); continue
        cid=c.get("id")
        if not isinstance(cid,str) or not cid or cid in ids: e.append(f"components[{i}].id must be unique")
        ids.add(cid)
        if not valid_box(c.get("box")): e.append(f"component {cid} box is invalid")
        elif valid_box(cap) and overlap(c["box"],cap)>0.001: e.append(f"component {cid} enters the caption safe zone")
        if c.get("motion_capable") is True: moving.add(cid)
    events=d.get("events")
    if not isinstance(events,list) or len(events)<2: e.append("at least 2 motion events are required"); events=[]
    event_targets=set(); actions=set()
    previous=-1
    for i,ev in enumerate(events):
        if not isinstance(ev,dict): e.append(f"events[{i}] must be an object"); continue
        at=ev.get("at")
        if not isinstance(at,(int,float)) or at<0 or at<previous: e.append(f"events[{i}].at must be non-negative and sorted")
        else: previous=at
        if ev.get("action") not in {"enter","split","connect","highlight","rearrange","trace","rotate","reveal","exit"}: e.append(f"events[{i}].action is invalid")
        actions.add(ev.get("action"))
        targets=ev.get("targets")
        if not isinstance(targets,list) or not targets: e.append(f"events[{i}].targets must be non-empty")
        else:
            for t in targets:
                if t not in ids: e.append(f"events[{i}] references unknown component {t}")
                event_targets.add(t)
        if not isinstance(ev.get("spoken_anchor"),str) or not ev["spoken_anchor"].strip(): e.append(f"events[{i}].spoken_anchor is required")
    if d.get("diagram_type")=="paper_cut":
        if len(moving)<3: e.append("paper_cut requires at least 3 independently moving visual layers")
        if len(actions)<2: e.append("paper_cut requires at least 2 distinct concept-relevant motion actions")
    if d.get("factual_status")=="illustrative" and not any("示意" in str(c.get("text","")) or "示意" in str(d.get("concept","")) for c in comps):
        w.append("illustrative scene should visibly label itself as '原理示意' or '结构示意'")
    return e,w


def main():
    ap=argparse.ArgumentParser(description=__doc__); ap.add_argument("scene",type=Path); ap.add_argument("--json",action="store_true"); args=ap.parse_args()
    try: d=json.loads(args.scene.read_text(encoding="utf-8"))
    except Exception as ex: print(json.dumps({"status":"fail","errors":[str(ex)],"warnings":[]},ensure_ascii=False,indent=2)); return 2
    e,w=validate(d); out={"status":"fail" if e else "pass","errors":e,"warnings":w}
    print(json.dumps(out,ensure_ascii=False,indent=2) if args.json else ("PASS" if not e else "FAIL")+"\n"+"\n".join(e+w))
    return 1 if e else 0

if __name__=="__main__": sys.exit(main())
