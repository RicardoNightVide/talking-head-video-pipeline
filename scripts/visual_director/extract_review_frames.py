#!/usr/bin/env python3
"""Extract entrance / middle / exit review frames for each planned shot."""
from __future__ import annotations
import argparse, json, shutil, subprocess, sys
from pathlib import Path
from media_tool_resolver import resolve_tool

def run(cmd):
    p=subprocess.run(cmd,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True)
    if p.returncode: raise RuntimeError(p.stderr[-3000:])

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--video",required=True,type=Path)
    ap.add_argument("--plan",required=True,type=Path)
    ap.add_argument("--out-dir",required=True,type=Path)
    ap.add_argument("--ffmpeg",default=None)
    args=ap.parse_args()
    try: ffmpeg=resolve_tool(ffmpeg,args.ffmpeg)
    except FileNotFoundError as exc: raise SystemExit(str(exc))
    plan=json.loads(args.plan.read_text(encoding="utf-8"))
    args.out_dir.mkdir(parents=True,exist_ok=True)
    manifest=[]
    for shot in plan.get("shots",[]):
        start=float(shot["start_sec"]); end=float(shot["end_sec"])
        dur=end-start
        times={"entrance":min(end-.02,start+min(.12,dur*.08)),"middle":(start+end)/2,"exit":max(start+.02,end-min(.12,dur*.08))}
        for label,t in times.items():
            safe="".join(c if c.isalnum() or c in "-_" else "_" for c in str(shot["id"]))
            out=args.out_dir/f"{safe}-{label}-{t:.2f}s.jpg"
            run(["ffmpeg","-hide_banner","-loglevel","error","-ss",f"{t:.3f}","-i",str(args.video),"-frames:v","1","-q:v","2","-y",str(out)])
            manifest.append({"shot_id":shot["id"],"treatment":shot.get("treatment"),"point":label,"time_sec":round(t,3),"file":out.name})
    (args.out_dir/"review-manifest.json").write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding="utf-8")
    try:
        from PIL import Image, ImageDraw
        thumb_w,thumb_h=180,320
        cols=3; rows=(len(manifest)+cols-1)//cols
        sheet=Image.new("RGB",(cols*thumb_w,rows*(thumb_h+34)),"white")
        draw=ImageDraw.Draw(sheet)
        for i,item in enumerate(manifest):
            im=Image.open(args.out_dir/item["file"]).convert("RGB")
            im.thumbnail((thumb_w,thumb_h))
            x=(i%cols)*thumb_w+(thumb_w-im.width)//2
            y=(i//cols)*(thumb_h+34)
            sheet.paste(im,(x,y))
            draw.text(((i%cols)*thumb_w+5,y+thumb_h+4),f"{item['shot_id']} · {item['point']} · {item['time_sec']}s",fill="black")
        sheet.save(args.out_dir/"contact-sheet.jpg",quality=88)
        contact_sheet="contact-sheet.jpg"
    except Exception:
        contact_sheet=None
    print(json.dumps({"status":"pass","frames":len(manifest),"out_dir":str(args.out_dir.resolve()),"contact_sheet":contact_sheet},ensure_ascii=False,indent=2))

if __name__=="__main__":
    try: main()
    except (RuntimeError,ValueError,KeyError,OSError) as exc:
        print(f"ERROR: {exc}",file=sys.stderr);sys.exit(2)
