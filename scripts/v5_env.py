#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""V5 local capability check. Discovery only; does not imply host-agent permission."""
import json, platform, shutil, subprocess, sys, importlib.util
from pathlib import Path

def command(name,args):
    candidates=[shutil.which(name), str(Path.home()/".workbuddy"/"video-pipeline"/"bin"/name)]
    path=next((p for p in candidates if p and Path(p).is_file()),None)
    if not path:
        return {"status":"BLOCKED","path":None}
    try:
        p=subprocess.run([path,*args],capture_output=True,text=True,timeout=8)
        line=(p.stdout or p.stderr).strip().splitlines()
        return {"status":"AVAILABLE" if p.returncode==0 else "BLOCKED","path":path,
                "version":line[0][:180] if line else "","exit_code":p.returncode}
    except Exception as e:
        return {"status":"BLOCKED","path":path,"reason":str(e)[:180]}

def main():
    machine=platform.machine()
    report={"platform":platform.platform(),"machine":machine,
            "architecture_status":"INTEL_X86_64" if machine in ("x86_64","i386","i686") else "OTHER",
            "commands":{"ffmpeg":command("ffmpeg",["-version"]),
                        "ffprobe":command("ffprobe",["-version"]),
                        "node":command("node",["--version"]),
                        "npm":command("npm",["--version"])},
            "python_modules":{m:bool(importlib.util.find_spec(m)) for m in ("faster_whisper","av","PIL")},
            "host_agent_permissions":"UNKNOWN",
            "note":"本脚本只检查当前终端，不能证明豆包会话拥有相同文件或命令权限。"}
    report["status"]="READY" if report["commands"]["ffmpeg"]["status"]=="AVAILABLE" and report["commands"]["ffprobe"]["status"]=="AVAILABLE" else "DEGRADED"
    print(json.dumps(report,ensure_ascii=False,indent=2))
    return 0 if report["status"]=="READY" else 2
if __name__=="__main__":
    raise SystemExit(main())
