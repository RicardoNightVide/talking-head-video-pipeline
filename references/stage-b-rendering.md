# HyperFrames 降级渲染路径 · 非默认主引擎（v4.2）

`pipeline-stage-b.md` 是当前正式 SOP；本文只保留历史实测过的 HyperFrames + GSAP 降级路径与踩坑清单。2026-12-02 的 4 镜试片证明这条 fallback 能技术渲染，不证明它与 erduo 的 B-roll 创作质量等价。

## v4.2 路由：默认不绕开 erduo

当前阶段 B 默认由安装的 erduo 父 Skill 主导创作。必须读取该安装版本的父级 `SKILL.md` 并遵循其当前工作流。旧安装中的 `broll-runtime-plan` / `broll-render` / `broll-shot-export` 等若标记为 **legacy/read-only**，禁止 dispatch；但这不构成绕开当前父 Skill、默认改用 HyperFrames 的理由。

只有 erduo 缺失或当前宿主无法完成其独立上下文要求，且用户明确接受质量降级时，才使用本文的 HyperFrames CLI → check → draft render → ffmpeg 合成路径。该结果必须标注 `fallback_engine=hyperframes`，不得称为 erduo 原生流程或独立审美审核。Wallstreet 导演字段与 Vibe-Knowledge 实际生成的视觉资产仍须被渲染引用。

## 环境前置（缺一不可）

1. `check_env.py --json` 的 `stage_b == ready`、`broken_skill_links == []`
2. **逐条执行 `env_exports` 的 4 条 export**（尤其 `HYPERFRAMES_BROWSER_PATH`；新会话不继承）
3. 额外 `export HYPERFRAMES_SKIP_SKILLS=1`（`init` 默认联网查 skills.sh，非交互环境会拖慢）
4. 渲染命令用绝对路径：
   - `NODE` = `commands.node`
   - `HF` = `<runtime>/node_modules/.bin/hyperframes`（`commands.hyperframes_runtime` 的父目录下的 `.bin`）

## 资源本地化（必做，避免渲染时联网/字体缺失）

```bash
# GSAP 本地化，HTML 里写 <script src="assets/gsap.min.js">
curl -sSfL "https://cdn.jsdelivr.net/npm/gsap@3.14.2/dist/gsap.min.js" -o assets/gsap.min.js

# 中文字体（本机没有预置 NotoSC），@font-face 声明为 "NotoSC"
curl -sSfL "https://cdn.jsdelivr.net/npm/@fontsource/noto-sans-sc@5.2.8/files/noto-sans-sc-chinese-simplified-400-normal.woff2" -o assets/NotoSansSC-400.woff2
curl -sSfL "https://cdn.jsdelivr.net/npm/@fontsource/noto-sans-sc@5.2.8/files/noto-sans-sc-chinese-simplified-700-normal.woff2" -o assets/NotoSansSC-700.woff2

# 源片 + 每镜对应窗口音频（预切，不要依赖 audio 的 data-media-start）
cp <干净版成片> assets/base.mp4
ffmpeg -y -ss <start> -i assets/base.mp4 -t <dur> -vn -c:a aac -b:a 128k -ar 48000 assets/s1.m4a

# 决策页静音轨
ffmpeg -y -f lavfi -i "anullsrc=r=48000:cl=stereo" -t 3.5 -c:a aac assets/silence.m4a
```

## 项目结构（关键：多 composition 源码必须放项目外）

```
broll-preview/
  shots/                  <- HyperFrames 项目；lint/check 只扫这里的 index.html
    index.html            <- 当前要渲染的镜头（每轮 cp 覆盖）
    assets/               <- base.mp4, gsap.min.js, 字体, sN.m4a, silence.m4a
    hyperframes.json, package.json   <- 由 hyperframes init --example=blank 生成
  sources/                <- shot1..4.html + decision.html（项目外！）
  renders/                <- sN.mp4, decision.mp4, concat.txt, 审核拼图
  B-roll试看片_draft.mp4
```

**为什么放项目外**：lint 会扫描项目目录下所有 `.html`，把多个 composition 的 `<audio>` 全算成 `duplicate_audio_track` 重叠，产生大量假 warning。放项目外后 `filesScanned=1`，每次只校验当前镜头。

初始化：`node <HF> init probe --example=blank --non-interactive --resolution=portrait`，把生成的 `hyperframes.json` / `package.json` 复制到 `shots/`。每镜执行 `cp sources/shotN.html shots/index.html` 再 check/render。

可复用模板见 `references/templates/broll/`（5 个 HTML：三种处理方式各一 + 决策页）。

