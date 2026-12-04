# 环境事实、平台坑与已验证修复方案

**平台标注**：`[W]` = 另一台 Windows（原始验证环境），`[M]` = 这台 macOS 15.8.3 / Intel x86_64，`[通用]` = 两边都适用。

**环境是否就绪一律以 `scripts/check_env.py --json` 为准**，不要相信任何「应该装好了」的假设。各机器的实测路径、安装记录与缺失项修复命令见 `environment.md`。下表是历史事实记录，不是状态承诺。

## 已验证的环境事实（历史记录）

| 组件 | 平台 | 状态与位置 |
|---|---|---|
| auto-editor（v29+） | [W] | 主程序在 Python Scripts 目录；[M] 在 `video-pipeline/venv/bin/`，pip 自动拉 macOS 原生二进制 |
| video-use 全套 helper | [W] | `~/.agents/skills/video-use/helpers/`（含本地转写脚本 transcribe_local.py）；[M] 已复制到 `~/.workbuddy/skills/video-use/helpers/` |
| erduo-broll-loop-engineering | [W] | 14 个 skill，宿主链接指向仓库 `stages/<name>/`（勿平铺复制）；[M] 由 v1.1.1 完整环境包安装，macOS 是官方 supported 平台 |
| ffmpeg / ffprobe | [W] | `~/.workbuddy/bin/ffmpeg/`，已写入用户 PATH；[M] `~/.workbuddy/video-pipeline/bin/`（npm 静态包） |
| 本地 Whisper | [通用] | faster-whisper + `large-v3-turbo`（中文精修必须用它，small 错字多会误删）；模型仓库是 `mobiuslabsgmbh/faster-whisper-large-v3-turbo`，不是 Systran |
| HyperFrames 运行时 | [W] | Node 22 + 系统 Edge；[M] 安装器固定目录 `~/Library/Application Support/erduo-hyperframes-broll/`，浏览器用 Chrome |
| API key | [通用] | 全链路不需要任何账号/API key（转写已本地化） |

## 转写链路坑

- **模型下载** [通用]：HuggingFace 主站不通，用 `hf-mirror.com`；镜像不支持 Range 请求（返回 500），必须完整 GET；并发请求触发 429，要严格串行 + 请求间留间隔。统一走 `scripts/setup_model.py`
- **模型仓库名** [通用]：`large-v3-turbo` 对应 `mobiuslabsgmbh/faster-whisper-large-v3-turbo`；`Systran/faster-whisper-large-v3-turbo` 在镜像上 404
- **PyAV 版本冲突** [通用]：PyAV 19 移除了 faster-whisper 需要的 `metadata_errors` 参数 → 脚本内进程级兼容补丁解决，不要动已装包；auto-editor 本身不依赖 PyAV
- **PyAV 19 在 macOS 复现** [M]：本机 pip 装到 `av 19.0.2` 与 faster-whisper 1.2.1 冲突；`inspect.signature(av.open)` 对 C 内置函数会抛 `ValueError`，自检改用主版本号判断。**统一走 `scripts/transcribe_local.py`**（内置幂等补丁），不要降级 PyAV（cp313 无 wheel，需编译）
- **ffmpeg 装不上** [M] Intel Mac：`evermeet.cx` 极慢（5 分钟仅 4.8 MB / 26 MB，超时）；`brew install ffmpeg` 失败（Homebrew 自 2026 起不再为 Intel Mac 提供 bottle，且 `/usr/local/share/man/man5` 不可写）。最终用 npm 静态包 23 秒解决，见 `environment.md`
- **转写 JSON 契约** [通用]：下游只读 `words` 数组（`type`/`text`/`start`/`end`，`spacing` 条目用于断句，`speaker_id` 可选）；注意 words 里混着 spacing 元素，统计词数时要排除
- **ASR 同音漂移** [通用]：同一段话两次转写可能产生不同同音字，以人工校对为准；识别误差（如"晚拖→晚托"）不是口误，禁止照着删
- **auto-editor 默认阈值会误切轻声字** [通用]（v3.2 实测）：原片 -31.8 LUFS 时，70.04s → 49.72s 切掉 20.32s，远超 silencedetect(-35dB) 判定的 ≥1s 静音总量约 12.3s。逐字比对发现误删 `假学习→假学`、`讲给你听→讲给你`、`再往下滑一下`、`在我们有点慢了`。**粗剪后必须转写原片与粗剪版做 difflib 逐字比对**，任何实义丢字即判粗剪不可用，改走保守 EDL（stage-a.md 第 1.5 / 1.6 步）
- **长静音处词级时间戳完全不可靠** [通用]（v3.2 实测）：无 VAD / 含 ≥1s 长静音时，Whisper 把整段当一个 segment，词时间戳按字符比例拉伸（实测 12 词跨 8 秒，中间是 4.93s 长静音）。定剪辑切点改用 `scripts/probe_segments.py` 的 VAD 分句 start
- **ffmpeg `-ss` 必须在 `-i` 之前** [通用]（v3.2 实测，致命且难察觉）：`-i SRC -ss S -t D` 时本机 ffmpeg 把 `-t` 解释成「停止于输入时间戳」而非「输出时长」，实际只取到 `D-S` 秒、余下用静音填充；ffprobe 显示的流时长与音频包数看起来完全正常，只有重新转写才能发现整段音频丢失。正确写法 `-ss S -i SRC -t D`
- **响度归一化后 `spacing=0` 是正常现象** [通用]（v3.2）：底噪被整体抬升约 18dB，Whisper 切不出静音间隔，下游 `pack_transcripts.py` 会把全片当 1 个 phrase。SRT 必须走字符级对齐退化方案，别误判成转写失败
- **峰值余量** [通用]（v3.2）：`loudnorm TP=-0.9` 实测输出 true peak 约 -0.8dBFS（超标 0.1dB）。目标设 `TP=-1.2` 实测 -1.1dBFS，才稳定满足「峰值 ≤ -0.9dBFS」

