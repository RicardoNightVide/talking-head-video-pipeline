#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""口播视频流水线 · 阶段 B 渲染前静态门禁（v3.6 新增）

目的：把「渲完才发现 → 诊断 → 改 → 重渲 → 复检」这一串昂贵返工，
      前移成渲染之前的一次零成本静态检查。渲染本身不花积分，
      花积分的是发现问题之后的那串模型调用与上下文滚动。

用法:
    # 1) 主用法：扫一个目录下的 composition（只扫根层 *.html，不递归）
    python3 preflight_composition.py --dir sources/final --mode final --json
    python3 preflight_composition.py --dir sources --mode preview --json

    # 2) 指定文件 + 时间轴覆盖校验（防「试看片跳过的段成片没补」）
    python3 preflight_composition.py --files s1.html s2.html s5.html s3.html s4.html \
        --mode final --expected-duration 37.312 --check-continuity --json

    # 3) 实验三断言（防止 A/B 变体没写成功却拿旧 index.html 渲染，白跑一轮）
    python3 preflight_composition.py --assert-distinct exp/A.html exp/B.html exp/C.html
    python3 preflight_composition.py --assert-index shots/index.html sources/final/exp/A.html

约束:
- 纯标准库，无第三方依赖；只读，不修改任何文件
- status=fail 时退出码 1，上层必须停止渲染，先按 findings.fix 修完再重跑
- warning 不阻断（lint/check 会再拦一层），但必须打印出来一次看全

退出码: 0 = pass, 1 = fail(有 error), 2 = 参数/文件错误
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

# ---------------------------------------------------------------- 常量

GENERIC_FONTS = {"sans-serif", "serif", "monospace", "system-ui", "inherit", "initial", "unset"}
BLACK_BG = re.compile(
    r"background(?:-color)?\s*:\s*(?:#000(?:000)?\b|black\b|rgb\(\s*0\s*,\s*0\s*,\s*0\s*\)|rgba\(\s*0\s*,\s*0\s*,\s*0\s*,\s*1(?:\.0+)?\s*\))",
    re.I,
)
LOW_CONTRAST_COLORS = re.compile(r"color\s*:\s*#2b74c9\b", re.I)
QR_WORDS = re.compile(r"二维码|QR\s*码|qrcode|占位框|假码|扫码", re.I)
DECISION_WORDS = re.compile(r"素材与规格决策页|素材决策|待确认事项|决策页", re.I)
VIDEO_TAG = re.compile(r"<video\b[^>]*>", re.I | re.S)
CAPTION_DIV = re.compile(r"<div\b[^>]*class=\"[^\"]*\bvp-caption\b[^\"]*\"[^>]*>", re.I | re.S)
CAPTION_CSS = re.compile(r"\.vp-caption\s*\{([^}]*)\}", re.I | re.S)
FONT_FACE = re.compile(r"@font-face\s*\{([^}]*)\}", re.I | re.S)
FONT_FAMILY = re.compile(r"font-family\s*:\s*([^;]+);", re.I)
ROOT_DIV = re.compile(r"<div\b(?=[^>]*\bid=\"root\"|[^>]*\bdata-composition-id)[^>]*>", re.I | re.S)


def attr(tag: str, name: str) -> str | None:
    m = re.search(rf'\b{re.escape(name)}\s*=\s*"([^"]*)"', tag, re.I)
    return m.group(1) if m else None


def num(v: str | None, default=None):
    try:
        return float(v) if v is not None else default
    except (TypeError, ValueError):
        return default


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


# ---------------------------------------------------------------- 检查规则