## composition 契约（实测通过的最小集）

| 项 | 要求 |
|---|---|
| root | `data-start="0"`、`data-width/height`（试看片 540×960）、`data-duration`、`data-fps="15"` |
| 原画 `<video>` | 必须带 `id` + `data-media-start="<该镜在原片的起始秒>"`、`muted`、`playsinline`；`data-start=0`、`data-duration=<镜长>`、`data-track-index=0` |
| 声音 | 独立 `<audio>`（即使同源片），用预切的 `sN.m4a`，`data-track-index=10` |
| clip | 必须是 root **直接子元素** + `class="clip"`；同 `data-track-index` 不重叠 |
| timeline | 恰好一条 `gsap.timeline({paused:true})`，注册到 `window.__timelines["<composition-id>"]` |
| transform | **CSS 不写 transform**；初始态全部由 GSAP `fromTo` 独占，否则 `gsap_css_transform_conflict` |
| 字体 | `font-family` 只能写已 `@font-face` 声明的族（`"NotoSC"`）；写 `"PingFang SC"` 会报 `font_family_without_font_face` **error** |
| 全屏 overlay | 首帧 `opacity:0` 静态豁免（`gsap_fullscreen_overlay_starts_visible`） |
| 全屏页 body 底色 | **必须是浅色 `#eef4fc`**，不能是 `#000`；否则底板淡入/淡出时露黑底 → 接缝黑帧 |
| 对比度 | 文字 ≥4.5:1。浅蓝 `#2b74c9` 在浅底只有 3.75:1（实测被 `contrast_aa_failure` 拦）；用 `#003b7d` / `#102a4c` |
| 元素间距 | 上层卡片不能压住题签文字，否则 `text_occluded`（layout error） |
| GSAP 边界 | 相邻 tween 留 ≥0.02s 间隔，否则 `overlapping_gsap_tweens` warning |

**淡入纪律**：全屏底板淡入 ≤0.18s，避免 SOP 里踩过的「白雾人像」。

## 渲染前预检（零渲染成本，必须做）

```bash
for n in 1 2 3 4 decision; do
  cp sources/shot$n.html shots/index.html
  node $HF lint --json          # 0 error
  node $HF check --json         # lint/runtime/layout/contrast 全 ok
done
```

`check --json` 输出**首行有 `[hyperframes] browserGpuMode probe ...` 前缀**，解析时从第一个 `{` 开始截取。不要把首行当 JSON 解析（已踩过一次中断）。

## 渲染命令（必带 fast-capture 关闭）

```bash
node $HF render --quality draft --fps 15 \
  --experimental-fast-capture=false \
  -o renders/sN.mp4 --quiet
```

**`--experimental-fast-capture=false` 必加**：无 `<video>` 的纯 DOM 页面（全屏信息页、决策页）会走 `drawElementImage` 快速捕获路径并报 `InvalidStateError: ... requires the canvas to have the content=drawable attribute`，渲染直接失败。也可用环境变量 `PRODUCER_EXPERIMENTAL_FAST_CAPTURE=false`。有 video 的镜头不受影响，但统一加上更稳。

## 拼接（不要用 concat -c copy）

实测 `concat demuxer -c copy` 会把输出流的 `r_frame_rate` 错乱成 **45/1**（`avg_frame_rate` 也异常），并在接缝产生黑帧。改用 filter_complex 重编码并**显式 `-r 15`**：

```bash
ffmpeg -y -i s1.mp4 -i s2.mp4 -i s3.mp4 -i s4.mp4 -i decision.mp4 \
  -filter_complex "[0:v][0:a][1:v][1:a][2:v][2:a][3:v][3:a][4:v][4:a]concat=n=5:v=1:a=1[ov][oa]" \
  -map "[ov]" -map "[oa]" -c:v libx264 -crf 18 -preset medium -r 15 -pix_fmt yuv420p \
  -c:a aac -b:a 128k -ar 48000 -ac 2 -movflags +faststart B-roll试看片_draft.mp4
```

校验：`r_frame_rate == avg_frame_rate == 15/1`、黑段 0、完整解码 OK、帧数 ≈ 时长×15。

## 独立视觉审核与声音校验

- 抽帧拼 contact sheet（每镜 3 个时间点 + 每个接缝前后），用视觉模型**只看图不看创作者解释**，判 `revise` / `ready`
- 重点查：下半屏空窗、人物白化、白雾/黑帧淡入、字幕断词、底部 y78–100% 留空、公司蓝、原画零改动
- **声音校验**：对每个分段 mp4 跑 `transcribe_local.py`，与本镜 SRT 文本比对（特征字覆盖率应 >80%），确认带的是对应段而不是全片或错段