## 渲染与平台坑 [W] Windows

- **软链接入口失效**：skill 目录是 junction 时，Node 会把入口解析成真实路径导致脚本 main 不执行 → 用真实路径调用
- **spawn .js 报 EFTYPE**：Windows 下脚本直接 spawn 一个 .js 入口会失败 → 需补丁改为由 node 启动（仅 Windows 生效）
- **代理变量大小写冲突**：`HTTP_PROXY`/`http_proxy` 同时存在时 Node 22 可能直接退出 → 渲染前清掉代理环境变量
- **HyperFrames lint 常见拦截**（strict 模式，逐镜头拦）：
  - CSS transform 与 GSAP 动同一属性互相覆盖 → transform 首帧交 GSAP 独占
  - 全屏 overlay 首帧可见无前置 tween → CSS 加 `opacity:0` 静态豁免（接缝不变）
  - 字体 fallback 无 @font-face → 只用已部署字体（如 NotoSC）
- **类名撞车**：字幕组件自带 `.sub{opacity:0}` 等全局样式，自定义类名必须加前缀，否则内容被静默吞掉
- **`<video>` 必须带 id**：否则媒体被冻结（渲染成功但画面不动）

## 渲染与平台坑 [M] macOS Intel

- **erduo 安装器默认不挂 WorkBuddy**：安装器以软链接注册到通用宿主目录（Codex / Claude Code），`~/.workbuddy/skills/` 不会自动出现 14 个 erduo skill，需额外同步；注册后仓库目录不能移动或删除（软链接目标）
- **安装器会检查 ffmpeg/ffprobe**：缺失时询问是否 `brew install ffmpeg`（本机 brew 不可用）→ 运行前把 `bin/` 加进 PATH 即可跳过
- **浏览器复用**：设置 `HYPERFRAMES_BROWSER_PATH` 指向已有 Chrome，避免安装器重复下载浏览器
- **安装器会失败但仍可用** [M]：v1.1.1 `install.mjs --yes --json` 在本机报 `unexpected_error`，诊断 `doctor.mjs` 显示是官方 Skill 校验 `hyperframes_skills_check_payload_missing` 导致事务回滚，14 个项目 Skill 未注册；但 runtime、浏览器、ffmpeg 全部就绪且 `selected_local_render_ready: true`。**不要重跑安装器赌运气**：按 `environment.md` 第八节用软链接手动挂那 14 + 7 个 Skill 即可，跑 `check_env.py` 确认 `status=ready`
- **软链接被 WorkBuddy 正常识别** [M]：挂完用技能列表验证过；仓库目录是链接目标，不要移动或删除，`~/.codebuddy/skills/` 也不是 WorkBuddy 的读取目录
- **官方 Skill 绝不能指向 `.official-skills-stage-*` 暂存目录** [M]（v3.1 致命坑）：安装器用 `mkdtemp` 建该目录，且 `finally` 无条件 `rm(recursive)` 删除。重跑安装器或系统清理会让 7–8 个官方 Skill 全部断链。已实体化到 `~/.workbuddy/video-pipeline/official-skills/`（见 `environment.md` 第九节）
- **自检的断链假阳性** [通用]（v3.1）：`is_symlink()` 对死链仍返回 True，只凭 `is_dir() or is_symlink()` 会把死链算作已安装、`status` 假报 `ready`。必须 `exists()` + `SKILL.md` 可读双重校验。`check_env.py` 已修并新增 `broken_skill_links` 字段
- **安装器 pinned 名单是 8 个不是 7 个** [通用]（v3.1）：`HYPERFRAMES_SKILL_NAMES` 第 8 个是 `media-use`，名字不含 "hyperframes"，按前缀计数会漏挂
- **新会话不继承 `HYPERFRAMES_BROWSER_PATH`** [通用]（v3.1）：安装时手动 export 的变量在新会话为空，HyperFrames 会找不到浏览器。渲染前执行 `check_env.py --json` 的 `env_exports`（含浏览器路径、`HYPERFRAMES_NO_TELEMETRY=1`、`PATH`、`VIDEO_PIPELINE_HOME`）
- **HF 缓存目录不能当 CT2 模型用** [通用]（v3.1）：`~/.cache/huggingface/hub/models--*whisper*` 是 blobs/snapshots 快照结构，没有根层 `model.bin`，传给 `WhisperModel` 必失败。只认 `models/<name>/model.bin`
- **`setup_model.py` 必须用 venv Python** [通用]（v3.1）：它依赖 `huggingface_hub`，系统 `python3` 通常没有 → 直接 ImportError。用 `commands.transcribe_python` 跑；`check_env.py` 纯标准库才可用系统 python3
- **`auto-editor` 必须带 `--no-open`** [通用]（v3.1）：否则剪完会尝试调系统播放器打开成片，非交互环境会卡住或报错
- **非交互执行**：用 `node scripts/install.mjs --yes --json`，不要双击 `Install.command`（它传 `--interactive`，非 TTY 下确认会失败）
- **Node 版本**：erduo 要求 >= 22.20.0；本机 WorkBuddy 自带 22.23.4 满足，安装器不会另装
- **Windows unverified**：erduo 官方明确标注 Windows 未验证，那台机器若要重装，优先用标准 Skill 包手动注册

