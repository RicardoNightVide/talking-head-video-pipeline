#!/usr/bin/env python3
"""口播视频流水线 · 环境自检（Step 0 必跑）

用法:
    python3 check_env.py            人类可读摘要
    python3 check_env.py --json     机器可读 JSON，供上层按绝对路径调用

约束:
- 纯标准库，无第三方依赖
- 只读：不联网、不安装、不修改任何文件
- 输出每个组件的真实绝对路径，上层直接用这些路径调用，不依赖 PATH
- 跨平台: macOS / Linux / Windows

退出码: 0 = 全链路就绪, 1 = 降级可用（仅阶段 A）, 2 = 阻塞
"""
from __future__ import annotations

import json
import os
import platform
import re
import shutil
import subprocess
import sys
from pathlib import Path

HOME = Path.home()
SYSTEM = platform.system().lower()
IS_WIN = SYSTEM == "windows"

_env_root = os.environ.get("VIDEO_PIPELINE_HOME")
ROOT = Path(_env_root).expanduser() if _env_root else HOME / ".workbuddy" / "video-pipeline"
BIN = ROOT / "bin"
VENV_BIN = ROOT / "venv" / ("Scripts" if IS_WIN else "bin")
MODELS = ROOT / "models"
REPOS = ROOT / "repos"
ERDUO_REPO = REPOS / "erduo"
SKILLS = HOME / ".workbuddy" / "skills"
AGENT_SKILLS = HOME / ".agents" / "skills"
DOUBAO_SKILLS = HOME / "Library" / "Application Support" / "Doubao" / "Default" / ".doubao" / "agent_mode" / "workspace" / ".user_skills" if SYSTEM == "darwin" else HOME / ".doubao" / "agent_mode" / "workspace" / ".user_skills"
EXTRA_SKILL_ROOTS = [HOME / ".claude" / "skills", HOME / ".codex" / "skills", DOUBAO_SKILLS]

if SYSTEM == "darwin":
    ERDUO_APP = HOME / "Library" / "Application Support" / "erduo-hyperframes-broll"
elif IS_WIN:
    ERDUO_APP = Path(os.environ.get("APPDATA", str(HOME / "AppData" / "Roaming"))) / "erduo-hyperframes-broll"
else:
    ERDUO_APP = HOME / ".local" / "share" / "erduo-hyperframes-broll"

AUTO_EDITOR_SKILLS = [
    "auto-editor", "auto-editor-effects", "auto-editor-export",
    "auto-editor-transcribe", "auto-editor-transitions",
]
# 与 erduo 安装器 lib.mjs 的 HYPERFRAMES_SKILL_NAMES 完全一致（pinned 8 个）。
# 注意第 8 个是 media-use，名字里没有 "hyperframes"，旧版按前缀计数会漏掉它。
HYPERFRAMES_PINNED_SKILLS = [
    "hyperframes", "hyperframes-animation", "hyperframes-cli",
    "hyperframes-core", "hyperframes-creative", "hyperframes-keyframes",
    "hyperframes-registry", "media-use",
]
ERDUO_STAGES = [
    "broll-director", "broll-assets", "broll-onboarding", "broll-runtime-plan",
    "broll-render", "broll-shot-export", "broll-master-build",
    "broll-master-integrate", "broll-remotion-build", "broll-remotion-render",
    "broll-remotion-integrate", "broll-hybrid-render", "broll-hybrid-integrate",
]
ERDUO_PROJECT_SKILLS = ["erduo-broll-loop-engineering"]
ERDUO_ROLE_FILES = [
    "SKILL.md",
    "references/lean-production.md",
    "references/creative-director.md",
    "references/creative-creator.md",
    "references/creative-reviewer.md",
    "references/lean-visual-direction.md",
    "references/motion-patterns.md",
    "references/safe-execution.md",
    "scripts/prepare-creative-task.mjs",
]
MODEL_PRIORITY = ("large-v3-turbo", "large-v3", "medium", "small", "tiny")