## 实测坑表（全部已修）

| 现象 | 根因 | 修复 |
|---|---|---|
| `font_family_without_font_face` error | fallback 写了系统字体族 | 只写已 `@font-face` 声明的 `"NotoSC"` |
| `contrast_aa_failure` 3.75:1 | 浅蓝小字在浅底 | 改 `#003b7d` |
| `text_occluded` layout error | CTA 卡上沿压住题签文字底部 | 题签上移 / 卡片下移，留 ≥20px |
| 大量 `duplicate_audio_track` warning | lint 扫了项目内多个 composition | 源码移到项目外 `sources/` |
| `overlapping_gsap_tweens` | 两段 tween 边界同一时刻 | 留 0.02s 间隔 |
| `drawElementImage` 渲染失败 | 无 video 的纯 DOM 页触发 fast capture | `--experimental-fast-capture=false` |
| 接缝纯黑帧 | 全屏底板 `opacity:0` 时露出黑色 body | body 底色改 `#eef4fc`；退场不淡出底板 |
| `r_frame_rate=45/1` | concat `-c copy` 时基错乱 | filter_complex 重编码 + 显式 `-r 15` |
| `check --json` 解析失败 | 输出首行是 probe 日志非 JSON | 从第一个 `{` 截取 |

## 本次交付基线

- 4 镜覆盖三种处理方式（保留原画 ×2 / 人物旁动效 / 人物退出全屏），共享「启动开关 01→04」贯穿
- 边界全部压在 SRT cue 上；14.62–21.38s 未出样（已在交付说明中标注为未验证接缝）
- 片尾 3.5s 决策页一次收齐 6 项待定事项，避免 v1/v2/v3 分版确认
- 最终：34.218s / 540×960 / 15fps / 513 帧 / 黑段 0 / 完整解码 OK / 独立视觉审核 `ready`


## 第 6 步 · 完整时间轴成片（v3.4 实测，2026-12-02）

用户确认 6 项待定事项后，把试看片升级为**完整成片**（不是再出一版试看片）：

1. **补第 5 镜**：14.62–21.38s（费曼技巧段，cue 9–11）必须补，否则成片缺 6.76s。新镜沿用「保留原画 + 旁侧动效」，节点按 cue 相对时间 2.04 / 5.16 点亮；预切 `assets/s5.m4a`（`-ss 14.62 -i base.mp4 -t 6.76 -vn`，**`-ss` 必须在 `-i` 前**）。
2. **成片不含决策页**：决策页只属试看片；二维码相关元素整段删除，**不用占位框、不造假码**。
3. **内嵌 18 条口播字幕**：按 SRT cue 把每条字幕换算成相对段起点，写成 `class="clip vp-caption"`，`data-track-index` 从 20 起每条唯一；CSS 用 `left/right` 定位**不要写 `transform`**（会撞 `gsap_css_transform_conflict`）；白字 + `rgba(0,41,86,0.82)` 底板；底部 y78–100% 只放字幕。实测 5 镜 lint 0e/0w，contrast 151 处采样全过。
   - **关键坑（字幕被拦腰截断）**：`bottom: 6.2%` 时，HyperFrames 渲染层在底部约 9%（y≈873/960）处有一条裁切/覆盖线，字幕条下半被整齐切掉、白字只剩上半截，s3 全屏页则露出浅蓝底板。已验证与 `flex` / `min-height` / `z-index` / `overflow` / `!important` 全无关，改盒模型无效；**唯一修法是把字幕条整体上移到 `bottom: 11%`**（整条落在 y≈83–89%，仍在字幕安全区内且不遮挡人物）。修完抽帧放大复核白字上下笔画完整、圆角下沿可见。
4. **共享物件分母随镜头数改**：4 镜→5 镜时 `01/04…04/04` 改 `01/05…05/05`，「按下」终态仍留在最后一镜。
5. **拼接按时间轴顺序**：`s1 → s2 → s5 → s3 → s4`，不是文件编号顺序。
6. **贴回完整音轨**：分段自带音频只用于试看片声音校验；成片贴阶段 A 干净版完整音轨（-14 LUFS），避免逐段按帧取整造成的累积漂移。