class Gate:
    def __init__(self, mode: str):
        self.mode = mode
        self.findings: list[dict] = []
        self.checks_run = 0

    def add(self, file: str, rule: str, severity: str, message: str, fix: str):
        self.findings.append(dict(file=file, rule=rule, severity=severity, message=message, fix=fix))

    def err(self, file, rule, message, fix):
        self.add(file, rule, "error", message, fix)

    def warn(self, file, rule, message, fix):
        self.add(file, rule, "warning", message, fix)

    def check_file(self, path: Path):
        """对一个 composition 跑全部单文件规则。"""
        s = path.read_text(encoding="utf-8")
        name = path.name
        self.checks_run += 1

        # 1) 禁止纯黑 body / 背景 —— v3.5 底部黑条根因
        #    只看 <style> 块，避免把文案里的「黑」误判
        style = " ".join(re.findall(r"<style[^>]*>(.*?)</style>", s, re.I | re.S))
        blacks = BLACK_BG.findall(style)
        if blacks:
            self.err(name, "body_no_black",
                     f"检测到纯黑背景声明 {len(blacks)} 处（{blacks[:2]}）",
                     "html/body 与全屏底板一律改 background:#eef4fc；黑底会被 HyperFrames 底部露底放大成黑条")
        elif "background" not in style:
            self.warn(name, "body_no_black", "未找到任何 background 声明",
                      "显式写 html,body{background:#eef4fc}，别依赖浏览器默认白/黑")

        # 2) 字幕条 bottom 必须 >= 11% —— v3.4 底部约 9% 裁切线
        caps_css = CAPTION_CSS.findall(style)
        if caps_css:
            for block in caps_css:
                m = re.search(r"bottom\s*:\s*([\d.]+)\s*%", block, re.I)
                if not m:
                    self.err(name, "caption_bottom_safe", ".vp-caption 缺少百分比 bottom",
                             "写 bottom: 11% !important；用 px 或 top 定位都会落进 y>854 的裁切区")
                elif float(m.group(1)) < 11.0:
                    self.err(name, "caption_bottom_safe",
                             f"字幕 bottom={m.group(1)}% < 11%，会被拦腰截断、白字只剩上半",
                             "改成 bottom: 11% !important（改盒模型/z-index/overflow 全无效，只能上移）")
                if re.search(r"\btransform\s*:", block, re.I):
                    self.err(name, "caption_no_transform", ".vp-caption 块内出现 transform",
                             "删掉 transform（如 translateX(-50%)），会撞 gsap_css_transform_conflict；只用 left/right 定位")
        else:
            if self.mode == "final":
                self.err(name, "caption_bottom_safe", "final 模式未找到 .vp-caption 样式块",
                         "成片必须内嵌字幕，按 SRT cue 写 clip + .vp-caption")
            else:
                self.warn(name, "caption_bottom_safe", "未找到 .vp-caption 样式块（试看片可无字幕）",
                          "成片版务必补齐字幕")

        # 3) <video> 契约
        videos = VIDEO_TAG.findall(s)
        for i, tag in enumerate(videos, 1):
            if not attr(tag, "id"):
                self.err(name, "video_has_id", f"第 {i} 个 <video> 缺 id",
                         "每个 <video> 必须有唯一 id，否则媒体被冻结（渲染成功但画面不动）")
            if attr(tag, "data-media-start") is None:
                self.err(name, "video_has_media_start", f"第 {i} 个 <video> 缺 data-media-start",
                         "填该镜在干净版原片中的起始秒，别依赖 audio 的 media-start")
            if not re.search(r"\bmuted\b", tag, re.I):
                self.warn(name, "video_has_id", f"第 {i} 个 <video> 未写 muted", "加 muted playsinline")

        # 4) root 契约 + 9:16
        root = ROOT_DIV.search(s)
        if not root:
            self.err(name, "root_contract", "找不到 root composition 节点",
                     "root 必须是带 data-composition-id / data-start / data-width / data-height / data-duration / data-fps 的 div")
        else:
            tag = root.group(0)
            for key in ("data-start", "data-width", "data-height", "data-duration", "data-fps"):
                if attr(tag, key) is None:
                    self.err(name, "root_contract", f"root 缺 {key}", f"补 {key}")
            w, h = num(attr(tag, "data-width")), num(attr(tag, "data-height"))
            if w and h and abs(w / h - 9 / 16) > 0.002:
                self.err(name, "root_contract", f"root 宽高比 {w}:{h} 不是 9:16",
                         "composition 固定 540×960（高清用 --resolution=portrait DPR=2 输出 1080×1920，源码不用改）")

        # 5) 字体族必须 @font-face 声明
        declared = set()
        for block in FONT_FACE.findall(style):
            for fam in FONT_FAMILY.findall(block):
                declared |= {x.strip().strip("'\"") for x in fam.split(",")}
        used = set()
        for fam in FONT_FAMILY.findall(style):
            used |= {x.strip().strip("'\"") for x in fam.split(",")}
        undeclared = {f for f in used if f and f not in GENERIC_FONTS and f not in declared}
        if undeclared:
            self.err(name, "font_face_declared", f"未声明的字体族: {sorted(undeclared)}",
                     "写 font_family_without_font_face error 的解法：只写已 @font-face 的族（如 \"NotoSC\"），或给系统字体补 src: local(...)")

        # 6) 字幕 clip 契约 + track-index 全局唯一
        cap_tags = CAPTION_DIV.findall(s)
        if self.mode == "final" and not cap_tags:
            self.err(name, "caption_clip_contract", "final 模式没有任何字幕 clip",
                     "按 SRT cue 逐条写 <div class=\"clip vp-caption\" data-start=... data-duration=... data-track-index=20+>")
        seen_tracks: dict[str, str] = {}
        for tag in re.finditer(r"<div\b[^>]*\bdata-track-index\s*=\s*\"(\d+)\"[^>]*>", s, re.I | re.S):
            t = tag.group(1)
            if t in seen_tracks:
                self.err(name, "caption_clip_contract", f"data-track-index={t} 重复",
                         "同 track-index 的 clip 不能重叠；字幕从 20 起每条唯一，避开 video(0)/audio(10)/动效(1-9)")
            seen_tracks[t] = tag.group(0)[:60]
        for i, tag in enumerate(cap_tags, 1):
            if not re.search(r'class="[^"]*\bclip\b', tag, re.I):
                self.err(name, "caption_clip_contract", f"第 {i} 条字幕 class 缺 clip",
                         "必须是 class=\"clip vp-caption\"，否则不进时间轴")
            for key in ("data-start", "data-duration", "data-track-index"):
                if attr(tag, key) is None:
                    self.err(name, "caption_clip_contract", f"第 {i} 条字幕缺 {key}", f"补 {key}")
            ti = num(attr(tag, "data-track-index"))
            if ti is not None and ti < 20:
                self.err(name, "caption_clip_contract", f"第 {i} 条字幕 track-index={ti:g} < 20",
                         "字幕轨道从 20 起，避开 video/audio/动效轨道")

        # 7) 恰好一条 GSAP 主时间轴
        timelines = re.findall(r"gsap\.timeline\s*\(", s, re.I)
        if len(timelines) != 1:
            self.err(name, "single_timeline", f"gsap.timeline() 出现 {len(timelines)} 次（应为 1）",
                     "恰好一条 gsap.timeline({paused:true})，注册到 window.__timelines[\"<composition-id>\"]")
        if not re.search(r"paused\s*:\s*true", s, re.I):
            self.err(name, "single_timeline", "timeline 未 paused:true", "改成 gsap.timeline({ paused: true })")
        if not re.search(r"window\.__timelines\s*\[", s):
            self.err(name, "single_timeline", "未注册 window.__timelines", "补 window.__timelines[\"<id>\"] = tl")

        # 8) 单文件 <audio> 唯一（防 duplicate_audio_track）
        n_audio = len(re.findall(r"<audio\b", s, re.I))
        if n_audio > 1:
            self.err(name, "audio_unique", f"单个 composition 有 {n_audio} 个 <audio>",
                     "每页最多一个 audio；多个 composition 源码放项目外 sources/，每次只 cp 一个到 index.html")

        # 9) final 模式：禁二维码 / 禁决策页
        if self.mode == "final":
            m = QR_WORDS.search(s)
            if m:
                self.err(name, "no_qr_in_final", f"成片出现二维码相关内容「{m.group(0)}」",
                         "用户已确认一律不放二维码、不要占位框、不造假码；整段删掉")
            m = DECISION_WORDS.search(s)
            if m:
                self.err(name, "no_decision_in_final", f"成片混入决策页内容「{m.group(0)}」",
                         "决策页只属试看片，成片必须整段移除")

        # 10) warning：已知低对比度色值 / overlay 首帧
        if LOW_CONTRAST_COLORS.search(style):
            self.warn(name, "low_contrast_color", "使用了实测只有 3.75:1 的 #2b74c9",
                      "小字改 #003b7d / #102a4c 才能过 contrast_aa_failure")
        if re.search(r"\.vp-overlay\b|\.vp-full\b", style) and not re.search(r"opacity\s*:\s*0", style):
            self.warn(name, "overlay_starts_visible", "疑似全屏 overlay 首帧未 opacity:0",
                      "CSS 给首帧 opacity:0 静态豁免，否则 gsap_fullscreen_overlay_starts_visible")

    def check_timeline(self, paths: list[Path], expected: float | None, continuity: bool):
        """跨文件：时间轴覆盖 + 段间连续性。"""
        segs = []
        for p in paths:
            s = p.read_text(encoding="utf-8")
            root = ROOT_DIV.search(s)
            dur = num(attr(root.group(0), "data-duration")) if root else None
            ms = None
            v = VIDEO_TAG.search(s)
            if v:
                ms = num(attr(v.group(0), "data-media-start"))
            segs.append((p.name, dur, ms))
        if expected is not None:
            total = sum(d or 0 for _, d, _ in segs)
            if abs(total - expected) > 0.25:
                self.err("<timeline>", "timeline_coverage",
                         f"各段 data-duration 合计 {total:.3f}s 与期望 {expected:.3f}s 相差 {abs(total-expected):.3f}s",
                         "试看片跳过的段必须在成片补齐；按时间轴顺序拼接，别按文件编号顺序")
            else:
                self.add("<timeline>", "timeline_coverage", "info",
                         f"时间轴覆盖 OK：{total:.3f}s / 期望 {expected:.3f}s（{len(segs)} 段）", "")
        if continuity:
            # 累计游标法：--files / --dir 的传入顺序即时间轴顺序。
            # 无 video 的全屏页没有 data-media-start，按累计时间占位即可，
            # 不能「跳过它再拿前后两段比」——那会把全屏页误报成时间轴缺口。
            cursor = 0.0
            for fname, dur, ms in segs:
                if ms is None:
                    self.add("<timeline>", "timeline_continuity", "info",
                             f"{fname} 无 video（全屏页），按累计 {cursor:.3f}s 占位 {dur or 0:.3f}s", "")
                elif abs(ms - cursor) > 0.15:
                    self.err("<timeline>", "timeline_continuity",
                             f"{fname} 的 data-media-start={ms:.3f}s 与累计起点 {cursor:.3f}s 相差 {abs(ms-cursor):.3f}s",
                             "段窗口必须按时间轴顺序连续；检查传入 --files 的顺序，别按文件编号顺序")
                cursor += (dur or 0.0)

    def result(self, files: list[str]) -> dict:
        errs = [f for f in self.findings if f["severity"] == "error"]
        warns = [f for f in self.findings if f["severity"] == "warning"]
        return dict(
            status="fail" if errs else "pass",
            mode=self.mode,
            files_checked=files,
            checks_run=self.checks_run,
            summary=dict(errors=len(errs), warnings=len(warns),
                         infos=len(self.findings) - len(errs) - len(warns)),
            findings=self.findings,
            next_action=("停止渲染，按 findings.fix 修完全部 error 后重跑本门禁" if errs
                         else "门禁通过：继续执行 hyperframes lint/check → render"),
        )