def exe(name: str) -> str:
    return name + ".exe" if IS_WIN else name


def run(cmd, timeout: int = 8):
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        lines = (p.stdout or p.stderr or "").strip().splitlines()
        return p.returncode, (lines[0].strip()[:140] if lines else "")
    except Exception as exc:
        return -1, str(exc)[:120]


def comp(ok, path=None, version="", note=""):
    return {"ok": bool(ok), "path": path, "version": version, "note": note}


def find_bin(name, extra=(), version_args=("-version",)):
    for candidate in extra:
        candidate = Path(candidate)
        if candidate.is_file():
            rc, version = run([str(candidate), *version_args])
            if rc != 0:
                return comp(False, str(candidate), version,
                            "可执行文件存在但无法运行（可能仍在安装中）")
            return comp(True, str(candidate), version)
    found = shutil.which(name) or shutil.which(exe(name))
    if found:
        rc, version = run([found, *version_args])
        if rc != 0:
            return comp(False, found, version, "可执行文件存在但无法运行")
        return comp(True, found, version)
    return comp(False, note="未找到可执行文件")


def check_transcribe():
    python = VENV_BIN / exe("python")
    python = str(python) if python.is_file() else sys.executable
    code = (
        "import json, faster_whisper, ctranslate2, av;"
        "major = int(str(av.__version__).split('.')[0]);"
        "print(json.dumps({'fw': faster_whisper.__version__, "
        "'ct2': ctranslate2.__version__, 'av': av.__version__, "
        "'av_ok': major < 19}))"
    )
    rc, out = run([python, "-c", code], timeout=25)
    if rc != 0:
        return comp(False, python, note="faster-whisper / ctranslate2 / av 未就绪")
    try:
        info = json.loads(out)
    except Exception:
        info = {}
    note = ""
    if info.get("av_ok") is False:
        note = "PyAV >= 19 已移除 metadata_errors，转写必须走内置兼容补丁的 transcribe_local.py"
    return comp(True, python, "faster-whisper {} / av {}".format(
        info.get("fw", "?"), info.get("av", "?")), note)


def check_model():
    """只认 models/<name>/model.bin 的标准 CT2 目录。

    历史坑：曾把 ~/.cache/huggingface/hub/models--* 缓存目录报成可用模型，
    但那是 HF 快照结构（blobs/snapshots），不是 CT2 模型目录，直接传给
    WhisperModel / --model-dir 会加载失败 —— 属于"报 ready 但转写必失败"。
    """
    for name in MODEL_PRIORITY:
        folder = MODELS / name
        if (folder / "model.bin").is_file():
            size_mb = (folder / "model.bin").stat().st_size / 1024 / 1024
            note = "" if name == "large-v3-turbo" else "非推荐模型，中文准确率下降，精修判断需更保守"
            return comp(True, str(folder), "{} ({:.0f} MB)".format(name, size_mb), note)
    hub = HOME / ".cache" / "huggingface" / "hub"
    if hub.is_dir() and list(hub.glob("models--*whisper*")):
        return comp(False, note="仅有 HF 缓存快照，不能直接用；跑 setup_model.py 落到 models/")
    return comp(False, note="未找到 Whisper 模型；跑 scripts/setup_model.py --model large-v3-turbo")


def check_node():
    result = find_bin("node", [ROOT / "node" / "bin" / exe("node")], ("--version",))
    if result["ok"]:
        match = re.search(r"v?(\d+)\.(\d+)\.(\d+)", result["version"])
        if match and tuple(int(x) for x in match.groups()) < (22, 20, 0):
            result["ok"] = False
            result["note"] = "版本低于 erduo 要求的 22.20.0"
    return result