```bash
ffmpeg -y -i final_s1.mp4 -i final_s2.mp4 -i final_s5.mp4 -i final_s3.mp4 -i final_s4.mp4 \
  -filter_complex "[0:v][1:v][2:v][3:v][4:v]concat=n=5:v=1:a=0[ov]" \
  -map "[ov]" -c:v libx264 -crf 15 -preset medium -r 15 -pix_fmt yuv420p full_video.mp4
ffmpeg -y -i full_video.mp4 -i 03_干净版成片.mp4 \
  -map 0:v -map 1:a -c:v libx264 -crf 15 -preset medium -pix_fmt yuv420p \
  -c:a aac -b:a 192k -ar 48000 -ac 2 -t <干净版时长> \
  -shortest -movflags +faststart broll-final-preview.mp4
```

`references/templates/broll/shot1..5.html` 是本轮成片版（已过 lint + check，含字幕与第 5 镜），可直接复制改文案。


## 第 7 步 · 底部黑条根治与 1080×1920 高清 final（v3.5 实测，2026-12-02）

用户反馈「视频下方一会有一个黑条条一会没有」。**先量化再动手，不要猜**：

```bash
# 按 0.25s 密集抽帧，逐帧统计底部 y=865..955 近黑像素占比，打印跳变点
ffmpeg -y -i B-roll成片_v1.mp4 -vf fps=4 frames/f_%04d.png
```

实测跳变：`0.00–4.25 / 6.50–12.50 / 14.75–19.25 / 29.50–35.50` 纯黑，其余正常；跳变点正好落在 s1/s2/s5/s4 的镜头起点，s3（无 `<video>`）整段无黑块。抽单镜完整帧确认：t=1.0/3.0 字幕条下方是纯黑，t=5.0/6.0 同一位置是原片桌面画面 → **黑块来自单镜渲染层，不是拼接**。

### 根因

`html,body{background:#000}`（4 个含 `<video>` 的镜头）+ HyperFrames 渲染层在 **y>854（540×960 基准，约底部 11%）有时不绘制 video/DOM 层**，直接露出 body 背景 → 纯黑带。s3 的 body 是 `#eef4fc`，露底时是浅蓝，所以看不出。video 层是否绘制到底部随渲染时序变化，于是黑条「忽有忽无」。

### 实测排除的三种无效修法

| 尝试 | 结果 |
|---|---|
| `#vp-base` 改 `height:118%` + `object-position:center top` | t=1/3 近黑占比仍 0.91，**无效** |
| 加普通 div / `class="clip"` 的恒定底板（height 17%） | y>854 的 DOM 同样被裁掉，只在 video 有画面时才显示，**无效** |
| `base.mp4` 重编码密集关键帧（`-g 30`）消除 seek 警告 | 底部仍露浅蓝空白（light_blank 0.91），**无效** |

结论：**底部 y>854 的渲染层行为不可控，必须在渲染之后、拼接阶段用 ffmpeg 强制恒定**。

### 正解（两层）

1. **composition 侧**：含 video 的镜头 `html,body` 一律 `background:#eef4fc`（禁止 `#000`），消除纯黑露底，作为双保险。
2. **拼接侧**：生成一张 RGBA 底板 PNG —— `y < 854` 全透明（不碰字幕条），`y >= 854` 不透明公司蓝渐变 `#003b7d → #001a3d`，顶部 2px 亮线；HD 版按 `y=1708` 同比例生成。overlay 到 concat 输出上。

```bash
# 5 段 concat + 恒定底板，一步编码（PNG 必须 shortest=1，否则无限编码）
ffmpeg -y -i hd_s1.mp4 -i hd_s2.mp4 -i hd_s5.mp4 -i hd_s3.mp4 -i hd_s4.mp4 \
  -loop 1 -framerate 30 -i bottom_overlay_1080x1920.png \
  -filter_complex "[0:v][1:v][2:v][3:v][4:v]concat=n=5:v=1:a=0[cat];[cat][5:v]overlay=0:0:format=auto:shortest=1[ov]" \
  -map "[ov]" -c:v libx264 -crf 15 -preset medium -r 30 -pix_fmt yuv420p full_video_hd_silent.mp4

# 单文件贴音轨可 -c:v copy，不再二次编码
ffmpeg -y -i full_video_hd_silent.mp4 -i 03_干净版成片.mp4 \
  -map 0:v:0 -map 1:a:0 -c:v copy -c:a aac -b:a 192k -ar 48000 -ac 2 \
  -t 37.312 -shortest -movflags +faststart B-roll成片_高清版.mp4
```

### 高清渲染命令

```bash
node $HF render --quality high --fps 30 --resolution=portrait --crf 15 \
  --experimental-fast-capture=false -o renders/hd_sN.mp4 --quiet
```

`--resolution=portrait` = Chrome `deviceScaleFactor=2` → 1080×1920，**composition 仍是 540×960，CSS 一个 px 都不用改**（宽高比一致且整数倍）。5 镜实测约 6 分钟。