## 源片问题修复（已验证）

- **源片黑段**：黑场检测扫描全片；短黑段（约 1s、音频正常）用前一帧定格补丁修复，生成修复版源片再进渲染；原始文件保留不动
- **淡入白雾**：原画淡入 >0.3s 会在开场产生"白雾人像"→ 淡入控制在 0.18–0.2s 内并抬高起始不透明度
- **DJI 素材多余流**：带额外数据流与缩略图流，先剥离再喂给剪辑工具

## 工作流纪律（来自真实返工教训）

- **开工先跑 Step 0 自检**（v3）：`python3 scripts/check_env.py --json`，`blocked` 时立即停下并按 `environment.md` 修复，不盲目往下跑；一律用 `commands` 里的绝对路径，不依赖 PATH
- **渲染前先跑 lint 预检**（v2）：把技术契约（`<video>` 带 id、transform 首帧交 GSAP、overlay 首帧 `opacity:0`、类名前缀、已部署字体）逐条静态检查完再渲；strict lint 是逐镜头拦的，渲完才被拦会重复渲染多轮
- 渲染失败先读完整错误清单，同类隐患**一次修干净**再重渲（lint 是逐镜头拦的，逐个修会多跑好几轮）
- 共享组件问题由父级修，镜头内容问题退回原创作者修
- 审核基于静帧采样，过渡手感需提醒用户连播确认
- 大文件下载/长渲染放后台跑，等待期间并行做不依赖它的工作

## 工作流纪律（v3.6 加固，来自 1,070 分真实账单复盘）

