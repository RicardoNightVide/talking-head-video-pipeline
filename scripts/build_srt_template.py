#!/usr/bin/env python3
"""[模板] 从最终成片 words JSON + 人工校对稿生成 SRT / 逐字稿 / 带时间码 md。

⚠️ WORK / STEM / SENTENCES / PARAGRAPHS / PENDING / CUTS 来自一次真实交付，
   必须按本次素材重写；字符级对齐与 SRT 校验逻辑本身可直接复用。
   断句与修正规则见 references/pipeline-stage-a.md 第 3 步。

命中 pipeline-stage-a.md 的退化方案：响度归一化后底噪抬升，Whisper
切不出静音间隔（spacing=0），改用带标点校对稿做字符级对齐，把每个字
映射回词级时间戳，再按标点断句生成 SRT。
"""
from __future__ import annotations

import difflib
import json
import re
import sys
from pathlib import Path

WORK = Path(__file__).resolve().parent
WORDS_JSON = WORK / "03_干净版成片.words.json"
STEM = "03_干净版成片"
PUNCT = set("，。？！；：,.")

# 人工校对稿：按标点断句，断点一律落在词边界；"费慢"->"费曼"为等长同音修正
SENTENCES = [
    "孩子天天写作业，",
    "可一问三不知，",
    "因为他在假学习，",
    "只是机械的抄写，",
    "没有真正记住。",
    "脑科学学习法强调主动回忆和费曼技巧。",
    "主动回忆就是合上书，",
    "闭上眼睛想今天学了什么，",
    "这比反复看书有效得多。",
    "费曼技巧是让孩子自己去当小老师，",
    "用大白话讲给你听。",
    "为什么这样是科学的？",
    "因为提取练习能强化记忆神经，",
    "教授他人能逼他发现自己的知识漏洞。",
    "在我们晚托班，",
    "小学低年级的孩子每天都用这两个方法，",
    "作业写完还能讲题，",
    "知识掌握更加牢固。",
]
PARAGRAPHS = [(0, 5), (5, 11), (11, 14), (14, 18)]

PENDING = [
    "`因为他在假学习` — ASR 输出，疑为「假装学习」漏字。按等长原则保留未改，建议对照原片听一遍。",
    "`强化记忆神经` — 「神经」语义略突兀，疑为 ASR 误差或口误残留。按「拿不准就保留」未删，建议确认。",
    "片头场记嘀咕「再往下滑一下」（原片约 3.03–4.03s）已随片头空白删除，如需保留可恢复。",
]

CUTS = [
    "[0, 8.25)  片头 3.03s 空白 + 场记嘀咕「再往下滑一下」+ 后续长停顿",
    "[34.08, 36.38)  第一遍重说「教授他人能逼他自己」（说了一半断掉重来）",
    "[39.88, 60.70)  「在我们有点慢了」自我纠正 + 第一遍「…作业写完还能讲完」+ 其间所有长停顿",
    "[68.58, 70.04)  片尾 1.45s 空白",
]


def fmt(t):
    total = int(round(t * 1000))
    h, total = divmod(total, 3600000)
    m, total = divmod(total, 60000)
    s, ms = divmod(total, 1000)
    return "%02d:%02d:%02d,%03d" % (h, m, s, ms)


