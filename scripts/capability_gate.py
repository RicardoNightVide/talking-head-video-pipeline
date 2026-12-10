#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""v4.4 capability gate: distinguish discovered tools from executable local capabilities."""
import argparse, importlib.util, json, os, shutil, subprocess, sys
from pathlib import Path

def command_info(name, args=("--version",)):
    path = shutil.which(name)
    if not path:
        return {"status":"BLOCKED","path":None,"version":None,"reason":"executable_not_found"}
    try:
        p = subprocess.run([path, *args], capture_output=True, text=True, timeout=8)
        output = (p.stdout or p.stderr).strip().splitlines()
        return {"status":"AVAILABLE" if p.returncode == 0 else "BLOCKED",
                "path":path,"version":output[0][:240] if output else "",
                "exit_code":p.returncode}
    except Exception as exc:
        return {"status":"BLOCKED","path":path,"reason":str(exc)[:240]}

def module_info(name):
    try:
        found = importlib.util.find_spec(name) is not None
    except Exception:
        found = False
    return {"status":"AVAILABLE" if found else "BLOCKED",
            "module":name,"reason":None if found else "python_module_not_found"}

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--skill-root", action="append", default=[])
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--output", default="")
    a=ap.parse_args()
    ffmpeg=command_info("ffmpeg",("-version",))
    ffprobe=command_info("ffprobe",("-version",))
    node=command_info("node",("--version",))
    npm=command_info("npm",("--version",))
    hf_candidates=[
        os.environ.get("HYPERFRAMES_BIN",""),
        str(Path.home()/"Library/Application Support/erduo-hyperframes-broll/runtime/node_modules/.bin/hyperframes"),
        shutil.which("hyperframes") or ""
    ]
    hyperframes={"status":"BLOCKED","path":None,"reason":"hyperframes_cli_not_found"}
    for candidate in hf_candidates:
        if candidate and Path(candidate).is_file():
            try:
                p=subprocess.run([candidate,"--version"],capture_output=True,text=True,timeout=12)
                out=(p.stdout or p.stderr).strip().splitlines()
                hyperframes={"status":"AVAILABLE" if p.returncode==0 else "BLOCKED",
                             "path":candidate,"version":out[0][:200] if out else "",
                             "exit_code":p.returncode}
                break
            except Exception as exc:
                hyperframes={"status":"BLOCKED","path":candidate,"reason":str(exc)[:200]}
                break
    roots=[]
    for raw in a.skill_root:
        root=Path(raw).expanduser()
        roots.append({"path":str(root),"exists":root.is_dir(),
                      "skill_md":(root/"SKILL.md").is_file()})
    payload={
      "schema_version":"1.0",
      "host_execution":"UNKNOWN",
      "host_execution_note":"本脚本只能证明当前本地终端环境；不能证明 Doubao/WorkBuddy 当前会话拥有相同权限。",
      "platform":{"system":sys.platform,"python":sys.version.split()[0],"machine":os.uname().machine if hasattr(os,"uname") else "unknown"},
      "commands":{"ffmpeg":ffmpeg,"ffprobe":ffprobe,"node":node,"npm":npm,"hyperframes":hyperframes},
      "python_modules":{m:module_info(m) for m in ("faster_whisper","ctranslate2","av","soundfile","PIL")},
      "asr_policy":{"backend":"faster-whisper","mlx_whisper_required":False,
                    "mlx_whisper_status":"NOT_REQUIRED_INTEL_SAFE"},
      "skill_roots":roots,
      "visual_backends":{"renoise":"NOT_CONFIGURED_UNLESS_HOST_TOOL_CONFIRMED",
                         "erduo_independent_roles":"MUST_BE_CONFIRMED_IN_HOST_SESSION",
                         "wallstreet":"READING_FILES_IS_NOT_EXECUTION"}
    }
    raw=json.dumps(payload,ensure_ascii=False,indent=2)
    if a.output:
        Path(a.output).expanduser().write_text(raw+"\n",encoding="utf-8")
    print(raw)
    return 0 if ffmpeg["status"]=="AVAILABLE" and ffprobe["status"]=="AVAILABLE" else 2

if __name__=="__main__":
    raise SystemExit(main())