- **渲染前必跑 `preflight_composition.py`，fail 即停**（Step 0.5）：本轮 4 个剪辑请求共 292 次工具调用、≥4 轮全量重渲，主要成本不是渲染而是「渲完才发现 → 诊断 → 改 → 重渲」。12 类静态断言把这段前移到零成本阶段
- **渲染后必跑 `qc_gate.py` 一条命令**：别分多次手敲 ffprobe/blackdetect/silencedetect/ebur128/抽帧，每次都会把上下文再滚一轮
- **底部恒定底板与密集关键帧是默认工序，不是修复措施**：不要等用户反馈黑条、等官方 seek 警告才做；拼接阶段无条件叠底板
- **A/B 变体实验必跑实验三断言**：真实发生过「变体文件没写成功、渲染仍复用旧 index.html、跑完 3 个变体结果全废」。先验证文件存在 + 内容互异 + index.html hash 匹配，任一不过即终止
- **门禁自身也要做负向测试**：第一版 `timeline_continuity` 把无 `<video>` 的全屏页跳过后误报「7.96s 时间轴缺口」——这类假阳性会造成无谓返工。正解用累计游标法：无 video 的页按累计时间占位，不参与前后段比较
- **抽帧审核放大到能看见字幕笔画**：缩略 contact sheet 会把「字幕被裁一半」看成「字幕条正常」
- **积分统计必须遍历全部含 `rawUsage` 的记录**：只统计 assistant message 会漏掉 97% 用量（挂 `function_call` 上），详见 `cost-control.md` 第六节
- **工作簿可能被改名/移动**：工作簿改名或移动后旧绝对路径全部失效；交付后把实际路径复述给用户，别只说「已生成」

## 阶段 B 渲染专项坑（v3.3 首次实测跑通）

完整落地路径与坑表见 `references/stage-b-rendering.md`。以下为 lint / check / 渲染 / 拼接四层最易翻车的点：

- **字体族必须 `@font-face` 声明** [通用]：写 `font-family: "NotoSC", "PingFang SC", sans-serif` 会报 `font_family_without_font_face` **error**；只写已声明的族，或给系统字体补一条 `src: local(...)` 的 @font-face
- **对比度 ≥4.5:1** [通用]：浅蓝 `#2b74c9` 小字在浅色玻璃卡上实测只有 3.75:1，被 `contrast_aa_failure` 拦；改用 `#003b7d` / `#102a4c`
- **元素遮挡** [通用]：上层卡片上沿压住题签文字底部会报 `text_occluded`（layout error）；留 ≥20px 间距
- **多 composition 源码放项目外** [通用]：lint 扫项目内所有 `.html`，多个 `<audio>` 会被误判 `duplicate_audio_track`；源码放 `sources/`，每轮只 cp 一个到 `index.html`
- **GSAP tween 边界** [通用]：相邻 tween 首尾同一时刻报 `overlapping_gsap_tweens`；留 ≥0.02s
- **纯 DOM 页面渲染失败** [M]：无 `<video>` 的全屏信息页 / 决策页会触发 `drawElementImage` 快速捕获并报 `canvas requires content=drawable attribute`；渲染必带 `--experimental-fast-capture=false`（或 `PRODUCER_EXPERIMENTAL_FAST_CAPTURE=false`）
- **全屏底板露黑底** [通用]：全屏 overlay 首帧 `opacity:0` 是 lint 静态豁免，但 `body{background:#000}` 会让淡入/淡出期间露出黑底，接缝产生黑帧；该页 body 底色改 `#eef4fc`，且退场时不要淡出底板
- **拼接不要用 concat -c copy** [通用]：实测输出 `r_frame_rate` 错乱成 45/1 并在接缝产生黑帧；用 filter_complex concat 重编码并显式 `-r 15`，校验 r 与 avg 一致、黑段 0
- **check --json 有前缀** [通用]：输出首行是 `[hyperframes] browserGpuMode probe ...`，解析时从第一个 `{` 截取，直接 `json.loads` 整个文件会崩