# ---------------------------------------------------------------- 实验契约

def assert_distinct(paths: list[Path]) -> dict:
    problems = []
    hashes = {}
    for p in paths:
        if not p.exists():
            problems.append(dict(file=str(p), problem="文件不存在"))
            continue
        h = sha(p)
        if h in hashes:
            problems.append(dict(file=str(p), problem=f"与 {hashes[h]} 内容完全相同（变体没写成功）"))
        hashes[h] = str(p)
    return dict(status="fail" if problems else "pass", check="assert_distinct",
                files=[str(p) for p in paths], hashes=hashes, problems=problems,
                next_action=("变体文件写入失败或内容相同，禁止渲染，先修生成脚本" if problems
                             else "变体互不相同，可以继续渲染"))


def assert_index(index: Path, expected: Path) -> dict:
    if not index.exists() or not expected.exists():
        return dict(status="fail", check="assert_index", problems=["index.html 或期望变体不存在"])
    a, b = sha(index), sha(expected)
    ok = a == b
    return dict(status="pass" if ok else "fail", check="assert_index",
                index=str(index), expected=str(expected), index_sha=a[:16], expected_sha=b[:16],
                problems=[] if ok else ["index.html 与期望变体不一致（仍在用旧的 index.html）"],
                next_action=("hash 一致，可以渲染" if ok else "重新 cp 变体到 index.html 并重跑本断言"))


