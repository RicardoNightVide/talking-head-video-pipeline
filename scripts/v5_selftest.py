#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Offline V5 package self-test; standard library only."""
import json
import py_compile
import subprocess
import sys
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
REQUIRED=["SKILL.md","README.md","VERSION","CHANGELOG.md",
          "references/shortform-workflow.md","references/jinchenma-adaptation.md",
          "references/visual-direction.md","references/intel-mac.md","references/capability-adapters.md","references/mainland-network.md",
          "scripts/v5_plan.py","scripts/v5_camera.py","scripts/v5_env.py","examples/shot-plan.example.json"]
def main():
    missing=[p for p in REQUIRED if not (ROOT/p).is_file()]
    compile_errors=[]
    for p in (ROOT/"scripts").glob("*.py"):
        try:
            py_compile.compile(str(p),doraise=True,cfile="/tmp/v5_"+p.name+"c")
        except Exception as e:
            compile_errors.append({"file":str(p.relative_to(ROOT)),"error":str(e)})
    plan=json.loads((ROOT/"examples/shot-plan.example.json").read_text(encoding="utf-8"))
    p=subprocess.run([sys.executable,str(ROOT/"scripts/v5_plan.py"),"--self-test"],capture_output=True,text=True)
    camera=subprocess.run([sys.executable,str(ROOT/"scripts/v5_camera.py"),"--help"],capture_output=True,text=True)
    result={"version":(ROOT/"VERSION").read_text().strip(),"missing":missing,
            "compile_errors":compile_errors,"plan_selftest_exit":p.returncode,
            "camera_cli_help_exit":camera.returncode,
            "plan_selftest_output":p.stdout.strip(),
            "status":"pass" if not missing and not compile_errors and p.returncode==0 and camera.returncode==0 else "fail"}
    print(json.dumps(result,ensure_ascii=False,indent=2))
    return 0 if result["status"]=="pass" else 1
if __name__=="__main__":
    raise SystemExit(main())
