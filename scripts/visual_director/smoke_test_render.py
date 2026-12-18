#!/usr/bin/env python3
"""Generate a synthetic portrait clip and exercise all six V6 treatments end-to-end.

Requires FFmpeg/FFprobe on PATH and Pillow for the pixel-level QC gate.
All files are created in a temporary directory and removed afterwards.
"""
from __future__ import annotations
import json
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RENDERER = Path(__file__).resolve().parent / "render_visual_timeline.py"

def run(cmd: list[str]) -> subprocess.CompletedProcess:
    p = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    if p.returncode:
        raise RuntimeError(f"Command failed ({p.returncode}): {' '.join(cmd)}\n{p.stderr[-4000:]}")
    return p

def visual(kind="none", asset=None, full=False, purpose="", source="none", factual="none", opacity=0.0, layers=0, beats=0):
    return {"kind":kind,"purpose":purpose,"source":source,"asset_ref":asset,
            "full_frame":full,"opacity":opacity,"factual_status":factual,
            "layer_count":layers,"motion_beats":beats}

def camera(move="locked", start=1.0, end=1.0):
    return {"movement":move,
            "from":{"scale":start,"cx":0.5,"cy":0.5},
            "to":{"scale":end,"cx":0.5,"cy":0.5},
            "easing":"smoothstep"}

def shot(sid, start, treatment, anchor, takeaway, reason, visible, cam, vis, boxes=None, return_to_speaker=None):
    item={"id":sid,"start_sec":start,"end_sec":start+2.0,"beat":"explain",
          "treatment":treatment,"spoken_anchor":anchor,"takeaway":takeaway,
          "visual_reason":reason,"speaker_visible":visible,"camera":cam,
          "visual":vis,"overlays":boxes or []}
    if return_to_speaker is not None:
        item["return_to_speaker"]=return_to_speaker
    return item