def check_browser():
    candidates = []
    env_path = os.environ.get("HYPERFRAMES_BROWSER_PATH")
    if env_path:
        candidates.append(Path(env_path))
    if SYSTEM == "darwin":
        candidates += [
            Path("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"),
            Path("/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge"),
            Path("/Applications/Chromium.app/Contents/MacOS/Chromium"),
        ]
    elif IS_WIN:
        base = os.environ.get("PROGRAMFILES(X86)") or os.environ.get("PROGRAMFILES") or ""
        candidates += [
            Path(base) / "Microsoft" / "Edge" / "Application" / "msedge.exe",
            Path(base) / "Google" / "Chrome" / "Application" / "chrome.exe",
        ]
    for candidate in candidates:
        if candidate.is_file():
            return comp(True, str(candidate), candidate.name)
    for name in ("google-chrome", "chromium", "chromium-browser", "microsoft-edge"):
        found = shutil.which(name)
        if found:
            return comp(True, found, name)
    return comp(False, note="未找到浏览器；设置 HYPERFRAMES_BROWSER_PATH 或安装 Chrome/Edge")


def check_vision_runtime():
    """Optional V6 subject detector runtime; never blocks Stage A/B."""
    python = ROOT / "vision-venv" / ("Scripts" if IS_WIN else "bin") / exe("python")
    if not python.is_file():
        return comp(False, note="可选人物检测环境未安装；首次使用运行 scripts/visual_director/setup_vision_env.py")
    code = (
        "import cv2,numpy; from pathlib import Path; "
        "p=Path(cv2.data.haarcascades)/'haarcascade_frontalface_alt2.xml'; "
        "c=cv2.CascadeClassifier(str(p)); "
        "assert p.is_file() and not c.empty(); "
        "print('OpenCV '+cv2.__version__+' / NumPy '+numpy.__version__+' / Haar OK')"
    )
    try:
        p = subprocess.run([str(python), "-c", code], capture_output=True, text=True, timeout=12)
        detail = (p.stdout or p.stderr or "").strip().splitlines()
        message = detail[0][:160] if detail else ""
        return comp(p.returncode == 0, str(python), message,
                    "" if p.returncode == 0 else (message or "人物检测环境导入或 Haar 级联加载失败"))
    except Exception as exc:
        return comp(False, str(python), note=str(exc)[:160])


def check_hyperframes():
    package = ERDUO_APP / "runtime" / "node_modules" / "hyperframes" / "package.json"
    if package.is_file():
        try:
            version = json.loads(package.read_text(encoding="utf-8")).get("version", "?")
        except Exception:
            version = "?"
        return comp(True, str(package.parent), "hyperframes {}".format(version))
    return comp(False, note="未找到固定 HyperFrames runtime")


def valid_skill_dir(item):
    """技能目录必须真实可用：目录存在、软链接未断、且根层有 SKILL.md。

    历史坑：断掉的软链接 is_symlink() 仍为 True，仅凭 is_dir()/is_symlink()
    会把死链当成"已安装"，自检报 ready 但实际渲染时加载不到技能。
    """
    try:
        # exists() 会跟随软链接；死链返回 False
        if not item.exists() or not item.is_dir():
            return False
        return (item / "SKILL.md").is_file()
    except OSError:
        return False


def skill_dirs():
    found = {}
    for root in (SKILLS, AGENT_SKILLS, *EXTRA_SKILL_ROOTS):
        if not root.is_dir():
            continue
        try:
            entries = list(root.iterdir())
        except OSError:
            continue
        for item in entries:
            if item.name not in found and valid_skill_dir(item):
                found[item.name] = str(item)
    return found


def check_group(names, label):
    found = skill_dirs()
    missing = [name for name in names if name not in found]
    note = "缺失: " + ", ".join(missing) if missing else ""
    return comp(not missing, None, "{}/{} {}".format(
        len(names) - len(missing), len(names), label), note)


