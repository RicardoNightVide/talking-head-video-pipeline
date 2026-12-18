#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""包自检 / 安装校验（v3.8 新增）

只读、离线、纯标准库。回答一个问题：**这份安装是不是完整的、可用的、没被改坏的。**

和 check_env.py 的分工：
  - check_env.py 看「机器」（ffmpeg / auto-editor / Whisper / HyperFrames 在不在）
  - selftest.py  看「包」（文件齐不齐、脚本能不能编译、模板过不过门禁、文档引用有没有断）

用法：
  python3 scripts/selftest.py            # 人类可读
  python3 scripts/selftest.py --json     # 机器可读，fail 退出码 1
  python3 scripts/selftest.py --require-ready   # 额外要求 check_env 为 ready
  python3 scripts/selftest.py --skip-env        # 只校验包本身，不碰环境（换机前可跑）

退出码：0 通过 / 1 失败
"""
import argparse
import json
import os
import py_compile
import re
import shutil
import subprocess
import sys
import tempfile

SKILL_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPTS = os.path.join(SKILL_DIR, "scripts")
REFS = os.path.join(SKILL_DIR, "references")
TEMPLATES = os.path.join(REFS, "templates", "broll")

REQUIRED_FILES = [
    "SKILL.md",
    "VERSION",
    "CHANGELOG.md",
    "scripts/check_env.py",
    "scripts/preflight_composition.py",
    "scripts/qc_gate.py",
    "scripts/transcribe_local.py",
    "scripts/setup_model.py",
    "scripts/probe_segments.py",
    "scripts/render_edl_template.py",
    "scripts/build_srt_template.py",
    "scripts/selftest.py",
    "scripts/skill_integration_report.py",
    "references/skill-integration-reporting.md",
    "scripts/visual_director/srt_to_ass.py",
    "references/environment.md",
    "references/pipeline-stage-a.md",
    "references/pipeline-stage-b.md",
    "references/stage-b-rendering.md",
    "references/broll-variety.md",
    "references/director-patterns.md",
    "references/viral-editing-director.md",
    "references/duration-profiles.md",
    "references/agent-compatibility.md",
    "references/skill-integration-contract.md",
    "references/mainland-network.md",
    "references/transition-recipes.md",
    "schemas/director-plan.schema.json",
    "examples/director-plan.example.json",
    "scripts/validate_director_plan.py",
    "scripts/visual_director/media_tool_resolver.py",
    "scripts/visual_director/selftest.py",
    "scripts/visual_director/execute_camera.py",
    "scripts/visual_director/camera_smoke_test.py",
    "scripts/visual_director/extract_review_frames.py",
    "scripts/visual_director/analyze_subject.py",
    "scripts/visual_director/setup_vision_env.py",
    "scripts/visual_director/render_visual_timeline.py",
    "scripts/visual_director/smoke_test_render.py",
    "scripts/visual_director/apply_subject_analysis.py",
    "scripts/visual_director/render_knowledge_scene.py",
    "v6/references/subject-detection-runtime.md",
    "scripts/visual_director/validate_shot_plan.py",
    "scripts/visual_director/validate_knowledge_scene.py",
    "v6/schemas/shot-plan.schema.json",
    "v6/schemas/knowledge-scene.schema.json",
    "v6/examples/shot-plan.example.json",
    "v6/examples/knowledge-scene.example.json",
    "v6/references/director-rules.md",
    "v6/references/knowledge-visuals.md",
    "v6/templates/paper-cut-task-breakdown.html",
    "references/cost-control.md",
    "references/pitfalls.md",
    "references/troubleshooting.md",
    "references/upgrade-options.md",
    "references/templates/broll/shot1.html",
    "references/templates/broll/shot8.html",
    "references/templates/broll/shot9.html",
    "references/templates/broll/shot10.html",
]

TEMPLATE_FILES = ["shot1.html", "shot2.html", "shot3.html", "shot4.html",
                  "shot5.html", "shot6.html", "shot7.html", "shot8.html",
                  "shot9.html", "shot10.html", "decision.html"]


def _result(name, ok, detail, error=None):
    return {"check": name, "ok": bool(ok), "detail": detail, "error": error}


def check_files():
    missing = [p for p in REQUIRED_FILES if not os.path.isfile(os.path.join(SKILL_DIR, p))]
    empty = [p for p in REQUIRED_FILES
             if os.path.isfile(os.path.join(SKILL_DIR, p))
             and os.path.getsize(os.path.join(SKILL_DIR, p)) == 0]
    problems = ["缺失: " + p for p in missing] + ["空文件: " + p for p in empty]
    n = len(REQUIRED_FILES) - len(missing) - len(empty)
    return _result("files", not problems,
                   "{}/{} 必需文件在位".format(n, len(REQUIRED_FILES)),
                   "; ".join(problems) if problems else None)


def check_frontmatter():
    path = os.path.join(SKILL_DIR, "SKILL.md")
    with open(path, encoding="utf-8") as fh:
        text = fh.read()
    if not text.startswith("---"):
        return _result("frontmatter", False, "SKILL.md 缺少 YAML frontmatter", "首行必须是 ---")
    end = text.find("\n---", 3)
    if end < 0:
        return _result("frontmatter", False, "frontmatter 未闭合", "找不到结束的 ---")
    block = text[3:end]
    name = re.search(r"^name:\s*(\S+)", block, re.M)
    desc = re.search(r"^description:\s*(.+)$", block, re.M)
    problems = []
    if not name or name.group(1) != "talking-head-video-pipeline":
        problems.append("name 必须是 talking-head-video-pipeline")
    if not desc or len(desc.group(1)) < 80:
        problems.append("description 缺失或过短（<80 字）")
    return _result("frontmatter", not problems,
                   "name/description 合法 (description {} 字)".format(
                       len(desc.group(1)) if desc else 0),
                   "; ".join(problems) if problems else None)


def check_version():
    vpath = os.path.join(SKILL_DIR, "VERSION")
    if not os.path.isfile(vpath):
        return _result("version", False, "VERSION 缺失", "补 VERSION 文件")
    ver = open(vpath, encoding="utf-8").read().strip()
    with open(os.path.join(SKILL_DIR, "SKILL.md"), encoding="utf-8") as fh:
        head = fh.read()
    match = ver.split(".")[:2]
    tag = "v{}.{}".format(match[0], match[1]) if len(match) == 2 else ver
    ok = tag in head
    return _result("version", ok, "VERSION={} / SKILL.md 标记 {}".format(ver, tag),
                   None if ok else "VERSION 与 SKILL.md 标题版本不一致")


def check_compile():
    bad = []
    sources = []
    for base, _, files in os.walk(SCRIPTS):
        for fname in files:
            if fname.endswith(".py"):
                sources.append(os.path.join(base, fname))
    for src in sorted(sources):
        try:
            py_compile.compile(src, cfile=os.path.join(tempfile.gettempdir(),
                                                       "selftest_" + str(abs(hash(src))) + ".pyc"),
                               doraise=True)
        except py_compile.PyCompileError as exc:
            bad.append("{}: {}".format(os.path.relpath(src, SKILL_DIR), str(exc).splitlines()[-1][:120]))
    return _result("compile", not bad,
                   "{} 个脚本全部可编译".format(len(sources)),
                   "; ".join(bad) if bad else None)


def check_doc_links():
    """SKILL.md / references 里点名的相对路径必须真实存在，防止改写后引用漂移。"""
    pattern = re.compile(r"(?<![A-Za-z0-9_./-])((?:v6/)?references/[A-Za-z0-9_\-./]+\.(?:md|html)|v6/templates/[A-Za-z0-9_\-./]+\.html|scripts/[A-Za-z0-9_\-./]+\.py)")
    broken = set()
    docs = [os.path.join(SKILL_DIR, "SKILL.md")]
    docs += [os.path.join(REFS, f) for f in os.listdir(REFS) if f.endswith(".md")]
    for doc in docs:
        with open(doc, encoding="utf-8") as fh:
            body = fh.read()
        for rel in pattern.findall(body):
            if ".." in rel:  # 形如 shot1..5.html 的简写范围，不是真实路径
                continue
            target = os.path.join(SKILL_DIR, rel)
            if rel.endswith("/"):
                continue
            if not os.path.exists(target):
                broken.add("{} → {}".format(os.path.basename(doc), rel))
    return _result("doc_links", not broken,
                   "文档交叉引用无断链" if not broken else "{} 处断链".format(len(broken)),
                   "; ".join(sorted(broken)) if broken else None)


def check_templates():
    """每个模板单独放进空项目目录跑一次渲染前门禁，必须 0 error。"""
    preflight = os.path.join(SCRIPTS, "preflight_composition.py")
    bad, tested = [], 0
    for fname in TEMPLATE_FILES:
        src = os.path.join(TEMPLATES, fname)
        if not os.path.isfile(src):
            bad.append(fname + ": 缺失")
            continue
        tmp = tempfile.mkdtemp(prefix="selftest_tpl_")
        try:
            shutil.copyfile(src, os.path.join(tmp, "index.html"))
            proc = subprocess.run(
                [sys.executable, preflight, "--dir", tmp, "--mode", "preview", "--json"],
                capture_output=True, text=True)
            payload = proc.stdout.strip()
            try:
                data = json.loads(payload)
            except json.JSONDecodeError:
                bad.append("{}: 门禁输出非 JSON（{}）".format(fname, proc.stderr.strip()[:80]))
                continue
            tested += 1
            errors = [f for f in data.get("findings", []) if f.get("severity") == "error"]
            if data.get("status") != "pass" or errors:
                bad.append("{}: {} 个 error（{}）".format(
                    fname, len(errors), errors[0]["rule"] if errors else data.get("status")))
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
    return _result("templates", not bad,
                   "{}/{} 模板通过渲染前门禁".format(tested, len(TEMPLATE_FILES)),
                   "; ".join(bad) if bad else None)


def check_integration_contract():
    path = os.path.join(REFS, "skill-integration-contract.md")
    with open(path, encoding="utf-8") as fh:
        body = fh.read()
    required = [
        "erduo-broll-loop-engineering", "wallstreet-explainer",
        "vibe-knowledge", "video-use", "skill-integration-report.json",
        "PARTIAL", "vibe-assets.json",
    ]
    missing = [item for item in required if item not in body]
    return _result("skill_integration", not missing,
                   "四个专业 Skill 的调用边界与交付契约齐全" if not missing else "集成契约缺项",
                   "缺少: " + ", ".join(missing) if missing else None)


def check_v6_subtitles():
    script = os.path.join(SCRIPTS, "visual_director", "srt_to_ass.py")
    sample = "1\n00:00:00,000 --> 00:00:02,000\n第一行\n第二行\n\n2\n00:00:02,000 --> 00:00:03,200\n第二条字幕\n"
    with tempfile.TemporaryDirectory(prefix="v6-ass-") as td:
        src, dst = os.path.join(td, "sample.srt"), os.path.join(td, "sample.ass")
        with open(src, "w", encoding="utf-8") as fh:
            fh.write(sample)
        proc = subprocess.run([sys.executable, script, "--srt", src, "--out", dst,
                               "--width", "1080", "--height", "1920"],
                              capture_output=True, text=True)
        if proc.returncode != 0 or not os.path.isfile(dst):
            return _result("v6_subtitles", False, "SRT→ASS 字幕生成失败",
                           (proc.stdout + proc.stderr)[-800:])
        ass = open(dst, encoding="utf-8").read()
        checks = {
            "cue_count": ass.count("Dialogue: ") == 2,
            "fade": r"\fad(" in ass,
            "line_break": r"\N" in ass,
            "brand_blue": "&H77A24D00" in ass,
        }
        # MarginV is derived from canvas height and must equal 211 (11% rounded).
        checks["safe_margin"] = "211,1" in ass.split("[Events]")[0]
        ok = all(checks.values())
        return _result("v6_subtitles", ok, "V6 品牌蓝底字幕、逐条淡入淡出与换行转换通过" if ok else "ASS 字幕样式断言失败",
                       ", ".join(k for k,v in checks.items() if not v) if not ok else None)


def check_integration_reporter():
    script = os.path.join(SCRIPTS, "skill_integration_report.py")
    with tempfile.TemporaryDirectory(prefix="v6-integration-report-") as td:
        report = os.path.join(td, "skill-integration-report.json")
        init = subprocess.run([sys.executable, script, "init", "--report", report, "--host", "doubao"],
                              capture_output=True, text=True)
        if init.returncode != 0:
            return _result("integration_reporter", False, "报告初始化失败", init.stderr[-500:])
        # A claimed invocation without an action, success code and real evidence must be rejected.
        fake = subprocess.run([sys.executable, script, "record", "--report", report,
                               "--module", "wallstreet-explainer", "--status", "invoked"],
                              capture_output=True, text=True)
        data = json.load(open(report, encoding="utf-8"))
        rejected = fake.returncode != 0 and data["modules"]["wallstreet-explainer"]["status"] == "skipped"
        blocked = subprocess.run([sys.executable, script, "record", "--report", report,
                                  "--module", "erduo-broll-loop-engineering", "--status", "partial",
                                  "--reason", "测试宿主未提供独立上下文"],
                                 capture_output=True, text=True)
        final = subprocess.run([sys.executable, script, "finalize", "--report", report],
                               capture_output=True, text=True)
        data = json.load(open(report, encoding="utf-8"))
        partial_ok = rejected and blocked.returncode == 0 and final.returncode == 0 and data["overall_status"] == "partial"

        # A simulated complete record must still not become FULL until optional modules
        # are explicitly marked skipped (or invoked) with reasons/evidence.
        full_report = os.path.join(td, "full-report.json")
        evidence = os.path.join(td, "real-test-evidence.txt")
        with open(evidence, "w", encoding="utf-8") as fh:
            fh.write("selftest evidence fixture\\n")
        full_init = subprocess.run([sys.executable, script, "init", "--report", full_report, "--host", "doubao"],
                                   capture_output=True, text=True)
        phases = ("director", "fresh_creator", "parent_render", "independent_reviewer", "targeted_revision")
        phase_results = []
        phase_evidence = {}
        for phase in phases:
            phase_file = os.path.join(td, "evidence-" + phase + ".txt")
            with open(phase_file, "w", encoding="utf-8") as fh:
                fh.write("phase-specific selftest evidence: " + phase + "\\n")
            phase_evidence[phase] = phase_file
            phase_results.append(subprocess.run([sys.executable, script, "record", "--report", full_report,
                "--module", "erduo-broll-loop-engineering", "--status", "invoked",
                "--action", "selftest fixture phase", "--exit-code", "0",
                "--phase", phase, "--evidence", phase_file], capture_output=True, text=True).returncode)
        wallstreet = subprocess.run([sys.executable, script, "record", "--report", full_report,
            "--module", "wallstreet-explainer", "--status", "invoked",
            "--action", "selftest fixture camera plan", "--exit-code", "0",
            "--evidence", evidence, "--shot-count", "1", "--camera-fields-complete"],
            capture_output=True, text=True)
        before_skips = subprocess.run([sys.executable, script, "finalize", "--report", full_report],
                                      capture_output=True, text=True)
        before = json.load(open(full_report, encoding="utf-8"))
        no_false_full = before["overall_status"] == "partial"
        duplicate_phase_evidence = subprocess.run([sys.executable, script, "record", "--report", full_report,
            "--module", "erduo-broll-loop-engineering", "--status", "invoked",
            "--action", "selftest attempted evidence reuse", "--exit-code", "0",
            "--phase", "targeted_revision", "--evidence", phase_evidence["director"]],
            capture_output=True, text=True)
        evidence_reuse_blocked = duplicate_phase_evidence.returncode != 0
        optional_skips = []
        for module in ("vibe-knowledge", "video-use"):
            optional_skips.append(subprocess.run([sys.executable, script, "record", "--report", full_report,
                "--module", module, "--status", "skipped", "--reason", "selftest: optional module not needed"],
                capture_output=True, text=True).returncode)
        after_skips = subprocess.run([sys.executable, script, "finalize", "--report", full_report],
                                     capture_output=True, text=True)
        after = json.load(open(full_report, encoding="utf-8"))
        full_ok = (full_init.returncode == 0 and all(x == 0 for x in phase_results)
                   and wallstreet.returncode == 0 and before_skips.returncode == 0
                   and no_false_full and evidence_reuse_blocked and all(x == 0 for x in optional_skips)
                   and after_skips.returncode == 0 and after["overall_status"] == "full")
        # A later successful retry must not erase a historical PARTIAL event.
        tainted_report = os.path.join(td, "tainted-report.json")
        with open(full_report, encoding="utf-8") as src_fh, open(tainted_report, "w", encoding="utf-8") as dst_fh:
            dst_fh.write(src_fh.read())
        taint_event = subprocess.run([sys.executable, script, "record", "--report", tainted_report,
            "--module", "wallstreet-explainer", "--status", "partial",
            "--reason", "selftest: simulated initial camera-plan failure"], capture_output=True, text=True)
        recovery_event = subprocess.run([sys.executable, script, "record", "--report", tainted_report,
            "--module", "wallstreet-explainer", "--status", "invoked",
            "--action", "selftest fixture successful retry", "--exit-code", "0",
            "--evidence", evidence, "--shot-count", "1", "--camera-fields-complete"],
            capture_output=True, text=True)
        tainted_finalize = subprocess.run([sys.executable, script, "finalize", "--report", tainted_report],
                                           capture_output=True, text=True)
        tainted = json.load(open(tainted_report, encoding="utf-8"))
        history_fail_closed = (taint_event.returncode == 0 and recovery_event.returncode == 0
                               and tainted_finalize.returncode == 0
                               and tainted["modules"]["wallstreet-explainer"]["status"] == "invoked"
                               and tainted["overall_status"] == "partial")
        full_ok = full_ok and history_fail_closed
        ok = partial_ok and full_ok
        return _result("integration_reporter", ok, "虚报 invoked 被拦截；FULL 必须有 erduo 五阶段、Wallstreet 完整字段、显式 optional-skip，且历史 PARTIAL 不可被后续成功覆盖" if ok else "集成报告器门禁测试失败",
                       None if ok else (fake.stderr + blocked.stderr + final.stderr + wallstreet.stderr + before_skips.stderr + after_skips.stderr)[-1000:])


def check_env(require_ready):
    proc = subprocess.run([sys.executable, os.path.join(SCRIPTS, "check_env.py"), "--json"],
                          capture_output=True, text=True)
    try:
        data = json.loads(proc.stdout)
    except json.JSONDecodeError:
        return _result("env", False, "check_env.py 输出异常",
                       proc.stderr.strip()[:200] or "非 JSON 输出"), {}
    status = data.get("status")
    detail = "status={} · 阶段A={} · 阶段B={}".format(
        status, data.get("stage_a"), data.get("stage_b"))
    problems = []
    if require_ready and status != "ready":
        problems.append("要求 ready，实际 {}".format(status))
        problems.extend(data.get("missing_stage_a", []))
        problems.extend(data.get("missing_stage_b", []))
    if data.get("broken_skill_links"):
        problems.append("断链技能 {} 个".format(len(data["broken_skill_links"])))
    return _result("env", not problems, detail,
                   "; ".join(problems) if problems else None), data


def main():
    ap = argparse.ArgumentParser(description="口播流水线 Skill 包自检")
    ap.add_argument("--json", action="store_true", help="输出 JSON")
    ap.add_argument("--require-ready", action="store_true", help="环境必须为 ready 才算通过")
    ap.add_argument("--skip-env", action="store_true", help="跳过环境检查（只验包）")
    args = ap.parse_args()

    checks = [check_files(), check_frontmatter(), check_version(),
              check_compile(), check_doc_links(), check_templates()]
    plan_test = subprocess.run([sys.executable, os.path.join(SCRIPTS, "validate_director_plan.py"), "--self-test"], capture_output=True, text=True)
    checks.append(_result("director_plan", plan_test.returncode == 0, "导演计划正反例自检通过" if plan_test.returncode == 0 else "导演计划自检失败", None if plan_test.returncode == 0 else (plan_test.stdout + plan_test.stderr)[-500:]))
    v6_plan_test = subprocess.run([sys.executable, os.path.join(SCRIPTS, "visual_director", "selftest.py")], capture_output=True, text=True)
    checks.append(_result("v6_shot_plan", v6_plan_test.returncode == 0, "V6 六态导演计划正反例自检通过" if v6_plan_test.returncode == 0 else "V6 六态导演计划自检失败", None if v6_plan_test.returncode == 0 else (v6_plan_test.stdout + v6_plan_test.stderr)[-1000:]))
    v6_scene_test = subprocess.run([sys.executable, os.path.join(SCRIPTS, "visual_director", "validate_knowledge_scene.py"), os.path.join(SKILL_DIR, "v6", "examples", "knowledge-scene.example.json"), "--json"], capture_output=True, text=True)
    checks.append(_result("v6_knowledge_scene", v6_scene_test.returncode == 0, "V6 知识场景样例校验通过" if v6_scene_test.returncode == 0 else "V6 知识场景样例校验失败", None if v6_scene_test.returncode == 0 else (v6_scene_test.stdout + v6_scene_test.stderr)[-1000:]))
    checks.append(check_integration_contract())
    checks.append(check_v6_subtitles())
    checks.append(check_integration_reporter())
    renderer_help = subprocess.run([sys.executable, os.path.join(SCRIPTS, "visual_director", "render_visual_timeline.py"), "--help"], capture_output=True, text=True)
    checks.append(_result("v6_renderer_cli", renderer_help.returncode == 0, "V6 六态合成器 CLI / imports 可启动" if renderer_help.returncode == 0 else "V6 六态合成器无法启动", None if renderer_help.returncode == 0 else (renderer_help.stdout + renderer_help.stderr)[-1000:]))
    subject_help = subprocess.run([sys.executable, os.path.join(SCRIPTS, "visual_director", "apply_subject_analysis.py"), "--help"], capture_output=True, text=True)
    checks.append(_result("v6_subject_handoff_cli", subject_help.returncode == 0, "人物检测结果交接 CLI 可启动" if subject_help.returncode == 0 else "人物检测结果交接 CLI 无法启动", None if subject_help.returncode == 0 else (subject_help.stdout + subject_help.stderr)[-1000:]))
    knowledge_renderer = os.path.join(SCRIPTS, "visual_director", "render_knowledge_scene.py")
    knowledge_help = subprocess.run([sys.executable, knowledge_renderer, "--help"], capture_output=True, text=True)
    checks.append(_result("v6_knowledge_renderer_cli", knowledge_help.returncode == 0, "知识场景渲染 CLI 可启动" if knowledge_help.returncode == 0 else "知识场景渲染 CLI 无法启动", None if knowledge_help.returncode == 0 else (knowledge_help.stdout + knowledge_help.stderr)[-1000:]))
    with tempfile.TemporaryDirectory(prefix="v6-knowledge-html-") as td:
        html_out = os.path.join(td, "knowledge-scene.html")
        html_run = subprocess.run([sys.executable, knowledge_renderer, "--scene", os.path.join(SKILL_DIR, "v6", "examples", "knowledge-scene.example.json"), "--duration", "8", "--out", html_out, "--html-only"], capture_output=True, text=True)
        html_ok = html_run.returncode == 0 and os.path.isfile(html_out)
        if html_ok:
            generated = open(html_out, encoding="utf-8").read()
            html_ok = 'data-composition-id=' in generated and 'gsap.timeline' in generated and 'window.__timelines' in generated and '先让任务出现一个明确的入口' in generated
            preflight = subprocess.run([sys.executable, os.path.join(SKILL_DIR, "scripts", "preflight_composition.py"), "--files", html_out, "--mode", "preview", "--expected-duration", "8", "--check-continuity", "--json"], capture_output=True, text=True)
            try:
                preflight_ok = preflight.returncode == 0 and json.loads(preflight.stdout).get("status") == "pass"
            except Exception:
                preflight_ok = False
            html_ok = html_ok and preflight_ok
        checks.append(_result("v6_knowledge_html", html_ok, "V6 知识场景 JSON 可生成并通过 composition preflight" if html_ok else "V6 知识场景 HTML 生成或 preflight 失败", None if html_ok else (html_run.stdout + html_run.stderr + preflight.stdout + preflight.stderr)[-1600:]))
    env_report = {}
    if not args.skip_env:
        env_check, env_report = check_env(args.require_ready)
        checks.append(env_check)

    failed = [c for c in checks if not c["ok"]]
    payload = {
        "skill_dir": SKILL_DIR,
        "version": open(os.path.join(SKILL_DIR, "VERSION"), encoding="utf-8").read().strip()
        if os.path.isfile(os.path.join(SKILL_DIR, "VERSION")) else "unknown",
        "status": "fail" if failed else "pass",
        "checks": checks,
        "env_status": env_report.get("status"),
        "env_exports": env_report.get("env_exports", []),
        "creative_modules": env_report.get("creative_modules", {}),
        "commands": env_report.get("commands", {}),
    }

    if args.json:
        print(json.dumps(payload, ensure_ascii=False, indent=2))
    else:
        print("口播视频流水线 · 包自检  v{}".format(payload["version"]))
        print("目录: {}".format(SKILL_DIR))
        print("-" * 68)
        for c in checks:
            print("{:<4} {:<12} {}".format("OK  " if c["ok"] else "FAIL", c["check"], c["detail"]))
            if c["error"]:
                print("     └─ {}".format(c["error"]))
        print("-" * 68)
        print("结论: {}".format("通过，可以直接开工" if not failed else
                              "失败 {} 项，先修再开工".format(len(failed))))
        if payload.get("env_exports") and not failed:
            print("\n渲染前（阶段 B）先执行：")
            for line in payload["env_exports"]:
                print("  " + line)
    return 0 if not failed else 1


if __name__ == "__main__":
    sys.exit(main())