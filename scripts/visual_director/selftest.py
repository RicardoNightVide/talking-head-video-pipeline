#!/usr/bin/env python3
"""Offline regression tests for Visual Director plan guardrails."""
import copy, json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from validate_shot_plan import validate

example=json.loads((Path(__file__).resolve().parents[2]/"v6/examples/shot-plan.example.json").read_text(encoding="utf-8"))
checks=[]

def check(name, plan, predicate):
    errors,_=validate(plan)
    ok=predicate(errors)
    checks.append((name,ok,errors))

check("valid presenter-first example accepted",copy.deepcopy(example),lambda e:not e)

bad=copy.deepcopy(example)
bad["shots"][0]["treatment"]="pip"
bad["shots"][0]["visual"]={"kind":"diagram","purpose":"full-screen diagram behind presenter bubble","source":"vector","asset_ref":None,"full_frame":True,"opacity":1.0,"factual_status":"from_speech"}
bad["shots"][0]["overlays"]=[{"id":"presenter-bubble","box":{"x":0.05,"y":0.05,"w":0.28,"h":0.28},"role":"hero"}]
check("PIP without a real asset reference rejected",bad,lambda e:any("requires a visual.asset_ref" in x for x in e))

bad=copy.deepcopy(example); bad["shots"][2]["visual"]["opacity"]=0.45
check("translucent cover rejected",bad,lambda e:any("opaque" in x for x in e))

bad=copy.deepcopy(example); bad["shots"][0]["camera"]["to"]=copy.deepcopy(bad["shots"][0]["camera"]["from"])
check("declared push without scale change rejected",bad,lambda e:any("push_in" in x for x in e))

bad=copy.deepcopy(example); bad["shots"][0]["treatment"]="overlay"
bad["shots"][0]["visual"]={"kind":"callout","purpose":"test card","source":"vector","asset_ref":"inline","full_frame":False,"opacity":1,"factual_status":"from_speech"}
bad["shots"][0]["overlays"]=[{"id":"face-cover","box":{"x":0.35,"y":0.2,"w":0.3,"h":0.25},"role":"hero"}]
check("overlay intersecting presenter rejected",bad,lambda e:any("protected subject region" in x for x in e))

bad=copy.deepcopy(example); bad["shots"][2]["visual"]["layer_count"]=1
check("paper cut without layered motion rejected",bad,lambda e:any("paper_cut requires" in x for x in e))

bad=copy.deepcopy(example); bad["shots"][0]["treatment"]="overlay"
bad["shots"][0]["visual"]={"kind":"real_broll","purpose":"irrelevant b-roll","source":"search","asset_ref":"random.mp4","full_frame":False,"opacity":1,"factual_status":"illustrative"}
bad["shots"][0]["overlays"]=[{"id":"random-broll","box":{"x":0.02,"y":0.2,"w":0.2,"h":0.2},"role":"hero"}]
check("B-roll cannot enter as floating overlay",bad,lambda e:any("never floating B-roll" in x for x in e))

bad=copy.deepcopy(example); bad["shots"][3]["treatment"]="cover"; bad["shots"][3]["speaker_visible"]=False
bad["shots"][3]["visual"]={"kind":"diagram","purpose":"a full screen knowledge diagram","source":"vector","asset_ref":"scene.html","full_frame":True,"opacity":1,"factual_status":"illustrative"}
bad["shots"][3]["return_to_speaker"]=True
check("full-screen cover must return directly to speaker",bad,lambda e:any("return directly to speaker" in x for x in e))

bad=copy.deepcopy(example); bad["shots"][5]["camera"]["to"]["cx"]=0.82
check("camera crop cannot cut off presenter",bad,lambda e:any("cut off protected presenter" in x for x in e))


bad=copy.deepcopy(example); bad["shots"][5]["camera"]["from"]={"scale":1.0,"cx":0.5,"cy":0.5}; bad["shots"][5]["camera"]["to"]={"scale":1.0,"cx":0.56,"cy":0.5}
check("pan at 1.0x rejected because crop cannot move",bad,lambda e:any("pan_x needs scale >=1.04" in x for x in e))

bad=copy.deepcopy(example); bad["shots"][5]["camera"]["to"]["cx"]=0.60
check("camera focal point outside source bounds rejected",bad,lambda e:any("outside source bounds" in x for x in e))

for name,ok,errors in checks:
    print(("PASS" if ok else "FAIL")+" - "+name)
    if not ok: print("  "+"; ".join(errors))
print(f"\n{sum(1 for _,x,_ in checks if x)}/{len(checks)} checks passed")
sys.exit(0 if all(x for _,x,_ in checks) else 1)
