#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Render per-shot digital camera motion to one camera_base.mp4 using FFmpeg."""
import argparse
import json
import shutil
import subprocess
import tempfile
from pathlib import Path
from v5_plan import validate, quantize

def run(cmd):
    p = subprocess.run(cmd, capture_output=True, text=True)
    if p.returncode:
        raise RuntimeError((p.stderr or p.stdout)[-2500:])
    return p

def probe(ffprobe, path):
    p = run([ffprobe, "-v", "error", "-count_frames", "-show_streams", "-show_format", "-of", "json", str(path)])
    return json.loads(p.stdout)

def make_filter(shot, width, height, fps, frames):
    z0, z1 = float(shot["zoom_start"]), float(shot["zoom_end"])
    cx, cy = float(shot["center_x"]), float(shot["center_y"])
    if abs(z1-z0) < 0.001:
        crop = "crop=iw/{z}:ih/{z}:max(0,min(iw-iw/{z},(iw-iw/{z})*{cx})):max(0,min(ih-ih/{z},(ih-ih/{z})*{cy}))".format(z=z0,cx=cx,cy=cy)
        return crop + ",scale={}:{}:flags=lanczos,fps={},setsar=1".format(width,height,fps)
    inc = (z1-z0) / max(frames,1)
    z = "min(max({:.6f}+on*{:.10f},1),1.8)".format(z0,inc)
    x = "iw/2-(iw/zoom/2)+({:.6f}-0.5)*(iw-iw/zoom)".format(cx)
    y = "ih/2-(ih/zoom/2)+({:.6f}-0.5)*(ih-ih/zoom)".format(cy)
    return "zoompan=z='{}':x='{}':y='{}':d=1:s={}x{}:fps={}".format(z,x,y,width,height,fps)

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--plan",required=True)
    ap.add_argument("--timeline",required=True)
    ap.add_argument("--output",default="camera_base.mp4")
    ap.add_argument("--ffmpeg",default=shutil.which("ffmpeg"))
    ap.add_argument("--ffprobe",default=shutil.which("ffprobe"))
    ap.add_argument("--keep-shots",action="store_true")
    a=ap.parse_args()
    if not a.ffmpeg or not a.ffprobe:
        ap.error("ffmpeg and ffprobe are required")
    plan=json.loads(Path(a.plan).read_text(encoding="utf-8"))
    errors,warnings=validate(plan)
    if errors:
        ap.error("; ".join(errors))
    timeline=json.loads(Path(a.timeline).read_text(encoding="utf-8"))
    expected_timeline=quantize(plan)
    if (timeline.get("frame_alignment")!="global_boundaries"
            or timeline.get("fps")!=expected_timeline["fps"]
            or timeline.get("duration_frames")!=expected_timeline["duration_frames"]
            or len(timeline.get("shots",[]))!=len(expected_timeline["shots"])):
        ap.error("timeline does not match the validated plan")
    for actual, expected in zip(timeline["shots"], expected_timeline["shots"]):
        for key in ("id","start_frame","end_frame_exclusive","frame_count"):
            if actual.get(key)!=expected.get(key):
                ap.error("timeline shot mismatch: %s.%s"%(expected["id"],key))
    src=Path(plan["source_video"]).expanduser().resolve()
    if not src.is_file():
        ap.error("source_video not found: "+str(src))
    source_info=probe(a.ffprobe,src)
    source_video=next((x for x in source_info["streams"] if x.get("codec_type")=="video"),None)
    source_audio=next((x for x in source_info["streams"] if x.get("codec_type")=="audio"),None)
    if not source_video or not source_audio:
        ap.error("source_video must contain both video and original audio streams")
    source_ratio=source_video["width"]/source_video["height"]
    output_ratio=plan["output"]["width"]/plan["output"]["height"]
    if abs(source_ratio/output_ratio-1.0)>0.03:
        ap.error("source aspect ratio differs from output by more than 3%; normalize/crop the clean cut first to avoid distortion")
    codec=plan["output"].get("video_codec","libx264")
    enc=run([a.ffmpeg,"-hide_banner","-encoders"])
    if codec not in enc.stdout:
        ap.error("requested encoder is not available: "+codec)
    out=Path(a.output).expanduser().resolve()
    out.parent.mkdir(parents=True,exist_ok=True)
    shots_dir=out.parent/"camera_shots"
    shots_dir.mkdir(parents=True,exist_ok=True)
    width,height,fps=plan["output"]["width"],plan["output"]["height"],plan["output"]["fps"]
    rendered=[]
    for item in timeline["shots"]:
        shot=next(s for s in plan["shots"] if s["id"]==item["id"])
        dest=shots_dir/(shot["id"]+".mp4")
        start=item["start_frame"]/fps
        frames=item["frame_count"]
        vf=make_filter(shot,width,height,fps,frames)
        cmd=[a.ffmpeg,"-hide_banner","-y","-ss","%.9f"%start,"-i",str(src),"-an","-vf",vf,
             "-frames:v",str(frames),"-c:v",plan["output"].get("video_codec","libx264")]
        if plan["output"].get("video_codec","libx264")=="libx264":
            cmd += ["-preset","medium","-crf","18"]
        cmd += ["-pix_fmt","yuv420p","-r",str(fps),str(dest)]
        run(cmd)
        media=probe(a.ffprobe,dest)
        stream=next((x for x in media["streams"] if x.get("codec_type")=="video"),None)
        actual=int(stream.get("nb_read_frames",-1)) if stream else -1
        if actual!=frames:
            raise RuntimeError("%s frame mismatch expected=%d actual=%d"%(shot["id"],frames,actual))
        rendered.append(str(dest))
    concat=shots_dir/"concat.txt"
    concat.write_text("".join("file '%s'\n"%Path(p).as_posix().replace("'","'\\''") for p in rendered),encoding="utf-8")
    silent=shots_dir/"camera_video_only.mp4"
    run([a.ffmpeg,"-hide_banner","-y","-f","concat","-safe","0","-i",str(concat),"-c","copy",str(silent)])
    run([a.ffmpeg,"-hide_banner","-y","-i",str(silent),"-i",str(src),"-map","0:v:0","-map","1:a:0","-c:v","copy","-c:a","aac","-b:a","192k","-shortest","-movflags","+faststart",str(out)])
    final=probe(a.ffprobe,out)
    v=next((x for x in final["streams"] if x.get("codec_type")=="video"),None)
    audio=next((x for x in final["streams"] if x.get("codec_type")=="audio"),None)
    frames=int(v.get("nb_read_frames",-1)) if v else -1
    expected=timeline["duration_frames"]
    if frames!=expected:
        raise RuntimeError("camera_base frame mismatch expected=%d actual=%d"%(expected,frames))
    if not audio:
        raise RuntimeError("camera_base lost the original audio stream")
    actual_duration=float(final.get("format",{}).get("duration",0))
    if abs(actual_duration-expected/fps)>(1.0/fps+0.01):
        raise RuntimeError("camera_base duration mismatch expected=%.3f actual=%.3f"%(expected/fps,actual_duration))
    report={"status":"rendered","output":str(out),"source":str(src),"fps":fps,
            "expected_frames":expected,"actual_frames":frames,"frame_alignment":"global_boundaries",
            "shots":len(rendered),"shot_files":rendered,"warnings":warnings}
    (out.parent/"camera-execution-report.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
    if not a.keep_shots:
        for p in rendered:
            Path(p).unlink(missing_ok=True)
    print(json.dumps(report,ensure_ascii=False,indent=2))

if __name__=="__main__":
    main()
