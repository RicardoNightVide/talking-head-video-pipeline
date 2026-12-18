#!/usr/bin/env python3
"""Evidence-based logger for external creative Skill integration.

This tool never discovers or invokes external Skills. The host agent must call the
Skill/tool first, then record the real action and evidence. 'invoked' is rejected
unless a successful exit code and at least one existing evidence/output path exist.
"""
from __future__ import annotations
import argparse
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

MODULES = ("erduo-broll-loop-engineering", "wallstreet-explainer",
           "vibe-knowledge", "video-use")
STATUSES = ("available", "invoked", "skipped", "blocked", "partial")
SCHEMA = "v1"

def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")

def load(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))

def save(path: Path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    tmp.replace(path)

def init(args):
    report = {
        "schema_version": SCHEMA,
        "created_at": now(),
        "updated_at": now(),
        "host": {"software": args.host, "os": args.os_name or os.name,
                 "skill_roots": args.skill_root or []},
        "modules": {m: {"status": "skipped", "skill_path": None, "version": None,
                        "events": [], "outputs": [], "reason": "尚未记录本次任务的真实调用证据"}
                    for m in MODULES},
        "director_coverage": {"shot_count": 0, "camera_fields_complete": False},
        "vibe_assets": {"generated_count": 0, "files": [], "cost_approval": None},
        "erduo_review_loop": {"director": False, "fresh_creator": False,
                              "parent_render": False, "independent_reviewer": False,
                              "targeted_revision": False},
        "degradations": [],
        "overall_status": "not_started"
    }
    save(args.report, report)
    print(json.dumps({"status": "initialized", "report": str(args.report)}, ensure_ascii=False))
    return 0

def record(args):
    report = load(args.report)
    if args.module not in report["modules"]:
        raise SystemExit("Unknown module: " + args.module)
    if args.status not in STATUSES:
        raise SystemExit("Invalid status: " + args.status)
    if args.status in ("skipped", "blocked", "partial") and not args.reason:
        raise SystemExit("skipped / blocked / partial 必须填写 --reason")
    if args.phase and args.module != "erduo-broll-loop-engineering":
        raise SystemExit("--phase 只适用于 erduo-broll-loop-engineering")
    if (args.shot_count is not None or args.camera_fields_complete) and args.module != "wallstreet-explainer":
        raise SystemExit("--shot-count / --camera-fields-complete 只适用于 Wallstreet")
    if args.generated_count is not None and args.module != "vibe-knowledge":
        raise SystemExit("--generated-count 只适用于 Vibe-Knowledge")
    evidence = [Path(x).expanduser() for x in (args.evidence or [])]
    outputs = [Path(x).expanduser() for x in (args.output or [])]
    missing = [str(p) for p in evidence + outputs if not p.exists()]
    if args.status == "invoked" and args.module == "erduo-broll-loop-engineering" and args.phase:
        current_paths = {str(p.resolve()) for p in evidence + outputs}
        prior_phase_paths = set()
        for prior in report["modules"][args.module]["events"]:
            if prior.get("phase") and prior.get("phase") != args.phase:
                prior_phase_paths.update(prior.get("evidence", []))
                prior_phase_paths.update(prior.get("outputs", []))
        reused = sorted(current_paths & prior_phase_paths)
        if reused:
            raise SystemExit("拒绝记录 erduo 阶段证据：不同阶段不能复用同一文件：" + ", ".join(reused))
    if args.status == "invoked":
        if not args.action:
            raise SystemExit("拒绝记录 invoked：必须提供真实执行的 action/tool 命令")
        if args.exit_code != 0:
            raise SystemExit("拒绝记录 invoked：成功退出码必须为 0")
        if not evidence and not outputs:
            raise SystemExit("拒绝记录 invoked：至少提供一个真实存在的 evidence 或 output 文件")
        if missing:
            raise SystemExit("拒绝记录 invoked：证据/产物文件不存在：" + ", ".join(missing))
    event = {
        "timestamp": now(), "status": args.status, "phase": args.phase, "action": args.action,
        "exit_code": args.exit_code, "skill_path": args.skill_path,
        "version": args.version, "evidence": [str(p.resolve()) for p in evidence],
        "outputs": [str(p.resolve()) for p in outputs], "reason": args.reason
    }
    module = report["modules"][args.module]
    module["events"].append(event)
    if args.skill_path: module["skill_path"] = args.skill_path
    if args.version: module["version"] = args.version
    if args.status == "invoked" and args.exit_code == 0 and not missing:
        module["status"] = "invoked"
        module["outputs"] = sorted(set(module["outputs"] + event["outputs"]))
        if args.module == "wallstreet-explainer" and args.shot_count is not None:
            module["shot_count"] = args.shot_count
            module["camera_fields_complete"] = bool(args.camera_fields_complete)
            report["director_coverage"] = {"shot_count": args.shot_count,
                "camera_fields_complete": bool(args.camera_fields_complete)}
        if args.module == "vibe-knowledge" and args.generated_count is not None:
            module["generated_count"] = args.generated_count
            report["vibe_assets"] = {"generated_count": args.generated_count,
                "files": event["outputs"], "cost_approval": args.cost_approval}
        if args.module == "erduo-broll-loop-engineering" and args.phase:
            if args.phase in report["erduo_review_loop"]:
                report["erduo_review_loop"][args.phase] = True
    else:
        module["status"] = args.status
        if args.reason: module["reason"] = args.reason
    report["updated_at"] = now()
    save(args.report, report)
    print(json.dumps({"status": module["status"], "module": args.module,
                      "event_count": len(module["events"])}, ensure_ascii=False))
    return 0

def finalize(args):
    report = load(args.report)
    modules = report["modules"]
    loop = report["erduo_review_loop"]
    required_loop = all(loop.get(k) is True for k in
                        ("director", "fresh_creator", "parent_render",
                         "independent_reviewer", "targeted_revision"))
    wallstreet_ok = (modules["wallstreet-explainer"]["status"] == "invoked"
                     and report["director_coverage"].get("camera_fields_complete") is True
                     and report["director_coverage"].get("shot_count", 0) > 0)
    erduo_ok = modules["erduo-broll-loop-engineering"]["status"] == "invoked" and required_loop
    # A later successful retry must not erase a prior blocked/partial stage.
    # Keep the entire task history fail-closed rather than trusting only the latest status.
    hard_block = any(
        m["status"] in ("partial", "blocked")
        or any(e.get("status") in ("partial", "blocked") for e in m.get("events", []))
        for m in modules.values()
    )
    unresolved = any(
        m["status"] == "available"
        or (m["status"] == "skipped" and not any(e.get("status") == "skipped" for e in m["events"]))
        for m in modules.values())
    if erduo_ok and wallstreet_ok and not hard_block and not unresolved:
        overall = "full"
    elif any(m["events"] for m in modules.values()):
        overall = "partial"
    else:
        overall = "not_started"
    report["overall_status"] = overall
    report["finalized_at"] = now()
    if args.degradation:
        report["degradations"].extend(args.degradation)
    save(args.report, report)
    print(json.dumps({"overall_status": overall, "report": str(args.report),
                      "modules": {k:v["status"] for k,v in report["modules"].items()}},
                     ensure_ascii=False, indent=2))
    return 0

def main():
    ap = argparse.ArgumentParser(description=__doc__)
    sub = ap.add_subparsers(dest="command", required=True)
    p = sub.add_parser("init")
    p.add_argument("--report", type=Path, required=True)
    p.add_argument("--host", choices=("doubao", "workbuddy", "unknown"), required=True)
    p.add_argument("--os-name")
    p.add_argument("--skill-root", action="append")
    p.set_defaults(func=init)
    p = sub.add_parser("record")
    p.add_argument("--report", type=Path, required=True)
    p.add_argument("--module", choices=MODULES, required=True)
    p.add_argument("--status", choices=STATUSES, required=True)
    p.add_argument("--action")
    p.add_argument("--exit-code", type=int)
    p.add_argument("--skill-path")
    p.add_argument("--version")
    p.add_argument("--evidence", action="append")
    p.add_argument("--output", action="append")
    p.add_argument("--reason")
    p.add_argument("--phase", choices=("director","fresh_creator","parent_render","independent_reviewer","targeted_revision"))
    p.add_argument("--shot-count", type=int)
    p.add_argument("--camera-fields-complete", action="store_true")
    p.add_argument("--generated-count", type=int)
    p.add_argument("--cost-approval")
    p.set_defaults(func=record)
    p = sub.add_parser("finalize")
    p.add_argument("--report", type=Path, required=True)
    p.add_argument("--degradation", action="append")
    p.set_defaults(func=finalize)
    args = ap.parse_args()
    try:
        return args.func(args)
    except (OSError, ValueError, KeyError, json.JSONDecodeError) as exc:
        print("ERROR: " + str(exc), file=sys.stderr)
        return 2

if __name__ == "__main__":
    raise SystemExit(main())
