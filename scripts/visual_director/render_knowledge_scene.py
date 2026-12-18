#!/usr/bin/env python3
"""Generate and render a full-screen knowledge scene from the V6 JSON schema.

The generator is local/offline-first. It builds an HTML/GSAP composition from the
scene components and event timeline. Rendering requires the installed HyperFrames
runtime and local GSAP asset; it never downloads dependencies at runtime.
"""
from __future__ import annotations
import argparse
import html
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE=Path(__file__).resolve().parent
SKILL_ROOT=HERE.parents[1]
sys.path.insert(0,str(HERE))
from validate_knowledge_scene import validate

def run(cmd:list[str],cwd:Path|None=None,env:dict|None=None)->subprocess.CompletedProcess:
    p=subprocess.run(cmd,cwd=str(cwd) if cwd else None,env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)
    if p.returncode:
        raise RuntimeError(f"Command failed ({p.returncode}): {' '.join(map(str,cmd))}\n{p.stdout[-5000:]}")
    return p

def slug(value:str)->str:
    result=re.sub(r"[^A-Za-z0-9_-]+","-",value).strip("-")
    return result or "knowledge-scene"

def color(value:str,default:str)->str:
    return value if isinstance(value,str) and re.fullmatch(r"#[0-9a-fA-F]{6}",value) else default