def check_video_use():
    found = skill_dirs()
    path = found.get("video-use")
    if not path:
        return comp(False, note="未安装 video-use")
    helpers = Path(path) / "helpers"
    pack = helpers / "pack_transcripts.py"
    timeline = helpers / "timeline_view.py"
    count = len(list(helpers.glob("*.py"))) if helpers.is_dir() else 0
    ok = pack.is_file()
    note = "" if ok else "缺少 pack_transcripts.py；本地 Whisper 结果无法走兼容打包接口"
    detail = "{} 个 helper · pack_transcripts={} · timeline_view={}".format(
        count, "ok" if pack.is_file() else "missing", "ok" if timeline.is_file() else "missing")
    return comp(ok, path, detail, note)


def check_named_skill(name, label):
    found = skill_dirs()
    path = found.get(name)
    return comp(bool(path), path, label if path else "",
                "" if path else "未检测到 {}；对应模块不能报告为已调用".format(name))


def check_erduo_parent_skill():
    found = skill_dirs()
    path = found.get("erduo-broll-loop-engineering")
    if not path:
        return comp(False, note="未安装 erduo 父 Skill")
    missing = [rel for rel in ERDUO_ROLE_FILES if not (Path(path) / rel).is_file()]
    detail = "父 Skill + {}/{} 当前角色文件".format(len(ERDUO_ROLE_FILES) - len(missing), len(ERDUO_ROLE_FILES))
    return comp(not missing, path, detail,
                "缺失: " + ", ".join(missing) if missing else "")


def check_legacy_erduo_stages():
    found = skill_dirs()
    present = [name for name in ERDUO_STAGES if name in found]
    note = "legacy/read-only；v1.1.1 新创作接力不加载这些旧 stage" if present else "未安装旧 stage；v1.1.1 父 Skill 角色文件是新流程必需项"
    return comp(True, None, "{}/{} legacy stages detected".format(len(present), len(ERDUO_STAGES)), note)


def check_official_skills():
    """按安装器 pinned 名单精确校验 8 个（含名字不含 hyperframes 的 media-use）。"""
    found = skill_dirs()
    missing = [n for n in HYPERFRAMES_PINNED_SKILLS if n not in found]
    ok = not missing
    return comp(ok, None, "{}/{} pinned".format(
        len(HYPERFRAMES_PINNED_SKILLS) - len(missing), len(HYPERFRAMES_PINNED_SKILLS)),
        "缺失: " + ", ".join(missing) if missing else "")