def main() -> int:
    try:
        with tempfile.TemporaryDirectory(prefix="v6-six-state-smoke-") as td:
            work=Path(td)
            source=work/"source.mp4"
            graphic=work/"graphic.png"
            cutaway=work/"cutaway.mp4"
            cover=work/"cover.mp4"
            plan_path=work/"shot-plan.json"
            output=work/"v6-six-state-smoke.mp4"
            srt=work/"test.srt"
            run(["ffmpeg","-hide_banner","-loglevel","error","-y",
                 "-f","lavfi","-i","testsrc2=size=270x480:rate=30:duration=16",
                 "-f","lavfi","-i","sine=frequency=440:sample_rate=48000:duration=16",
                 "-af","loudnorm=I=-14:TP=-1.2:LRA=11",
                 "-c:v","libx264","-preset","ultrafast","-crf","30","-pix_fmt","yuv420p",
                 "-c:a","aac","-b:a","192k","-ar","48000","-ac","2","-t","16",str(source)])
            run(["ffmpeg","-hide_banner","-loglevel","error","-y","-f","lavfi",
                 "-i","color=c=0x1d78a8:s=270x480:d=1","-frames:v","1",str(graphic)])
            run(["ffmpeg","-hide_banner","-loglevel","error","-y","-f","lavfi",
                 "-i","color=c=0x1b9b70:s=270x480:r=30:d=2","-an",
                 "-c:v","libx264","-preset","ultrafast","-pix_fmt","yuv420p",str(cutaway)])
            run(["ffmpeg","-hide_banner","-loglevel","error","-y","-f","lavfi",
                 "-i","color=c=0xf0e6d2:s=270x480:r=30:d=2",
                 "-vf","drawbox=x=30+40*t:y=180:w=120:h=80:color=0x003b7d:t=fill,drawbox=x=80-20*t:y=300:w=90:h=40:color=0xd45b43:t=fill",
                 "-an","-c:v","libx264","-preset","ultrafast","-pix_fmt","yuv420p",str(cover)])

            subject=[{"start_sec":0,"end_sec":16,"box":{"x":0.05,"y":0.10,"w":0.38,"h":0.58},
                      "confidence":0.95,"max_faces":1}]
            box_overlay=[{"id":"graphic","box":{"x":0.56,"y":0.25,"w":0.34,"h":0.28},"role":"hero"}]
            box_split=[{"id":"right-panel","box":{"x":0.55,"y":0.20,"w":0.40,"h":0.42},"role":"hero"}]
            box_pip=[{"id":"presenter-bubble","box":{"x":0.05,"y":0.05,"w":0.28,"h":0.28},"role":"hero"}]
            none=visual()
            overlay_diagram=visual("diagram","graphic.png",False,"A clear explanatory graphic for the spoken concept","vector","from_speech",0.82)
            diagram=visual("diagram","graphic.png",False,"A clear explanatory graphic for the spoken concept","vector","from_speech",1.0)
            pip_visual=visual("diagram","graphic.png",True,"Full-screen explanatory graphic with presenter picture-in-picture","vector","from_speech",1.0)
            cover_visual=visual("paper_cut","cover.mp4",True,"A layered paper-cut scene that explains the concept","vector","illustrative",1.0,3,2)
            cutaway_visual=visual("real_broll","cutaway.mp4",True,"A full-frame contextual insert illustrating the spoken example","user","illustrative",1.0)
            shots=[
                shot("s1-speaker",0,"speaker","主持人提出问题","建立问题情境","保持主持人原画并建立开场节奏",True,camera("push_in",1.0,1.05),none),
                shot("s2-overlay",2,"overlay","解释第一个概念","突出核心关键词","在主持人旁侧展示与口播同步的解释图",True,camera(),overlay_diagram,box_overlay),
                shot("s3-split",4,"split","比较两个部分","形成并列对照","主持人与知识图解左右分屏展示",True,camera(),diagram,box_split),
                shot("s4-pip",6,"pip","进入机制解释","图解为主并保留讲者信任感","全屏图解作为主画面并保留主持人小窗",True,camera(),pip_visual,box_pip),
                shot("s5-cover",8,"cover","总结完整机制","完整理解步骤关系","用全屏纸片图解呈现分步机制",False,camera(),cover_visual,[],True),
                shot("s6-return",10,"speaker","回到主持人继续解释","把机制落回实际做法","知识画面结束后回到主持人",True,camera(),none),
                shot("s7-cutaway",12,"cutaway","举出一个具体场景","看到口播描述的真实情境","口播正在描述孩子面对作业时停顿的具体场景，因此使用全屏情境素材帮助观众理解",False,camera(),cutaway_visual,[],True),
                shot("s8-close",14,"speaker","主持人给出结论","形成清晰收束","回到主持人完成结论",True,camera("pull_out",1.05,1.0),none),
            ]
            plan={"version":"6.0.0","project":{"source_file":"source.mp4","duration_sec":16,
                  "canvas":[270,480],"caption_safe_zone":{"x":0.04,"y":0.80,"w":0.92,"h":0.17},
                  "subject_regions":subject,"speaker_visibility_target":0.70,"max_zoom":1.15},
                  "shots":shots}
            plan_path.write_text(json.dumps(plan,ensure_ascii=False,indent=2),encoding="utf-8")
            srt.write_text("""1
00:00:00,000 --> 00:00:02,000
Synthetic subtitle test

""",encoding="utf-8")
            handoff=Path(__file__).resolve().parent/"apply_subject_analysis.py"
            failed_analysis=work/"failed-analysis.json"
            failed_analysis.write_text(json.dumps({"status":"fail","source_file":str(source),"error":"synthetic missing cv2"}),encoding="utf-8")
            failed_plan=work/"failed-closed-plan.json"
            run([sys.executable,str(handoff),"--plan",str(plan_path),"--analysis",str(failed_analysis),"--out",str(failed_plan)])
            failed_payload=json.loads(failed_plan.read_text(encoding="utf-8"))
            failed_report=json.loads(failed_plan.with_suffix(".subject-merge-report.json").read_text(encoding="utf-8"))
            if failed_payload["project"]["subject_regions"] or failed_report.get("status")!="fail_closed":
                raise RuntimeError("Subject-analysis failure did not fail closed")
            successful_analysis=work/"successful-analysis.json"
            successful_analysis.write_text(json.dumps({"status":"pass","source_file":str(source),"duration_sec":16,
                "canvas":[270,480],"subject_regions":subject,"review_required":False,"overlay_policy":"pass"}),encoding="utf-8")
            merged_plan=work/"merged-plan.json"
            run([sys.executable,str(handoff),"--plan",str(plan_path),"--analysis",str(successful_analysis),"--out",str(merged_plan)])
            merged_report=json.loads(merged_plan.with_suffix(".subject-merge-report.json").read_text(encoding="utf-8"))
            if merged_report.get("status")!="pass" or merged_report.get("regions_applied")!=1:
                raise RuntimeError("Successful subject-analysis handoff did not apply the measured region")
            # Production rendering must fail before work starts when final SRT is omitted.
            missing_srt_output=work/"must-not-render-without-srt.mp4"
            missing_srt=subprocess.run([sys.executable,str(RENDERER),"--video",str(source),
                "--plan",str(plan_path),"--out",str(missing_srt_output)],
                capture_output=True,text=True)
            if missing_srt.returncode == 0 or missing_srt_output.exists():
                raise RuntimeError("Renderer accepted a production render without the required final SRT")
            cmd=[sys.executable,str(RENDERER),"--video",str(source),"--plan",str(plan_path),
                 "--out",str(output),"--srt",str(srt),"--fps","30","--crf","30","--preset","ultrafast"]
            result=run(cmd)
            report_path=output.with_suffix(".render-report.json")
            if not output.is_file() or not report_path.is_file():
                raise RuntimeError("Renderer did not produce the MP4 and render report")
            report=json.loads(report_path.read_text(encoding="utf-8"))
            if report.get("status")!="qc_pass":
                raise RuntimeError("Final QC did not pass: "+json.dumps(report.get("qc",{}).get("findings",[]),ensure_ascii=False))
            subtitle_meta=report.get("subtitle_render") or {}
            if subtitle_meta.get("format")!="ASS" or subtitle_meta.get("cue_count")!=1 or subtitle_meta.get("backing_color")!="#004DA2":
                raise RuntimeError("Branded ASS subtitle metadata missing or incorrect")
            treatments=[x.get("treatment") for x in report.get("shots",[])]
            expected=["speaker","overlay","split","pip","cover","speaker","cutaway","speaker"]
            if treatments!=expected:
                raise RuntimeError(f"Six-state shot sequence mismatch: {treatments}")
            print(json.dumps({"status":"pass","treatments":treatments,
                              "output_probe":report.get("output_probe"),
                              "qc_summary":report.get("qc",{}).get("summary"),
                              "audio_mapped_once":report.get("audio_mapped_once")},ensure_ascii=False,indent=2))
            return 0
    except Exception as exc:
        print(json.dumps({"status":"fail","error":str(exc)},ensure_ascii=False,indent=2))
        return 1

if __name__=="__main__":
    raise SystemExit(main())