def build_html(scene:dict,duration:float,fps:int=30)->str:
    errors,warnings=validate(scene)
    if errors:
        raise ValueError("Knowledge scene validation failed: "+" | ".join(errors))
    if duration<=0 or duration>14:
        raise ValueError("duration must be >0 and <=14 seconds")
    if any(float(e["at"])+0.55>duration+0.001 for e in scene["events"]):
        raise ValueError("duration is too short for the final knowledge-scene animation beat")
    sid=slug(scene["id"])
    bg=color(scene.get("background",{}).get("color"),"#eef4fc")
    comps=scene["components"]
    css=[
        "*{box-sizing:border-box;margin:0;padding:0}",
        "html,body{width:540px;height:960px;overflow:hidden;background:#eef4fc}",
        f"#root{{position:relative;width:540px;height:960px;overflow:hidden;background:{bg}}}",
        f".scene-bg{{position:absolute;inset:0;background:linear-gradient(155deg,{bg} 0%,#e8f0fb 100%)}}",
        ".component{position:absolute;display:flex;align-items:center;justify-content:center;text-align:center;white-space:pre-wrap;overflow:hidden;padding:12px 16px;border-radius:18px;border:2px solid rgba(0,59,125,.15);background:#fff;color:#082c54;box-shadow:0 12px 0 rgba(0,59,125,.08),0 18px 28px rgba(0,41,86,.13);font-weight:700;line-height:1.25;opacity:0}",
        ".role-title{border:0;background:transparent;box-shadow:none;color:#082c54;font-size:32px;padding:4px}",
        ".role-object{font-size:26px;color:#003b7d}",
        ".role-step{font-size:22px}",
        ".role-arrow{border:0;background:transparent;box-shadow:none;color:#004da2;font-size:38px;padding:0}",
        ".role-label{border:0;background:transparent;box-shadow:none;color:#426485;font-size:16px;padding:4px}",
        ".role-data{font-size:25px;color:#003b7d}",
        ".role-background{border:0;background:transparent;box-shadow:none}",
        ".role-illustration{background:#edf5ff;color:#102a4c}",
        ".layer-1{z-index:1}.layer-2{z-index:2}.layer-3{z-index:3}.layer-4{z-index:4}.layer-5{z-index:5}.layer-6{z-index:6}.layer-7{z-index:7}",
        ".takeaway-label{position:absolute;display:flex;align-items:center;justify-content:center;text-align:center;padding:4px 12px;border-radius:18px;background:#dbeaff;color:#003b7d;font-size:16px;font-weight:700;line-height:1.2;opacity:0}",
        ".fact-label{position:absolute;right:30px;top:28px;padding:7px 14px;border-radius:18px;background:#003b7d;color:#fff;font-size:14px;letter-spacing:1px}"
    ]
    body=[]
    id_map={c["id"]:slug(c["id"]) for c in comps}
    body.append(f'<div class="scene-bg clip" id="scene-background" data-start="0" data-duration="{duration:.3f}" data-track-index="0"></div>')
    for i,c in enumerate(comps,1):
        b=c["box"]
        x,y,w,h=(float(b[k]) for k in ("x","y","w","h"))
        role=c["role"]
        text=html.escape(str(c.get("text",""))).replace("\n","<br>")
        motion=bool(c.get("motion_capable",True))
        style=f"left:{x*540:.2f}px;top:{y*960:.2f}px;width:{w*540:.2f}px;height:{h*960:.2f}px;"
        initial="opacity:0" if motion else "opacity:1"
        body.append(f'<div id="{html.escape(id_map[c["id"]],quote=True)}" class="component role-{role} layer-{min(7,int(c.get("layer",1)))} clip" style="{style}{initial}" data-start="0" data-duration="{duration:.3f}" data-track-index="{i}">{text}</div>')
    cap_top=float(scene["caption_safe_zone"]["y"])
    occupied=sorted((float(c["box"]["y"]),float(c["box"]["y"]+c["box"]["h"])) for c in comps)
    gaps=[]
    cursor=0.04
    for top,bottom in occupied:
        if top-cursor>0: gaps.append((cursor,top))
        cursor=max(cursor,bottom)
    if cap_top-cursor>0: gaps.append((cursor,cap_top))
    takeaway_gap=max(gaps,key=lambda g:g[1]-g[0]) if gaps else None
    takeaway_at=None
    if takeaway_gap and takeaway_gap[1]-takeaway_gap[0]>=0.065 and scene.get("learner_takeaway"):
        takeaway_h=0.055
        takeaway_y=takeaway_gap[0]+((takeaway_gap[1]-takeaway_gap[0])-takeaway_h)/2
        takeaway_text=html.escape(str(scene["learner_takeaway"]))
        body.append(f'<div id="learner-takeaway" class="takeaway-label clip" style="left:8%;top:{takeaway_y*960:.2f}px;width:84%;height:{takeaway_h*960:.2f}px" data-start="0" data-duration="{duration:.3f}" data-track-index="{len(comps)+1}">{takeaway_text}</div>')
        takeaway_at=min(max(0.2,max(float(e["at"]) for e in scene["events"])+0.15),duration-0.45)
    if scene.get("factual_status")=="illustrative":
        body.append('<div class="fact-label">示意动画</div>')
    events=[]
    seen=set()
    for event in sorted(scene["events"],key=lambda x:float(x["at"])):
        at=float(event["at"])
        action=event["action"]
        for idx,target in enumerate(event["targets"]):
            if target not in {c["id"] for c in comps}:
                raise ValueError(f"event target does not exist: {target}")
            selector="#"+id_map[target]
            if action in {"enter","reveal"}:
                events.append(f'tl.fromTo("{selector}",{{y:24,opacity:0}},{{y:0,opacity:1,duration:.48,ease:"power3.out"}},{at:.3f});')
                seen.add(target)
            elif action=="split":
                offset=-30 if idx%2==0 else 30
                events.append(f'tl.fromTo("{selector}",{{x:{offset},y:14,opacity:0}},{{x:0,y:0,opacity:1,duration:.48,ease:"power3.out"}},{at:.3f});')
                seen.add(target)
            elif action=="connect" or action=="trace":
                events.append(f'tl.fromTo("{selector}",{{scaleX:0,opacity:0,transformOrigin:"left center"}},{{scaleX:1,opacity:1,duration:.42,ease:"power2.out"}},{at:.3f});')
                seen.add(target)
            elif action=="highlight":
                events.append(f'tl.to("{selector}",{{scale:1.055,duration:.18,yoyo:true,repeat:1,ease:"power1.inOut"}},{at:.3f});')
            elif action=="rearrange":
                events.append(f'tl.to("{selector}",{{x:0,y:0,rotation:0,duration:.45,ease:"power2.inOut"}},{at:.3f});')
            elif action=="rotate":
                events.append(f'tl.fromTo("{selector}",{{rotation:-7,y:18,opacity:0}},{{rotation:0,y:0,opacity:1,duration:.5,ease:"power2.out"}},{at:.3f});')
                seen.add(target)
            elif action=="exit":
                events.append(f'tl.to("{selector}",{{opacity:0,duration:.28,ease:"power1.in"}},{at:.3f});')
    for i,c in enumerate(comps):
        if c.get("motion_capable",True) and c["id"] not in seen:
            at=min(.15+i*.12,max(0,duration-.55))
            selector="#"+c["id"]
            events.append(f'tl.fromTo("{selector}",{{y:18,opacity:0}},{{y:0,opacity:1,duration:.45,ease:"power3.out"}},{at:.3f});')
    if takeaway_at is not None:
        events.append(f'tl.fromTo("#learner-takeaway",{{y:12,opacity:0}},{{y:0,opacity:1,duration:.42,ease:"power3.out"}},{takeaway_at:.3f});')
    event_js="\n  ".join(events)
    return f'''<!doctype html>
<html lang="zh-CN" data-resolution="portrait">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=540,height=960">
<title>{html.escape(scene["concept"])}</title>
<script src="assets/gsap.min.js"></script>
<style>{''.join(css)}</style>
</head>
<body>
<div id="root" data-composition-id="{sid}" data-start="0" data-width="540" data-height="960" data-duration="{duration:.3f}" data-fps="{fps}">
{''.join(body)}
</div>
<script>
window.__timelines=window.__timelines||{{}};
const tl=gsap.timeline({{paused:true}});
{event_js}
window.__timelines["{sid}"]=tl;
</script>
</body>
</html>
'''