### 必做质检专项：底部一致性

对成片按 `fps=4` 抽帧，统计 `y=0.90H..0.99H` 的近黑占比（应 ≈0）、中心点颜色逐通道标准差（应极小），并生成「底部时间拼图」肉眼复核没有忽有忽无的横带。常规项照旧：分辨率/帧率/时长/黑段/长静音/响度/完整解码。

⑤⑥ 用户已确认「保留」：玻璃拟态 / 长投影 / 共享开关贯穿全片一律不动，本步只改底部安全区底板。


## 第 8 步 · v3.6 默认工序与三条命令（2026-12-03，返工前置拦截）

第 6/7 步里的措施原本是「出问题后再诊断、再修」。v3.6 起**全部升级为无条件默认工序**，不再等用户反馈黑条、不再等官方 seek 警告：

| 原「修复措施」 | v3.6 默认做法 |
|---|---|
| 诊断底部黑条 → 决定叠底板 | **拼接阶段无条件叠加恒定公司蓝底板**（`overlay=...:shortest=1`），并用 `qc_gate.py` 验收 |
| 出现 seek 警告才重编码背景视频 | **资源本地化时默认生成 `base_dense.mp4`**（`-g 30`），替换 `base.mp4` |
| 渲完被 lint 拦 / 抽帧发现字幕截断 | **渲染前必跑 `preflight_composition.py`**，fail 即停 |
| 分多次手敲质检命令 | **渲染后必跑 `qc_gate.py`** 一条命令 |

### 三条命令速查（长指令只留命令，不再每轮重新推演）

```bash
SK=<skill_dir>
# ① 渲染前门禁（写完/改完 composition 之后，任何 render 之前）
python3 $SK/scripts/preflight_composition.py \
  --dir sources/final --mode final \
  --expected-duration 37.312 --check-continuity --json
#    status=fail（退出码 1）→ 停止渲染，按 findings[].fix 修完全部 error 再跑
#    随后照旧 hyperframes lint --json / check --json 全绿

# ② 拼接（5 段 concat + 恒定底板，一步编码；final 贴回完整音轨）
ffmpeg -y -i hd_s1.mp4 -i hd_s2.mp4 -i hd_s5.mp4 -i hd_s3.mp4 -i hd_s4.mp4 \
  -loop 1 -framerate 30 -i bottom_overlay_1080x1920.png \
  -filter_complex "[0:v][1:v][2:v][3:v][4:v]concat=n=5:v=1:a=0[cat];[cat][5:v]overlay=0:0:format=auto:shortest=1[ov]" \
  -map "[ov]" -c:v libx264 -crf 15 -preset medium -r 30 -pix_fmt yuv420p full_hd_silent.mp4
ffmpeg -y -i full_hd_silent.mp4 -i 03_干净版成片.mp4 \
  -map 0:v:0 -map 1:a:0 -c:v copy -c:a aac -b:a 192k -ar 48000 -ac 2 \
  -t 37.312 -shortest -movflags +faststart B-roll成片_高清版.mp4

# ③ 渲染后一次性质检（fail 禁止交付）
python3 $SK/scripts/qc_gate.py \
  --video B-roll成片_高清版.mp4 --audio-src 03_干净版成片.mp4 \
  --width 1080 --height 1920 --fps 30 --tag hd --out-dir renders --json
```

### 实验三断言（做 A/B 变体时必跑）

```bash
python3 $SK/scripts/preflight_composition.py --assert-distinct exp/A.html exp/B.html exp/C.html
python3 $SK/scripts/preflight_composition.py --assert-index shots/index.html sources/final/exp/A.html
```

### 实测验收（2026-12-03，两脚本均在真实资产上跑通）

- 门禁：5 个成片模板 `pass`（0 error）；故意构造的 5 类坏样本（纯黑 body / 字幕 bottom 6.2% / 二维码 / video 缺 id / 未声明字体）全部被对应规则拦下
- 质检：真实高清成片 `pass`（0 error / 0 warning）—— 1080×1920 / 30fps / 1120 帧 / 37.333s / 解码 OK / 黑段 0 / 长静音 0 / −14.1 LUFS / 时长对齐 delta 0.021s / **底部 149 帧 `max_black_ratio=0.0`、中心色标准差 `[0,0,0]`**
- 负向：故意传错 `--width/--fps` 时只剩规格类 2 个 error，底部检查基于 ffprobe 真实宽高、不再给出误导性「黑条复现」结论

按现象查根因与「已验证无效修法」见 `references/troubleshooting.md`；积分复盘与下条视频预估见 `references/cost-control.md` 第六节。
