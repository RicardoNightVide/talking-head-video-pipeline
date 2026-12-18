#!/usr/bin/env python3
"""Safely transfer subject-analysis regions into a V6 shot plan.

A failed or uncertain analysis never fabricates subject coordinates. It clears
protected regions so overlay/split validation fails closed while speaker, pip,
cover and cutaway can still be planned where appropriate.
"""
from __future__ import annotations
import argparse
import json
from pathlib import Path

def main() -> int:
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--plan",required=True,type=Path)
    ap.add_argument("--analysis",required=True,type=Path)
    ap.add_argument("--out",required=True,type=Path)
    args=ap.parse_args()
    plan=json.loads(args.plan.read_text(encoding="utf-8"))
    analysis=json.loads(args.analysis.read_text(encoding="utf-8"))
    project=plan.get("project")
    if not isinstance(project,dict):
        raise SystemExit("plan.project must be an object")
    expected=Path(str(project.get("source_file",""))).expanduser()
    actual=Path(str(analysis.get("source_file",""))).expanduser()
    if expected and not expected.is_absolute(): expected=(args.plan.parent/expected).resolve()
    if actual and not actual.is_absolute(): actual=(Path.cwd()/actual).resolve()
    if expected and actual and expected.resolve()!=actual.resolve():
        raise SystemExit(f"Source mismatch: plan={expected} analysis={actual}")
    failed=analysis.get("status")=="fail" or not isinstance(analysis.get("subject_regions"),list)
    duration=float(project.get("duration_sec",0) or 0)
    analyzed_duration=float(analysis.get("duration_sec",0) or 0)
    canvas=project.get("canvas")
    analyzed_canvas=analysis.get("canvas")
    if not failed and abs(duration-analyzed_duration)>0.15:
        raise SystemExit(f"Duration mismatch: plan={duration:.3f}s analysis={analyzed_duration:.3f}s")
    if not failed and canvas!=analyzed_canvas:
        raise SystemExit(f"Canvas mismatch: plan={canvas} analysis={analyzed_canvas}")
    project["subject_regions"]=[] if failed else analysis["subject_regions"]
    args.out.parent.mkdir(parents=True,exist_ok=True)
    args.out.write_text(json.dumps(plan,ensure_ascii=False,indent=2),encoding="utf-8")
    report={"status":"fail_closed" if failed else ("review_required" if analysis.get("review_required") else "pass"),
            "regions_applied":len(project["subject_regions"]),
            "overlay_policy":analysis.get("overlay_policy","fail-closed: no verified subject analysis"),
            "review_required":bool(analysis.get("review_required",True)) if not failed else True,
            "output_plan":str(args.out.resolve())}
    args.out.with_suffix(".subject-merge-report.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
    print(json.dumps(report,ensure_ascii=False,indent=2))
    return 0

if __name__=="__main__":
    raise SystemExit(main())