def find_gsap(runtime:Path,skill_roots:list[str])->Path|None:
    candidates=[runtime.parent/"gsap"/"dist"/"gsap.min.js",runtime/"node_modules"/"gsap"/"dist"/"gsap.min.js"]
    for root in skill_roots:
        base=Path(root).expanduser()
        for name in ("hyperframes-animation","hyperframes-creative","hyperframes"):
            candidates.append(base/name/"assets"/"gsap.min.js")
            candidates.append(base/name/"node_modules"/"gsap"/"dist"/"gsap.min.js")
    for p in candidates:
        if p.is_file(): return p
    for root in skill_roots:
        for name in ("hyperframes-animation","hyperframes-creative","hyperframes"):
            base=Path(root).expanduser()/name
            if base.is_dir():
                try:
                    for candidate in base.rglob("gsap.min.js"):
                        if candidate.is_file(): return candidate
                except OSError:
                    pass
    return None

def render(scene:dict,duration:float,out:Path,fps:int,crf:int)->dict:
    check=run([sys.executable,str(SKILL_ROOT/"scripts"/"check_env.py"),"--json"])
    env_report=json.loads(check.stdout)
    commands=env_report.get("commands",{})
    required=("node","hyperframes_runtime","browser")
    missing=[k for k in required if not commands.get(k)]
    if missing:
        raise RuntimeError("HyperFrames runtime unavailable: "+", ".join(missing))
    node=Path(commands["node"])
    runtime=Path(commands["hyperframes_runtime"])
    browser=Path(commands["browser"])
    hf=runtime.parent/".bin"/("hyperframes.cmd" if os.name=="nt" else "hyperframes")
    if not hf.is_file():
        raise RuntimeError(f"HyperFrames CLI not found: {hf}")
    roots=commands.get("skill_roots_checked",[])
    gsap=find_gsap(runtime,roots)
    if not gsap:
        raise RuntimeError("Local GSAP asset not found in installed HyperFrames runtime/skills; no network download attempted")
    out.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="v6-knowledge-scene-") as td:
        temp=Path(td); project=temp/"shots"; init_dir=temp/"probe"
        env=os.environ.copy()
        env["HYPERFRAMES_BROWSER_PATH"]=str(browser)
        env["HYPERFRAMES_NO_TELEMETRY"]="1"
        env["HYPERFRAMES_SKIP_SKILLS"]="1"
        path_items=[str(node.parent)]
        for key in ("ffmpeg","ffprobe"):
            if commands.get(key): path_items.append(str(Path(commands[key]).parent))
        env["PATH"]=os.pathsep.join(path_items)+os.pathsep+env.get("PATH","")
        run([str(node),str(hf),"init",str(init_dir),"--example=blank","--non-interactive","--resolution=portrait"],cwd=temp,env=env)
        project.mkdir(parents=True,exist_ok=True)
        for name in ("hyperframes.json","package.json"):
            src=init_dir/name
            if not src.is_file():
                raise RuntimeError(f"HyperFrames init did not produce {name}")
            shutil.copy2(src,project/name)
        assets=project/"assets"; assets.mkdir()
        shutil.copy2(gsap,assets/"gsap.min.js")
        (project/"index.html").write_text(build_html(scene,duration,fps),encoding="utf-8")
        preflight=run([sys.executable,str(SKILL_ROOT/"scripts"/"preflight_composition.py"),
                       "--dir",str(project),"--mode","preview","--expected-duration",str(duration),
                       "--check-continuity","--json"],cwd=project,env=env)
        preflight_data=json.loads(preflight.stdout)
        if preflight_data.get("status")!="pass":
            raise RuntimeError("Composition preflight failed: "+json.dumps(preflight_data.get("findings",[]),ensure_ascii=False))
        run([str(node),str(hf),"lint","--json"],cwd=project,env=env)
        run([str(node),str(hf),"check","--json"],cwd=project,env=env)
        render_cmd=[str(node),str(hf),"render","--quality","high","--fps",str(fps),
                    "--resolution=portrait","--crf",str(crf),
                    "--experimental-fast-capture=false","-o",str(out.resolve()),"--quiet"]
        run(render_cmd,cwd=project,env=env)
    if not out.is_file():
        raise RuntimeError("HyperFrames render command returned without an MP4")
    return {"status":"pass","output":str(out.resolve()),"engine":"installed HyperFrames runtime",
            "fallback_engine":"hyperframes","user_approved_fallback":True,
            "fps":fps,"resolution":"portrait","duration_sec":duration}