# ---------------------------------------------------------------- main

def main() -> int:
    ap = argparse.ArgumentParser(description="阶段 B 渲染前静态门禁（v3.6）")
    ap.add_argument("--dir", help="composition 目录，只扫根层 *.html（不递归，exp/ 子目录自动排除）")
    ap.add_argument("--files", nargs="+", help="显式指定 composition 文件")
    ap.add_argument("--mode", choices=["preview", "final"], default="final")
    ap.add_argument("--expected-duration", type=float, help="成片期望总时长（秒），做时间轴覆盖校验")
    ap.add_argument("--check-continuity", action="store_true", help="按 data-media-start 校验段间连续")
    ap.add_argument("--project-dir", help="HyperFrames 项目目录；检查里面是否混入了多个 .html")
    ap.add_argument("--assert-distinct", nargs="+", help="实验三断言之一：多个变体必须存在且内容互不相同")
    ap.add_argument("--assert-index", nargs=2, metavar=("INDEX", "EXPECTED"),
                    help="实验三断言之二：项目 index.html 必须与指定变体 hash 一致")
    ap.add_argument("--json", action="store_true", help="输出机器可读 JSON")
    args = ap.parse_args()

    if args.assert_distinct:
        r = assert_distinct([Path(x) for x in args.assert_distinct])
        print(json.dumps(r, ensure_ascii=False, indent=2))
        return 0 if r["status"] == "pass" else 1
    if args.assert_index:
        r = assert_index(Path(args.assert_index[0]), Path(args.assert_index[1]))
        print(json.dumps(r, ensure_ascii=False, indent=2))
        return 0 if r["status"] == "pass" else 1
    if not args.dir and not args.files:
        ap.error("需要 --dir 或 --files（或使用实验断言模式）")

    paths: list[Path] = []
    if args.dir:
        d = Path(args.dir)
        if not d.is_dir():
            print(json.dumps(dict(status="fail", error=f"目录不存在: {d}"), ensure_ascii=False, indent=2))
            return 2
        paths += sorted(d.glob("*.html"))
    if args.files:
        paths += [Path(x) for x in args.files]
    # 去重保序
    seen, uniq = set(), []
    for p in paths:
        if p.resolve() not in seen:
            seen.add(p.resolve())
            uniq.append(p)
    paths = uniq
    missing = [str(p) for p in paths if not p.exists()]
    if missing or not paths:
        print(json.dumps(dict(status="fail", error="文件缺失或为空", missing=missing), ensure_ascii=False, indent=2))
        return 2

    gate = Gate(args.mode)
    for p in paths:
        gate.check_file(p)
    if args.expected_duration is not None or args.check_continuity:
        gate.check_timeline(paths, args.expected_duration, args.check_continuity)
    if args.project_dir:
        pd = Path(args.project_dir)
        extra = [x.name for x in pd.glob("*.html") if x.name != "index.html"]
        if extra:
            gate.warn("<project>", "project_single_html",
                      f"项目目录里除 index.html 外还有 {extra}",
                      "多 composition 源码放项目外 sources/，否则 lint 会扫出大量 duplicate_audio_track 假 warning")

    r = gate.result([str(p) for p in paths])
    if args.json:
        print(json.dumps(r, ensure_ascii=False, indent=2))
    else:
        print(f"[{r['status'].upper()}] {r['mode']} | {r['checks_run']} files | "
              f"errors={r['summary']['errors']} warnings={r['summary']['warnings']}")
        for f in r["findings"]:
            if f["severity"] != "info":
                print(f"  {f['severity']:<7} {f['file']:<18} {f['rule']:<24} {f['message']}")
                print(f"          fix: {f['fix']}")
        print(r["next_action"])
    return 0 if r["status"] == "pass" else 1


if __name__ == "__main__":
    sys.exit(main())
