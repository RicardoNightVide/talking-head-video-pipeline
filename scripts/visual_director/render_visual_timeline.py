#!/usr/bin/env python3
"""Deterministic V6 six-state visual timeline renderer.

Renders visual segments first, concatenates them, then maps the clean A-roll audio
exactly once and optionally burns the final SRT. Asset paths are resolved relative
to the shot-plan JSON unless absolute. HTML scene files are deliberately rejected:
they must first be rendered by the installed creative engine into a real media asset.
"""
from __future__ import annotations
import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from media_tool_resolver import resolve_tool
from execute_camera import crop_filter, probe
from validate_shot_plan import validate as validate_shot_plan
from srt_to_ass import convert as srt_to_ass

VIDEO_EXT = {".mp4", ".mov", ".m4v", ".webm", ".mkv"}
IMAGE_EXT = {".png", ".jpg", ".jpeg", ".webp"}

def run(cmd: list[str]) -> subprocess.CompletedProcess:
    p = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    if p.returncode:
        raise RuntimeError(f"Command failed ({p.returncode}): {' '.join(map(str,cmd))}\n{p.stderr[-5000:]}")
    return p

def ensure_ass_filter(ffmpeg: str) -> None:
    """Fail before rendering shots when this FFmpeg build lacks libass support."""
    p = subprocess.run([ffmpeg, "-hide_banner", "-filters"],
                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    if p.returncode:
        raise RuntimeError("Unable to inspect FFmpeg filters: " + p.stdout[-2000:])
    available = any(len(line.split()) >= 3 and line.split()[1] == "ass"
                    for line in p.stdout.splitlines())
    if not available:
        raise RuntimeError("This FFmpeg build has no 'ass' filter (libass). "
                           "Install/use an FFmpeg build with libass before burning V6 subtitles; "
                           "the renderer stopped before processing shots.")


def asset_path(plan_path: Path, value: str | None) -> Path | None:
    if not value:
        return None
    p = Path(value).expanduser()
    return p.resolve() if p.is_absolute() else (plan_path.parent / p).resolve()

def brand_band_filter() -> str:
    top=(0,59,125)       # #003b7d
    bottom=(0,26,61)     # #001a3d
    bands=[]
    count=16
    step=0.11/count
    for i in range(count):
        t=i/(count-1)
        rgb=tuple(round(top[k]*(1-t)+bottom[k]*t) for k in range(3))
        color="0x"+"".join(f"{v:02x}" for v in rgb)
        y=0.89+i*step
        h=step+0.001
        bands.append(f"drawbox=x=0:y=ih*{y:.6f}:w=iw:h=ih*{h:.6f}:color={color}:t=fill")
    bands.append("drawbox=x=0:y=ih*0.89:w=iw:h=2:color=0x7fb3e6:t=fill")
    return ",".join(bands)

def esc_filter_path(path: Path) -> str:
    return str(path).replace("\\", "\\\\").replace(":", "\\:").replace("'", "\\'")

def resolve_box(shot: dict, idx: int) -> dict:
    overlays = shot.get("overlays") or []
    if overlays:
        return overlays[min(idx, len(overlays)-1)]["box"]
    return {"x":0.68,"y":0.05,"w":0.28,"h":0.28}

def render_shot(ffmpeg: str, source: Path, plan: dict, plan_path: Path,
                shot: dict, out: Path, fps: int, crf: int, preset: str) -> dict:
    project = plan["project"]
    W, H = map(int, project["canvas"])
    start, end = float(shot["start_sec"]), float(shot["end_sec"])
    dur = end - start
    treatment = shot["treatment"]
    visual = shot.get("visual") or {}
    asset_requested = bool(visual.get("asset_ref"))
    asset = asset_path(plan_path, visual.get("asset_ref"))
    speaker_visible = bool(shot.get("speaker_visible", treatment in {"speaker","overlay","split","pip"}))
    if treatment in {"cover","cutaway"} and (not asset or not asset.is_file()):
        raise RuntimeError(f"{shot['id']}: {treatment} requires an existing visual.asset_ref media file")
    if asset and asset.suffix.lower() not in VIDEO_EXT | IMAGE_EXT:
        raise RuntimeError(f"{shot['id']}: unsupported asset type {asset.suffix}; render HTML/JSON scenes to MP4/PNG first")
    asset_missing = bool(asset_requested and (asset is None or not asset.is_file()))
    if asset and not asset.is_file():
        if treatment in {"cover","cutaway"}:
            raise RuntimeError(f"{shot['id']}: required asset missing: {asset}")
        asset = None

    inputs = [ffmpeg, "-y", "-ss", f"{start:.6f}", "-t", f"{dur:.6f}", "-i", str(source)]
    has_asset = asset is not None
    if has_asset:
        if asset.suffix.lower() in IMAGE_EXT:
            inputs += ["-loop","1","-t",f"{dur:.6f}","-i",str(asset)]
        else:
            inputs += ["-stream_loop","-1","-t",f"{dur:.6f}","-i",str(asset)]

    filters=[]
    cam=shot.get("camera") or {"movement":"locked","from":{"scale":1,"cx":.5,"cy":.5},"to":{"scale":1,"cx":.5,"cy":.5}}
    movement=cam.get("movement","locked")
    movement_map={"push_in":"push_in","pull_out":"pull_out","pan_x":"pan_x","pan_y":"pan_y","reframe_cut":"reframe_cut","locked":"locked"}
    cam_for_filter={"movement":movement_map.get(movement,"locked"),"from":cam.get("from",{"scale":1,"cx":.5,"cy":.5}),"to":cam.get("to",{"scale":1,"cx":.5,"cy":.5}),"easing":cam.get("easing","smoothstep")}
    host_filter=crop_filter(cam_for_filter,dur,W,H,fps).replace("format=yuv420p","format=yuv420p10le")
    filters.append(f"[0:v]{host_filter},setsar=1[host]")
    if treatment == "speaker" or (treatment == "overlay" and not has_asset):
        filters.append("[host]null[vout]")
    elif treatment == "cover" or treatment == "cutaway":
        filters.append("[host]nullsink")
        filters.append(f"[1:v]scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},setsar=1,fps={fps},format=yuv420p10le[vout]")
    elif treatment == "split":
        if not has_asset or not speaker_visible:
            if has_asset:
                filters.append("[host]nullsink")
                filters.append(f"[1:v]scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},fps={fps},format=yuv420p10le[vout]")
            else:
                filters.append("[host]null[vout]")
        else:
            left_w=max(2,int(W*0.5)//2*2); right_w=W-left_w
            filters.append(f"[host]scale={left_w}:{H}:force_original_aspect_ratio=increase,crop={left_w}:{H}[left]")
            filters.append(f"[1:v]scale={right_w}:{H}:force_original_aspect_ratio=increase,crop={right_w}:{H},fps={fps}[right]")
            filters.append("[left][right]hstack=inputs=2,setsar=1,format=yuv420p10le[vout]")
    elif treatment == "pip":
        if not has_asset or not speaker_visible:
            if has_asset:
                filters.append("[host]nullsink")
                filters.append(f"[1:v]scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},fps={fps},format=yuv420p10le[vout]")
            else:
                filters.append("[host]null[vout]")
        else:
            b=resolve_box(shot,0); x=int(W*float(b["x"])); y=int(H*float(b["y"])); w=max(2,int(W*float(b["w"]))//2*2); h=max(2,int(H*float(b["h"]))//2*2)
            filters.append(f"[1:v]scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},fps={fps}[background]")
            filters.append(f"[host]scale={w}:{h}:force_original_aspect_ratio=decrease,pad={w}:{h}:(ow-iw)/2:(oh-ih)/2[host_pip]")
            filters.append(f"[background][host_pip]overlay={x}:{y}:eof_action=pass,format=yuv420p10le[vout]")
    elif treatment == "overlay":
        if not has_asset:
            filters.append("[host]null[vout]")
        elif not speaker_visible:
            filters.append("[host]nullsink")
            filters.append(f"[1:v]scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},fps={fps},format=yuv420p10le[vout]")
        else:
            b=resolve_box(shot,0); x=int(W*float(b["x"])); y=int(H*float(b["y"])); w=max(2,int(W*float(b["w"]))//2*2); h=max(2,int(H*float(b["h"]))//2*2)
            filters.append(f"[1:v]scale={w}:{h}:force_original_aspect_ratio=decrease,format=rgba,colorchannelmixer=aa={float(visual.get('opacity',1.0)):.4f}[asset]")
            filters.append(f"[host][asset]overlay={x}:{y}:eof_action=pass,format=yuv420p10le[vout]")
    else:
        filters.append("[host]null[vout]")

    cmd=inputs+["-filter_complex",";".join(filters),"-map","[vout]","-an","-r",str(fps),"-c:v","ffv1","-level","3","-coder","1","-context","1","-g","1","-pix_fmt","yuv420p10le","-f","matroska",str(out)]
    run(cmd)
    return {"shot_id":shot["id"],"treatment":treatment,"start_sec":start,"end_sec":end,
            "asset":str(asset) if asset else None,"asset_requested":asset_requested,"asset_used":bool(has_asset),
            "asset_missing":asset_missing,"degraded":bool(asset_missing and treatment in {"overlay","split","pip"})}

def main() -> int:
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--video",required=True,type=Path,help="Stage A clean A-roll MP4; its audio is the single final audio source")
    ap.add_argument("--plan",required=True,type=Path)
    ap.add_argument("--out",required=True,type=Path)
    ap.add_argument("--srt",type=Path,required=True,help="Final Stage A SRT; required for production output")
    ap.add_argument("--report",type=Path)
    ap.add_argument("--fps",type=int,default=30)
    ap.add_argument("--crf",type=int,default=17)
    ap.add_argument("--preset",default="medium")
    ap.add_argument("--ffmpeg")
    ap.add_argument("--ffprobe")
    ap.add_argument("--skip-qc",action="store_true",help="development only; final delivery must run qc_gate")
    args=ap.parse_args()
    ffmpeg=resolve_tool("ffmpeg",args.ffmpeg); ffprobe=resolve_tool("ffprobe",args.ffprobe)
    srt_path=args.srt.resolve()
    if not srt_path.is_file():
        raise SystemExit(f"SRT not found: {srt_path}")
    ensure_ass_filter(ffmpeg)
    source=args.video.resolve(); plan_path=args.plan.resolve(); out=args.out.resolve()
    plan=json.loads(plan_path.read_text(encoding="utf-8"))
    source_ref=str(plan.get("project",{}).get("source_file","")).strip()
    if not source_ref:
        raise SystemExit("plan.project.source_file is required")
    declared_source=Path(source_ref).expanduser()
    if not declared_source.is_absolute():
        declared_source=(plan_path.parent/declared_source).resolve()
    if declared_source.resolve()!=source:
        raise SystemExit(f"Source mismatch: shot plan declares {declared_source}, renderer received {source}")
    validation_errors, validation_warnings = validate_shot_plan(plan)
    if validation_errors:
        raise SystemExit("Shot plan validation failed: " + " | ".join(validation_errors))
    meta=probe(source,ffprobe)
    shots=plan.get("shots") or []
    if not shots: raise SystemExit("plan.shots is empty")
    expected=0.0
    for s in shots:
        if abs(float(s["start_sec"])-expected)>0.08: raise SystemExit(f"Timeline gap/overlap before {s.get('id')}: expected {expected:.3f}, got {s['start_sec']}")
        if float(s["end_sec"])<=float(s["start_sec"]): raise SystemExit(f"Invalid duration: {s.get('id')}")
        expected=float(s["end_sec"])
    if abs(expected-meta["duration"])>0.15: raise SystemExit("Shot plan must cover the full clean A-roll duration: plan={:.3f}s source={:.3f}s".format(expected,meta["duration"]))
    if abs(expected-float(plan["project"]["duration_sec"]))>0.12: raise SystemExit("Shot plan duration mismatch")
    W,H=map(int,plan["project"]["canvas"])
    if (W,H)!=(meta["width"],meta["height"]): raise SystemExit(f"Canvas {W}x{H} must match source {meta['width']}x{meta['height']} for this renderer")
    # Validate and convert subtitles before rendering any shot, so a missing or
    # malformed SRT cannot waste a full render or produce a subtitle-free final.
    ass_content=srt_to_ass(srt_path.read_text(encoding="utf-8-sig"),W,H,90)
    cue_count=ass_content.count("Dialogue: ")
    if cue_count == 0 or "[Events]" not in ass_content:
        raise SystemExit("SRT contains no valid subtitle cues")
    out.parent.mkdir(parents=True,exist_ok=True)
    report={"status":"running","source":str(source),"plan":str(plan_path),"output":str(out),"shots":[],"audio_source":str(source),"audio_mapped_once":False,"subtitles":None,"subtitle_render":None,"plan_warnings":validation_warnings}
    with tempfile.TemporaryDirectory(prefix="v6-visual-") as td:
        td=Path(td); segs=[]
        for i,shot in enumerate(shots):
            seg=td/f"shot-{i:03d}.mkv"
            report["shots"].append(render_shot(ffmpeg,source,plan,plan_path,shot,seg,args.fps,args.crf,args.preset))
            segs.append(seg)
        concat_list=td/"concat.txt"
        concat_list.write_text("".join(f"file '{p.as_posix()}'\n" for p in segs),encoding="utf-8")
        visual=td/"visual-only.mkv"
        run([ffmpeg,"-y","-f","concat","-safe","0","-i",str(concat_list),"-c","copy","-movflags","+faststart",str(visual)])
        # Constant bottom caption-safe brand band prevents frame-to-frame black-strip variation.
        vf=brand_band_filter()
        # Preserve the legacy brand treatment: white bold Chinese text on a
        # semi-transparent company-blue backing, with a subtle cue fade.
        ass_path=td/"final-subtitles.ass"
        ass_path.write_text(ass_content,encoding="utf-8")
        report["subtitle_render"]={"format":"ASS","cue_count":cue_count,
            "font":"Noto Sans CJK SC","text_color":"#FFFFFF",
            "backing_color":"#004DA2","backing_opacity":0.53,
            "cue_fade_ms":90,"bottom_margin_percent":11}
        vf += f",ass=filename='{esc_filter_path(ass_path)}'"
        mux_cmd=[ffmpeg,"-y","-i",str(visual),"-i",str(source),"-map","0:v:0","-map","1:a:0?","-vf",vf,"-c:v","libx264","-preset",args.preset,"-crf",str(args.crf),"-pix_fmt","yuv420p","-r",str(args.fps),"-c:a","aac","-b:a","192k","-ar","48000","-ac","2","-t",f"{expected:.6f}","-shortest","-movflags","+faststart",str(out)]
        run(mux_cmd)
        report["audio_mapped_once"]=True
    report["degradations"]=[{"shot_id":x["shot_id"],"treatment":x["treatment"],"reason":"planned visual asset missing; safely fell back to presenter"} for x in report["shots"] if x.get("degraded")]
    report["status"]="rendered_not_qc_passed"
    report["output_probe"]=probe(out,ffprobe)
    if not args.skip_qc:
        qc_script=HERE.parent / "qc_gate.py"
        qc_cmd=[sys.executable,str(qc_script),"--video",str(out),"--audio-src",str(source),
                "--width",str(W),"--height",str(H),"--fps",str(args.fps),
                "--tag","v6_final","--out-dir",str(out.parent),"--ffmpeg",ffmpeg,"--ffprobe",ffprobe,"--json"]
        q=subprocess.run(qc_cmd,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True)
        try: report["qc"]=json.loads(q.stdout)
        except Exception: report["qc"]={"status":"error","stdout":q.stdout[-3000:],"stderr":q.stderr[-3000:]}
        report["status"]=("qc_pass_degraded" if report["degradations"] else "qc_pass") if q.returncode==0 and report["qc"].get("status")=="pass" else "qc_fail"
        if report["status"]=="qc_fail":
            report_path=args.report.resolve() if args.report else out.with_suffix(".render-report.json")
            report_path.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
            print(json.dumps(report,ensure_ascii=False,indent=2)); return 1
    report["subtitles"]=str(srt_path)
    report["notes"]=["Visual segments use lossless FFV1 10-bit intermediates; final H.264 output is encoded once after bottom-band/subtitle filters.","Audio mapped once from clean A-roll after visual assembly.","HTML/JSON scene assets must be rendered to MP4/PNG by the installed creative engine first.","QC is a separate mandatory gate."]
    report_path=args.report.resolve() if args.report else out.with_suffix(".render-report.json")
    report_path.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
    print(json.dumps(report,ensure_ascii=False,indent=2))
    return 0

if __name__=="__main__":
    raise SystemExit(main())