def main():
    d = json.loads(WORDS_JSON.read_text(encoding="utf-8"))
    words = [x for x in d["words"] if x["type"] == "word"]
    asr = d["text"]
    duration = float(d["duration"])

    # 1. 字符级时间戳：每个 word 的字符线性均分到 [start, end]
    char_times = []
    for w in words:
        L = len(w["text"])
        s, e = w["start"], w["end"]
        for k in range(L):
            char_times.append((s + (e - s) * k / L, s + (e - s) * (k + 1) / L))
    if len(char_times) != len(asr):
        print("ERROR: 字符时间戳数 %d != ASR 字数 %d" % (len(char_times), len(asr)), file=sys.stderr)
        sys.exit(1)

    # 2. 校对稿（去标点）与 ASR 文本对齐，得到 proof_index -> asr_index
    proof = "".join(SENTENCES)
    proof_plain = "".join(c for c in proof if c not in PUNCT)
    sm = difflib.SequenceMatcher(None, asr, proof_plain, autojunk=False)
    p2a = {}
    fixes = []
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag in ("equal", "replace"):
            n = min(i2 - i1, j2 - j1)
            for k in range(n):
                p2a[j1 + k] = i1 + k
            if tag == "replace" and (i2 - i1) == (j2 - j1):
                for k in range(n):
                    fixes.append((asr[i1 + k], proof_plain[j1 + k]))
    unmapped = len(proof_plain) - len(p2a)
    print("ASR %d 字 / 校对稿 %d 字 / 未映射 %d / 等长修正 %d 处"
          % (len(asr), len(proof_plain), unmapped, len(fixes)), flush=True)

    # 3. 逐句取时间范围
    cues = []
    pc = 0
    for sent in SENTENCES:
        idxs = []
        for ch in sent:
            if ch in PUNCT:
                continue
            a = p2a.get(pc)
            if a is not None:
                idxs.append(a)
            pc += 1
        if not idxs:
            continue
        cues.append([char_times[idxs[0]][0], char_times[idxs[-1]][1], sent])

    # 4. 合并 <1s 的短句，保证最短字幕 >=1s
    merged = []
    i = 0
    while i < len(cues):
        s, e, t = cues[i]
        while (e - s) < 1.0 and i + 1 < len(cues):
            i += 1
            e, t = cues[i][1], t + cues[i][2]
        merged.append([s, e, t])
        i += 1

    # 5. 校验：0 重叠 / 0 越界 / 最短 >=1s
    overlaps = sum(1 for k in range(len(merged) - 1) if merged[k][1] > merged[k + 1][0] + 1e-6)
    out_of_range = 1 if merged[-1][1] > duration + 1e-6 else 0
    shortest = min(e - s for s, e, _ in merged)
    print("cue 数 %d / 最短 %.2fs / 重叠 %d / 越界 %d"
          % (len(merged), shortest, overlaps, out_of_range), flush=True)
    if overlaps or out_of_range or shortest < 1.0:
        print("ERROR: SRT 校验不通过", file=sys.stderr)
        sys.exit(1)

    # 6. 输出 SRT（UTF-8 无 BOM，逗号毫秒，句末标点去掉）
    srt_lines = []
    for n, (s, e, t) in enumerate(merged, 1):
        srt_lines += [str(n), "%s --> %s" % (fmt(s), fmt(e)),
                      t.rstrip("，。？！；：,."), ""]
    (WORK / (STEM + ".srt")).write_bytes("\n".join(srt_lines).encode("utf-8"))

    # 7. 逐字稿 txt（按语义分段）
    txt = "\n\n".join("".join(SENTENCES[a:b]) for a, b in PARAGRAPHS) + "\n"
    (WORK / (STEM + "_逐字稿.txt")).write_bytes(txt.encode("utf-8"))

    # 8. 带时间码 md
    md = []
    md.append("# %s · 字幕与校对记录" % STEM)
    md.append("")
    md.append("- 成片时长：%.3fs（原片 70.037s）" % duration)
    md.append("- 响度：-14.0 LUFS（原片 -31.8 LUFS），峰值 ≤ -0.9dBFS")
    md.append("- 画面：1080×1920 / 29.97fps / H.264，未加任何滤镜或调色")
    md.append("- 字幕：本成片**不带字幕**，SRT 单独交付，后期自行添加")
    md.append("")
    md.append("## 逐条时间码")
    md.append("")
    md.append("| # | 时间码 | 文本 |")
    md.append("|---|---|---|")
    for n, (s, e, t) in enumerate(merged, 1):
        md.append("| %d | %s → %s | %s |" % (n, fmt(s), fmt(e), t))
    md.append("")
    md.append("## 连续正文（带标点）")
    md.append("")
    for a, b in PARAGRAPHS:
        md.append("".join(SENTENCES[a:b]))
        md.append("")
    md.append("## 同音字校对表（仅等长同音修正，逐字映射回词级时间戳）")
    md.append("")
    if fixes:
        md.append("| 位置 | ASR 原字 | 修正为 | 依据 |")
        md.append("|---|---|---|---|")
        for old, new in fixes:
            md.append("| 全文 | %s | %s | 等长同音 |" % (old, new))
    else:
        md.append("（无）")
    md.append("")
    md.append("> 说明：原片无 VAD 转写作「可疑问三不知」，VAD 转写及成片转写均已修正为「可一问三不知」；「费慢技巧」→「费曼技巧」为 Feynman 专有名词，共 2 处，已在正文修正。")
    md.append("")
    md.append("## 待确认清单（建议对照原片听一遍）")
    md.append("")
    for k, item in enumerate(PENDING, 1):
        md.append("%d. %s" % (k, item))
    md.append("")
    md.append("## 剪辑说明")
    md.append("")
    md.append("删除区间（原片坐标，秒）：")
    md.append("")
    for c in CUTS:
        md.append("- %s" % c)
    md.append("")
    md.append("保留：全部 0.2–0.7s 自然换气（共 12 处以上）；拿不准的内容一律保留。")
    md.append("保留段：8.25–34.08 / 36.38–39.88 / 60.70–68.58（改 `render_final.py` 的 KEEPS 可重渲）。")
    md.append("")
    md.append("## SRT 校验")
    md.append("")
    md.append("- cue 数：%d" % len(merged))
    md.append("- 最短字幕：%.2fs（要求 ≥1s）" % shortest)
    md.append("- 重叠：%d（要求 0）" % overlaps)
    md.append("- 越界：%d（要求 0）" % out_of_range)
    (WORK / (STEM + "_带时间码.md")).write_bytes(("\n".join(md) + "\n").encode("utf-8"))

    print("生成:", STEM + ".srt", "/", STEM + "_逐字稿.txt", "/", STEM + "_带时间码.md", flush=True)


if __name__ == "__main__":
    main()
