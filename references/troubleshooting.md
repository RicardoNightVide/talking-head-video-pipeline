# 故障速查（v3.6 · 按现象索引）

**遇到异常先查这里，不要重新试错。** 本文件的每一条都来自真实返工，且明确列出「已验证无效的修法」——重试它们等于再烧一轮积分。

排查顺序固定为：

1. `check_env.py --json` 环境是否 `ready`、`broken_skill_links` 是否为空
2. `preflight_composition.py` 渲染前门禁是否 `pass`
3. 本文按现象定位
4. 仍无法解释，才做**单镜 draft 实验**（必跑实验三断言，见 E 节）
5. 修完跑 `qc_gate.py`，`pass` 才交付

---

## 速查表

| 现象 | 章节 | 门禁规则 / 脚本 |
|---|---|---|
| 字幕条被拦腰截断、白字只剩上半 | A1 | `caption_bottom_safe` |
| 底部黑条忽有忽无 | B1 | `body_no_black` + `qc_gate.bottom_consistency` |
| 纯 DOM 页渲染报 canvas 错误 | B2 | 渲染命令固定参数 |
| 接缝黑帧 / 帧率变 45/1 | C1 | `qc_gate.frame_rate` |
| 音频后半段变静音 | C2 | 阶段 A 复核 |
| ffmpeg 拼接到超时被杀 | C3 | overlay `shortest=1` |
| 成片末尾一小段无声画面 | C4 | `qc_gate.duration_align` |
| auto-editor 剪完丢字 | D1 | 逐字比对 |
| Whisper 词时间戳整段拉伸 | D2 | `probe_segments.py` |
| 响度峰值超标 0.1dB | D3 | `TP=-1.2` |
| 字体 / 对比度 lint error | A2 / A3 | `font_face_declared` |
| 大量 `duplicate_audio_track` | A4 | `audio_unique` |
| 实验结果前后矛盾、白跑一轮 | E1 | 实验三断言 |
| 积分统计少得不合理 | E2 | 全量 `rawUsage` |
| 用户说「成片在哪 / 找不到文件」 | E3 | 实际工作簿路径 |

---

## A · 渲染前静态问题（门禁可拦，零成本）

### A1 字幕条被水平线拦腰截断，白字缺下半笔画

- **根因**：HyperFrames 渲染层在底部约 9%（540×960 基准 `y≈854/873`）有一条裁切/覆盖线，`bottom: 6.2%` 的字幕条正好跨过它。
- **正解**：字幕条整体上移到 `bottom: 11% !important`（整条落在 y≈83–89%，仍在字幕安全区）。
- **已验证无效，别再试**：改 `display` / `height` / `min-height` / `overflow` / `z-index` / 加 `!important` 盒模型 —— 全部无效，只有「上移」有效。
- **门禁**：`caption_bottom_safe`（<11% 直接 error）。改完必须抽帧放大到能看见笔画再批量渲。

### A2 `font_family_without_font_face` error

- **根因**：`font-family` 写了系统字体族（如 `"PingFang SC"`）但没有 `@font-face` 声明。
- **正解**：只写已声明的族（模板里的 `"NotoSC"`），或给系统字体补一条 `src: local(...)` 的 `@font-face`。
- **门禁**：`font_face_declared`。

### A3 `contrast_aa_failure` / `text_occluded` / `overlapping_gsap_tweens`

- 浅蓝 `#2b74c9` 小字在浅底实测 3.75:1 → 改 `#003b7d` / `#102a4c`（≥4.5:1；≥18pt 粗体大字可用 3:1，门禁只给 warning）
- 上层卡片压住题签文字 → 留 ≥20px 间距
- 相邻 tween 首尾同一时刻 → 留 ≥0.02s

### A4 大量 `duplicate_audio_track` warning

- **根因**：lint 扫了项目目录里多个 `.html`，把多个 composition 的 `<audio>` 算成重叠。
- **正解**：源码放项目外 `sources/`，每轮只 `cp` 一个到 `shots/index.html`，`filesScanned=1`。
- **门禁**：`audio_unique` + `project_single_html`。

