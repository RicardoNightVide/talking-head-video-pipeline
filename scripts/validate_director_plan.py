#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Offline v4.0 director-plan validator; Python standard library only."""
import argparse, json, sys
from pathlib import Path
ENUMS={"treatment":{"speaker","overlay","cover"},"visual_family":{"host","kinetic_type","evidence_card","broll","diagram","chart","timeline","comparison","parallax","chapter","screen_demo","other"},"transition_in":{"none","hard_cut","match_cut","push","zoom","blur","card","whip","parallax","fade"},"fact_status":{"from_speech","verified_source","illustrative","needs_verification"}}
MODULES={"erduo-broll-loop-engineering","wallstreet-explainer","vibe-knowledge","video-use"}
CAMERA_ENUMS={"framing":{"wide","medium","close","detail","graphic"},"camera_move":{"locked","push_in","pull_out","pan","tilt","orbit","parallax","push_through"},"host_state":{"full","floating_evidence","pip","window","absent"},"transition_mechanism":{"none","carry","match_cut","evidence_enter","evidence_exit","frame_fill","host_return","hard_cut"}}
ASSET_MODES={"none","host_original","real_asset","generated_still","generated_layers","native_graphic"}
REQUIRED=("id","start_sec","end_sec","treatment","spoken_anchor","takeaway","visual_family","visual_brief","transition_in","fact_status")
def validate(d):
 e=[]; w=[]
 if not isinstance(d,dict): return ["root must be object"],w
 if d.get("version")!="1.0": e.append("version must be 1.0")
 p=d.get("project")
 if not isinstance(p,dict): e.append("project must be object"); p={}
 for k in ("source_file","target_duration_sec","aspect_ratio","language"):
  if k not in p: e.append("project missing "+k)
 modules=p.get("creative_modules",[])
 if not isinstance(modules,list) or any(m not in MODULES for m in modules): e.append("creative_modules must be an array of supported module names"); modules=[]
 dur=p.get("target_duration_sec")
 if not isinstance(dur,(int,float)) or isinstance(dur,bool) or dur<=0: e.append("target_duration_sec must be >0")
 elif dur>300: e.append("target_duration_sec exceeds 300 seconds")
 elif dur<45: w.append("target duration below recommended 45 seconds")
 if p.get("aspect_ratio") not in ("9:16","16:9","1:1","4:5"): e.append("unsupported aspect_ratio")
 shots=d.get("shots")
 if not isinstance(shots,list) or not shots: e.append("shots must be non-empty array"); return e,w
 ids=set(); prev_start=-1; prev_end=0; families=set()
 for i,s in enumerate(shots):
  tag="shots[%d]"%i
  if not isinstance(s,dict): e.append(tag+" must be object"); continue
  for k in REQUIRED:
   if k not in s: e.append(tag+" missing "+k)
  sid=s.get("id")
  if not isinstance(sid,str) or not sid: e.append(tag+" id must be non-empty string")
  elif sid in ids: e.append(tag+" duplicate id "+sid)
  else: ids.add(sid)
  a,b=s.get("start_sec"),s.get("end_sec")
  if not isinstance(a,(int,float)) or isinstance(a,bool) or not isinstance(b,(int,float)) or isinstance(b,bool): e.append(tag+" start/end must be numbers"); continue
  if a<0 or b<=a: e.append(tag+" invalid time range")
  if dur and isinstance(dur,(int,float)) and b>dur+0.05: e.append(tag+" exceeds target duration")
  if a<prev_start: e.append(tag+" not sorted by start_sec")
  if a<prev_end-0.8: e.append(tag+" overlap exceeds 0.8s")
  if i and a-prev_end>1.2: w.append(tag+" gap >1.2s; confirm intentional silence")
  prev_start=a; prev_end=max(prev_end,b)
  for k,allowed in ENUMS.items():
   if s.get(k) not in allowed: e.append(tag+" invalid "+k)
  if s.get("visual_family") in ENUMS["visual_family"]: families.add(s["visual_family"])
  for k in ("asset_refs","evidence_refs"):
   if k in s and (not isinstance(s[k],list) or any(not isinstance(x,str) for x in s[k])): e.append(tag+" "+k+" must be string array")
  if "wallstreet-explainer" in modules:
   camera=s.get("camera_direction")
   if not isinstance(camera,dict): e.append(tag+" missing camera_direction for Wallstreet module")
   else:
    for ck,allowed in CAMERA_ENUMS.items():
     if camera.get(ck) not in allowed: e.append(tag+" invalid camera_direction."+ck)
    for ck in ("continuity_anchor","shot_purpose"):
     if not isinstance(camera.get(ck),str) or not camera[ck].strip(): e.append(tag+" camera_direction."+ck+" must be non-empty")
  if "vibe-knowledge" in modules:
   asset=s.get("visual_asset_plan")
   if not isinstance(asset,dict): e.append(tag+" missing visual_asset_plan for Vibe-Knowledge module")
   else:
    if asset.get("asset_mode") not in ASSET_MODES: e.append(tag+" invalid visual_asset_plan.asset_mode")
    if not isinstance(asset.get("reason"),str) or not asset["reason"].strip(): e.append(tag+" visual_asset_plan.reason must be non-empty")
    if asset.get("asset_mode") in {"generated_still","generated_layers"} and not isinstance(asset.get("prompt"),str) or asset.get("asset_mode") in {"generated_still","generated_layers"} and not asset.get("prompt","").strip(): e.append(tag+" generated visual asset requires a non-empty prompt")
    if "asset_refs" in asset and (not isinstance(asset["asset_refs"],list) or any(not isinstance(x,str) for x in asset["asset_refs"])): e.append(tag+" visual_asset_plan.asset_refs must be string array")
  if s.get("fact_status")=="needs_verification": w.append(tag+" has unverified claim; do not present as fact")
 if len(shots)>1 and len(families)<2: w.append("only one visual family; check monotony")
 return e,w