def build_report():
    components = {
        "ffmpeg": find_bin("ffmpeg", [BIN / exe("ffmpeg")]),
        "ffprobe": find_bin("ffprobe", [BIN / exe("ffprobe")]),
        "auto_editor": find_bin("auto-editor", [VENV_BIN / exe("auto-editor")], ("--version",)),
        "transcribe_python": check_transcribe(),
        "whisper_model": check_model(),
        "node": check_node(),
        "browser": check_browser(),
        "hyperframes_runtime": check_hyperframes(),
        "vision_runtime": check_vision_runtime(),
        "erduo_repo": comp(
            (ERDUO_REPO / "scripts" / "install.mjs").is_file(), str(ERDUO_REPO),
            note="" if (ERDUO_REPO / "scripts" / "install.mjs").is_file() else "erduo 仓库未部署"),
        "erduo_parent_skill": check_erduo_parent_skill(),
        "erduo_legacy_stages": check_legacy_erduo_stages(),
        "wallstreet_explainer": check_named_skill("wallstreet-explainer", "Wallstreet 导演模块"),
        "vibe_knowledge": check_named_skill("vibe-knowledge", "Vibe-Knowledge 视觉资产模块"),
        "pipeline_skill": check_group(["talking-head-video-pipeline"], "本技能"),
        "auto_editor_skills": check_group(AUTO_EDITOR_SKILLS, "auto-editor 技能"),
        "video_use": check_video_use(),
        "erduo_project_skills": check_group(ERDUO_PROJECT_SKILLS, "erduo 父 Skill"),
        "hyperframes_official_skills": check_official_skills(),
    }

    stage_a_keys = ["ffmpeg", "ffprobe", "auto_editor", "transcribe_python", "whisper_model"]
    # 旧版漏了 hyperframes_official_skills / video_use / auto_editor_skills：
    # 官方 8 个技能全断链时 stage_b 仍报 ready，渲染时才炸。
    stage_b_keys = [
        "node", "browser", "hyperframes_runtime",
        "erduo_parent_skill", "hyperframes_official_skills",
        "auto_editor_skills",
    ]
    missing_a = [key for key in stage_a_keys if not components[key]["ok"]]
    missing_b = [key for key in stage_b_keys if not components[key]["ok"]]
    stage_a = "ready" if not missing_a else "blocked"
    stage_b = "ready" if not missing_b else "degraded"

    if stage_a == "ready" and stage_b == "ready":
        overall = "ready"
    elif stage_a == "ready":
        overall = "degraded"
    else:
        overall = "blocked"

    commands = {}
    for key, value in components.items():
        if value["ok"] and value["path"]:
            commands[key] = value["path"]
    commands["skills_root"] = str(SKILLS)
    commands["skill_roots_checked"] = [str(SKILLS), str(AGENT_SKILLS), *[str(p) for p in EXTRA_SKILL_ROOTS]]
    commands["pipeline_home"] = str(ROOT)
    if components["erduo_parent_skill"]["ok"]:
        commands["erduo_skill"] = components["erduo_parent_skill"]["path"]
        commands["erduo_task_preparer"] = str(Path(components["erduo_parent_skill"]["path"]) / "scripts" / "prepare-creative-task.mjs")

    # 新会话不会继承上次 export 的环境变量。渲染前必须显式设置，
    # 否则 HyperFrames 找不到浏览器 / 会尝试外发遥测。
    browser = components["browser"].get("path")
    env_exports = []
    if browser:
        env_exports.append('export HYPERFRAMES_BROWSER_PATH="{}"'.format(browser))
    env_exports.append('export HYPERFRAMES_NO_TELEMETRY=1')
    env_exports.append('export PATH="{}:{}:$PATH"'.format(BIN, VENV_BIN))
    env_exports.append('export VIDEO_PIPELINE_HOME="{}"'.format(ROOT))

    # 主动扫描死链：断掉的软链接不算"已安装"，且要明确报出来
    broken_links = []
    for root in (SKILLS, AGENT_SKILLS, *EXTRA_SKILL_ROOTS):
        if not root.is_dir():
            continue
        try:
            for item in root.iterdir():
                if item.is_symlink() and not item.exists():
                    broken_links.append(str(item))
        except OSError:
            pass

    hints = []
    if broken_links:
        hints.append("发现 {} 个断链技能（指向已删除目录）: {}".format(
            len(broken_links), ", ".join(broken_links[:8])))
    if env_exports:
        hints.append("进入阶段 B 渲染前先执行 env_exports 里的 export 语句（新会话不会继承上次设置）")
    if missing_a:
        hints.append("阶段 A 阻塞，缺失: " + ", ".join(missing_a) + "。先按 references/environment.md 补齐，不要盲目往下跑。")
    if missing_b:
        hints.append("阶段 B 未就绪，缺失: " + ", ".join(missing_b) + "。仍可只跑阶段 A（剪干净版 + SRT）。")
    if components["transcribe_python"]["note"]:
        hints.append("转写环境提示: " + components["transcribe_python"]["note"])
    if not components["hyperframes_official_skills"]["ok"]:
        hints.append("官方 HyperFrames Skill 数量不足，渲染前确认 stages 能加载。")
    if not components["wallstreet_explainer"]["ok"]:
        hints.append("未检测到 Wallstreet Skill：不能声称本次调用了 Wallstreet 原生导演模块。")
    if not components["vibe_knowledge"]["ok"]:
        hints.append("未检测到 Vibe-Knowledge Skill：不能声称本次调用了 Vibe-Knowledge 图片/分层资产生成。")
    if not components["erduo_parent_skill"]["ok"]:
        hints.append("未检测到 erduo 父 Skill 或其当前角色文件：阶段 B 不能声称由 erduo 主引擎执行。")
    hints.append("stage_b=ready 只代表本地渲染工具链与 Skill 文件就绪，不证明宿主能启动 erduo 独立上下文、Vibe 生图后端可用或最终画面审美通过。")
    if not components["video_use"]["ok"]:
        hints.append("video-use 的 pack_transcripts.py 不可用：跳过转写打包辅助，但不阻断主渲染链。")

    creative_modules = {
        "status": "all_skill_files_found" if all(components[k]["ok"] for k in ("erduo_parent_skill", "wallstreet_explainer", "vibe_knowledge", "video_use")) else "partial",
        "verification_scope": "skill/helper file presence only; host delegation, image-generation backend, real invocation and rendered visual quality require runtime acceptance",
        "erduo": components["erduo_parent_skill"],
        "wallstreet": components["wallstreet_explainer"],
        "vibe_knowledge": components["vibe_knowledge"],
        "video_use": components["video_use"],
    }

    return {
        "os": SYSTEM,
        "arch": platform.machine(),
        "pipeline_home": str(ROOT),
        "status": overall,
        "stage_a": stage_a,
        "stage_b": stage_b,
        "missing_stage_a": missing_a,
        "missing_stage_b": missing_b,
        "components": components,
        "creative_modules": creative_modules,
        "commands": commands,
        "env_exports": env_exports,
        "broken_skill_links": broken_links,
        "hints": hints,
    }