### A5 `check --json` 解析崩溃

输出首行是 `[hyperframes] browserGpuMode probe ...`，从第一个 `{` 截取再 `json.loads`。

---

## B · HyperFrames 渲染层

### B1 底部黑条「一会有一会没有」← 本轮最贵的坑

- **现象**：有 `<video>` 的镜头每个开头约 2/3 时长底部纯黑、末尾约 2s 才显示画面；无 video 的全屏页整段不黑。
- **根因**：渲染层在 `y>854`（540×960 基准，底部约 11%）**有时不绘制 video/DOM 层**，直接露出 `body` 背景；`body{background:#000}` 露纯黑，浅色 body 露浅蓝所以看不出。是否绘制随渲染时序变化，于是「忽有忽无」。
- **正解（两层，v3.6 起为默认工序，不再先诊断）**：
  1. composition 侧所有镜头 `html,body{background:#eef4fc}`，**禁用 `#000`**
  2. **渲染之后**在拼接阶段用 ffmpeg 叠一层恒定不透明公司蓝底板（`y>=854` 起，`y<854` 全透明不碰字幕条；HD 为 `y>=1708`）
- **已验证无效，别再试**：
  | 尝试 | 结果 |
  |---|---|
  | `#vp-base` 放大到 `height:118%` + `object-position` | 近黑占比仍 0.91 |
  | 加普通 div 或 `class="clip"` 的 DOM 恒定底板 | y>854 的 DOM 同样被裁掉 |
  | `base.mp4` 重编码密集关键帧消除 seek 警告 | 底部仍露浅蓝空白 0.91（但该预处理仍应默认做，见下） |
- **验收**：`qc_gate.py` 底部一致性专项，`max_black_ratio≈0`、中心点颜色标准差 ≈0。

### B2 无 `<video>` 的纯 DOM 页渲染失败

`InvalidStateError: ... canvas requires the canvas to have the content=drawable attribute`。
**正解**：所有渲染命令固定带 `--experimental-fast-capture=false`（或 `PRODUCER_EXPERIMENTAL_FAST_CAPTURE=false`），有 video 的镜头也统一加。

### B3 `sparse keyframes ... seek failures and frame freezing` 警告

**默认预处理**（不需要等警告出现）：
```bash
ffmpeg -y -i base.mp4 -c:v libx264 -r 30 -g 30 -keyint_min 30 -crf 16 \
  -preset medium -pix_fmt yuv420p -movflags +faststart -c:a copy base_dense.mp4
```
消除警告、提升逐帧 seek 稳定性。**注意它不能单独修好 B1 的露底**，底板照旧要叠。

### B4 媒体被冻结（渲染成功但画面不动）

`<video>` 缺 `id`。门禁 `video_has_id`。

### B5 高清渲染

`--quality high --fps 30 --resolution=portrait --crf 15` → Chrome DPR=2 输出 1080×1920，**composition 保持 540×960 一个 px 都不用改**（宽高比一致且整数倍）。

---

## C · ffmpeg 拼接与音频

### C1 接缝黑帧 / `r_frame_rate=45/1`

`concat demuxer -c copy` 时基错乱。**正解**：`filter_complex` concat 重编码并**显式 `-r 15`**（高清 `-r 30`），校验 `r == avg == fps`。门禁：`qc_gate.frame_rate`。

### C2 音频后半段整段丢失，ffprobe 却看着正常

`-i SRC -ss S -t D` 时本机 ffmpeg 把 `-t` 解释成「停止于输入时间戳」，只取到 `D-S` 秒、余下静音填充。**正解**：`-ss S -i SRC -t D`（`-ss` 必须在 `-i` 前）。只有重新转写才能发现，别信 ffprobe 时长。

### C3 `-loop 1` 的 PNG overlay 编码到超时被杀