- **成片内嵌字幕的 clip 契约** [通用]（v3.4 实测）：字幕用 `class="clip"` + 唯一 `data-track-index`（从 20 起，避开 video/audio/动效轨道），时间按「SRT cue − 段起点」换算；CSS 只用 `left/right/bottom` 定位，写 `transform: translateX(-50%)` 会撞 lint。白字 + `rgba(0,41,86,0.82)` 底板实测通过 contrast 检查
- **成片音轨别用分段拼接** [通用]（v3.4 实测）：每段渲染时长按帧向上取整（6.38→6.40s 等），逐段拼接会累积漂移；成片一律 `-map 0:v -map 1:a -shortest` 贴回阶段 A 完整音轨
- **试看片跳过的段必须在成片补齐** [通用]：只出 4 镜 + 决策页会让成片缺 6.76s 内容且时间轴断裂；补齐后按时间轴顺序拼接，别按文件编号顺序

- **HyperFrames 底部约 9% 裁切线** [通用]（v3.4 实测）：`position:absolute` 元素放在 `bottom: 6.2%` 时会被 y≈873/960 处一条水平线整齐截断（字幕条只剩上半、白字缺下半笔画），且不是 CSS 盒模型/`z-index` 问题——改 `display`/`height`/`overflow`/`!important` 全部无效。**修法：把该元素上移到 `bottom >= 11%`**。凡是要放在底部安全区的内容，先用单镜 draft 抽帧放大验证再批量渲染


## 底部黑条与高清 final（v3.5 实测，2026-12-02）

- **「视频下方黑条条忽有忽无」** [通用]（v3.5）：不是字幕条、不是拼接 letterbox。密集抽帧（`fps=4` + 逐帧统计底部 `y=865..955` 近黑像素）可定位：有 video 的镜头在**每个镜头开头约 2/3 时长**底部纯黑、末尾约 2s 才显示画面；无 video 的全屏信息页整段不黑。根因是 **HyperFrames 渲染层在 y>854(540×960 基准) 有时不绘制 video/DOM 层，直接露出 `body` 背景**；这些镜头 `body{background:#000}` 就露纯黑，s3 的 `body:#eef4fc` 露浅蓝所以看不出。
  - **实测无效的三种修法（别再试）**：① `#vp-base` 放大到 `height:118%` + `object-position` —— 黑块依旧（近黑 0.91）；② 加普通 div 或 `class="clip"` 的恒定底板 —— y>854 的 DOM 同样被裁掉，只在 video 有画面时才显示；③ 把 `base.mp4` 按官方警告重编码为密集关键帧（`-g 30`）消除 seek failures —— 底部仍露浅蓝空白（light_blank 0.91）。
  - **正解（两层）**：composition 侧把含 video 镜头的 `body` 全部改成 `#eef4fc`（消除纯黑，双保险）；**渲染之后**在拼接阶段用 ffmpeg 叠加一张恒定不透明的公司蓝底部 PNG（从字幕条下沿 y=854 起，不遮挡白字，上缘 2px 亮线）。这样无论 video 是否绘制，底部都恒定；HD 用同比例坐标 `y=1708`。
  - **拼接滤镜链**：`[0:v]..[4:v]concat=n=5:v=1:a=0[cat];[cat][5:v]overlay=0:0:format=auto:shortest=1[ov]`。PNG 用 `-loop 1 -framerate <fps> -i`，**`shortest=1` 必加**：否则无限 PNG 流会让 ffmpeg 一直编码到超时被杀（实测 300s 未结束）。
  - **质检专项**：对成片按 `fps=4` 抽帧，统计底部 `y=0.90H..0.99H` 的近黑占比（应 ≈0）、中心点颜色标准差（应极小），并生成底部时间拼图肉眼复核。
- **高清 final 渲染** [通用]（v3.5）：`node $HF render --quality high --fps 30 --resolution=portrait --crf 15 --experimental-fast-capture=false -o hd_sN.mp4 --quiet`。`--resolution=portrait` 走 Chrome `deviceScaleFactor=2` 输出 1080×1920，**composition 保持 540×960 不用改**（宽高比必须一致且倍数为整数）。拼接用 `-r 30`；贴音轨时单文件可 `-c:v copy`（多段 concat 才不能 copy）。5 镜实测约 6 分钟。
- **背景视频关键帧** [通用]：HyperFrames 会警告 `sparse keyframes ... seek failures and frame freezing`；重编码 `ffmpeg -i base.mp4 -c:v libx264 -r 30 -g 30 -keyint_min 30 -crf 16 -movflags +faststart -c:a copy base_dense.mp4` 可消除警告、提升逐帧 seek 稳定性（但**不能**单独修好底部露底，仍需上面的恒定底板）。