def main()->int:
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--scene",required=True,type=Path)
    ap.add_argument("--duration",required=True,type=float)
    ap.add_argument("--out",required=True,type=Path)
    ap.add_argument("--fps",type=int,default=30)
    ap.add_argument("--crf",type=int,default=15)
    ap.add_argument("--html-only",action="store_true",help="write generated HTML only; default route for the erduo creator workflow")
    ap.add_argument("--allow-hyperframes-fallback",action="store_true",help="explicitly approve the documented HyperFrames fallback renderer")
    ap.add_argument("--report",type=Path)
    args=ap.parse_args()
    try:
        scene=json.loads(args.scene.read_text(encoding="utf-8"))
        markup=build_html(scene,args.duration,args.fps)
        if args.html_only:
            args.out.parent.mkdir(parents=True,exist_ok=True)
            args.out.write_text(markup,encoding="utf-8")
            env_report={}
            try:
                check=subprocess.run([sys.executable,str(SKILL_ROOT/"scripts"/"check_env.py"),"--json"],stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)
                env_report=json.loads(check.stdout) if check.returncode==0 else {}
            except Exception:
                env_report={}
            commands=env_report.get("commands",{})
            runtime=Path(commands.get("hyperframes_runtime","/nonexistent"))
            gsap=find_gsap(runtime,commands.get("skill_roots_checked",[]))
            gsap_out=None
            if gsap:
                assets=args.out.parent/"assets"
                assets.mkdir(exist_ok=True)
                gsap_out=assets/"gsap.min.js"
                shutil.copy2(gsap,gsap_out)
            result={"status":"html_ready" if gsap_out else "html_ready_missing_gsap",
                    "html":str(args.out.resolve()),"composition_id":slug(scene["id"]),
                    "gsap_asset":str(gsap_out.resolve()) if gsap_out else None,
                    "next_step":"Hand the composition HTML and assets to erduo for its supported shot-integration workflow; verify that it actually exports MP4/PNG. If unsupported, stop and request explicit approval for the HyperFrames fallback. Vibe-Knowledge may supply assets but is not the final renderer."}
        elif args.allow_hyperframes_fallback:
            result=render(scene,args.duration,args.out.resolve(),args.fps,args.crf)
        else:
            raise RuntimeError("Default policy: generate HTML with --html-only and let erduo/Vibe render it. HyperFrames is a fallback and requires explicit --allow-hyperframes-fallback approval.")
        result["scene_id"]=scene.get("id")
        result["warnings"]=validate(scene)[1]
        report=args.report or args.out.with_suffix(".knowledge-render-report.json")
        report.parent.mkdir(parents=True,exist_ok=True)
        report.write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding="utf-8")
        print(json.dumps(result,ensure_ascii=False,indent=2))
        return 0
    except Exception as exc:
        result={"status":"fail","error":str(exc),"scene":str(args.scene)}
        report=args.report or args.out.with_suffix(".knowledge-render-report.json")
        report.parent.mkdir(parents=True,exist_ok=True)
        report.write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding="utf-8")
        print(json.dumps(result,ensure_ascii=False,indent=2))
        return 1

if __name__=="__main__":
    raise SystemExit(main())