无限 PNG 流不会自己停。**正解**：`overlay=0:0:format=auto:shortest=1`，并给主输出 `-t <总时长>`。

### C4 成片末尾约 0.15s 无声画面

贴音轨时 `-c:v copy` 保留了 concat 尾部残帧。**正解**：`-t <干净版时长> -shortest`，或视频流重编码对齐。门禁：`qc_gate.duration_align`（|delta| > 0.06s 报 error）。

### C5 分段音频逐段拼接累积漂移

每段渲染时长按帧向上取整（6.38→6.40s）。**成片一律 `-map 0:v -map 1:a -shortest` 贴回阶段 A 完整音轨**，别用分段音轨。

---

## D · 阶段 A 剪辑

| 现象 | 正解 |
|---|---|
| auto-editor 吃字（`假学习→假学`、`讲给你听→讲给你`） | 默认阈值对偏轻原片会误切；粗剪后**必须**转写原片与粗剪版做 difflib 逐字比对，发现实义丢字即改走保守 EDL |
| 长静音处词时间戳整段拉伸（12 词跨 8 秒） | 用 `probe_segments.py` 的 VAD 分句 start 定切点，别用词级时间戳 |
| `loudnorm TP=-0.9` 输出 true peak 约 -0.8dBFS 超标 | 目标设 `TP=-1.2`，实测 -1.1dBFS 才稳定达标 |
| 归一化后 `spacing=0`、下游把全片当 1 个 phrase | 底噪被抬升约 18dB 属正常，SRT 走字符级对齐退化方案，别误判转写失败 |
| PyAV 19 移除 `metadata_errors` | 统一走 `transcribe_local.py`（内置幂等补丁），**别降级 PyAV** |
| 模型下载 404 / 429 / 500 | 仓库名 `mobiuslabsgmbh/faster-whisper-large-v3-turbo`（不是 Systran）；走 `setup_model.py`，hf-mirror 严格串行 |

---

## E · 流程、实验、统计与交付

### E1 A/B 实验结果前后矛盾、整轮白跑

真实发生过：变体文件因目录创建问题没写成功，渲染循环仍复用了旧的 `index.html`，跑完 3 个变体才发现结果不可信。

**实验三断言（做变体实验必跑）**：
```bash
python3 <skill_dir>/scripts/preflight_composition.py --assert-distinct exp/A.html exp/B.html exp/C.html
python3 <skill_dir>/scripts/preflight_composition.py --assert-index shots/index.html sources/final/exp/A.html
```
- 变体文件必须存在且**内容互不相同**（hash）
- `index.html` 必须与本轮期望变体 **hash 一致**
- 任一 `fail` 立即停止渲染，先修生成脚本

另外：实验只用 `--quality draft --fps 15` 单镜，别一上来渲全片；结论先抽帧放大确认再批量应用。

### E2 积分统计少得不合理

只统计 `type=message & role=assistant` 只剩 15 条 / 26 分，真实是 452 条 / 1,070.38 分 —— **绝大多数用量挂在 `type=function_call`**。必须遍历全部含 `providerData.rawUsage` 的记录，按 `startsNewUserRequest` 的 user message 分段。可复现脚本见 `cost-control.md` 第六节。

### E3 用户说「成片在哪 / 为什么我没看到」

先确认**工作簿是否被改名/移动**：工作簿改名或移动后旧绝对路径会全部失效，交付物仍在新路径下。用 `find ~/WorkBuddy -name "B-roll成片_高清版.mp4"` 定位，并把**实际路径**复述给用户，别只说「已生成」。

### E4 三条铁律

1. **门禁 fail 不渲染、质检 fail 不交付** —— 这是 v3.6 省积分的核心，不要为了赶进度跳过
2. **一次修完同类隐患再重渲** —— lint 是逐镜头拦的，逐个修会多跑好几轮
3. **抽帧审核要放大到能看见字幕笔画** —— 缩略 contact sheet 会把「字幕被裁一半」看成「字幕条正常」