def selftest():
 good={"version":"1.0","project":{"source_file":"x.mp4","target_duration_sec":60,"aspect_ratio":"9:16","language":"zh-CN"},"shots":[{"id":"a","start_sec":0,"end_sec":10,"treatment":"speaker","spoken_anchor":"line","takeaway":"point","visual_family":"host","visual_brief":"host","transition_in":"none","fact_status":"from_speech"}]}
 if validate(good)[0]: return False,"valid example rejected"
 bad=json.loads(json.dumps(good)); bad["shots"][0]["end_sec"]=99
 if not validate(bad)[0]: return False,"out-of-range timeline accepted"
 bad=json.loads(json.dumps(good)); bad["project"]["target_duration_sec"]=301
 if not validate(bad)[0]: return False,"over-300s plan accepted"
 ws=json.loads(json.dumps(good)); ws["project"]["creative_modules"]=["wallstreet-explainer"]
 ws["shots"][0]["camera_direction"]={"framing":"medium","camera_move":"locked","host_state":"full","transition_mechanism":"none","continuity_anchor":"host","shot_purpose":"establish speaker"}
 if validate(ws)[0]: return False,"valid Wallstreet camera plan rejected"
 bad=json.loads(json.dumps(ws)); bad["shots"][0].pop("camera_direction")
 if not any("camera_direction" in x for x in validate(bad)[0]): return False,"missing Wallstreet camera plan accepted"
 vk=json.loads(json.dumps(good)); vk["project"]["creative_modules"]=["vibe-knowledge"]
 vk["shots"][0]["visual_asset_plan"]={"asset_mode":"generated_still","reason":"hero visual","prompt":"A clear illustrative still"}
 if validate(vk)[0]: return False,"valid Vibe asset plan rejected"
 bad=json.loads(json.dumps(vk)); bad["shots"][0]["visual_asset_plan"].pop("prompt")
 if not any("prompt" in x for x in validate(bad)[0]): return False,"generated Vibe asset without prompt accepted"
 return True,"valid/invalid/timeline/duration plus Wallstreet/Vibe handoff tests passed"
def main():
 ap=argparse.ArgumentParser(); ap.add_argument("plan",nargs="?"); ap.add_argument("--json",action="store_true"); ap.add_argument("--self-test",action="store_true"); a=ap.parse_args()
 if a.self_test:
  ok,msg=selftest(); print(json.dumps({"status":"pass" if ok else "fail","message":msg},ensure_ascii=False)); return 0 if ok else 1
 if not a.plan: ap.error("plan required")
 try: d=json.loads(Path(a.plan).read_text(encoding="utf-8"))
 except Exception as x: print(json.dumps({"status":"fail","errors":[str(x)],"warnings":[]})); return 2
 e,w=validate(d); out={"status":"fail" if e else "pass","errors":e,"warnings":w}
 print(json.dumps(out,ensure_ascii=False,indent=2) if a.json else "STATUS: "+out["status"]+"\\n"+"\\n".join(e+w))
 return 1 if e else 0
if __name__=="__main__": sys.exit(main())