def print_human(report):
    print("口播视频流水线 · 环境自检")
    print("系统: {} {}   根目录: {}".format(report["os"], report["arch"], report["pipeline_home"]))
    print("-" * 68)
    for key, value in report["components"].items():
        mark = "OK  " if value["ok"] else "MISS"
        detail = value["version"] or value["note"] or "-"
        print("{:<4} {:<28} {}".format(mark, key, detail[:80]))
    print("-" * 68)
    print("阶段 A (剪辑/转写): {:<10} 阶段 B (动效包装): {}".format(
        report["stage_a"], report["stage_b"]))
    print("总体: {}".format(report["status"]))
    if report.get("broken_skill_links"):
        print("断链技能: {} 个".format(len(report["broken_skill_links"])))
        for link in report["broken_skill_links"][:8]:
            print("  ! " + link)
    for hint in report["hints"]:
        print("  - " + hint)
    print()
    print("可用命令绝对路径 (--json 的 commands 字段):")
    for key, value in report["commands"].items():
        print("  {:<24} {}".format(key, value))
    print()
    print("渲染前必须设置的环境变量 (--json 的 env_exports 字段):")
    for line in report.get("env_exports", []):
        print("  " + line)


def write_env_file(path, lines):
    """把 env_exports 落成可直接 source 的 shell 文件（v3.8）。"""
    path = os.path.abspath(os.path.expanduser(path))
    parent = os.path.dirname(path)
    if parent and not os.path.isdir(parent):
        os.makedirs(parent)
    with open(path, "w", encoding="utf-8") as fh:
        fh.write("# 口播视频流水线 · 环境变量（由 check_env.py --write-env 生成，可重复覆盖）\n")
        fh.write("# 用法: source {}\n".format(path))
        for line in lines:
            fh.write(line + "\n")
    return path


def main():
    report = build_report()
    if "--json" in sys.argv:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        print_human(report)

    # v3.8: --write-env <path> 落盘环境变量，解决「新会话不继承」
    if "--write-env" in sys.argv:
        idx = sys.argv.index("--write-env")
        if idx + 1 >= len(sys.argv):
            sys.stderr.write("--write-env 需要一个路径参数\n")
            return 2
        target = write_env_file(sys.argv[idx + 1], report.get("env_exports", []))
        sys.stderr.write("已写入环境文件: {}\n".format(target))

    return {"ready": 0, "degraded": 1, "blocked": 2}[report["status"]]


if __name__ == "__main__":
    sys.exit(main())
