---
name: talking-head-video-pipeline
description: 45秒至5分钟中文口播视频智能剪辑与导演流水线 v6.0 开发版：单软件端到端执行，保留原声与原意，执行静音粗剪、Whisper转写、保守去口误、语义节奏规划、开场钩子诊断、动态字幕、B-roll、镜头承接、知识动画、声音设计、竖屏包装与自动质检；本地优先、离线可降级、豆包与WorkBuddy兼容，适配中国大陆网络受限环境，不依赖境外在线服务或云端生成。
agent_created: true
---

# 口播视频智能剪辑与导演流水线（v6.0.0-dev.10 · 保留原生产链路 + V6视觉导演）



## V6.0 开发版集成规则（最高优先级）

**V6 是在原 v4.2 完整生产流水线之上的升级，不是用 Visual Director Alpha 替换旧 Skill。** 阶段 A、Whisper 转写、保守语义删减/EDL、SRT 字幕、原声处理、阶段 B B-roll、HyperFrames 降级渲染、preflight 与 qc_gate 均必须保留。任何升级不得删除或绕过这些已存在的生产模块。

V6 视觉导演模块位于原有阶段 A 之后、阶段 B 镜头创作/渲染之前，负责六态镜头计划、人物保护、镜头运动与知识画面规则。代码位于 `scripts/visual_director/`，规格、样例与模板位于 `v6/`。不得将无声运镜中间片当作最终成片；必须将视觉时间轴与阶段 A 锁定的唯一原声、最终 SRT、B-roll 镜头媒体统一装配，再执行全片 QC。

**FFmpeg 路径规则：** 不得只依赖 `shutil.which()`。优先使用显式参数 / `VIDEO_PIPELINE_FFMPEG`、`VIDEO_PIPELINE_FFPROBE`，其次使用 `VIDEO_PIPELINE_HOME/bin`（默认 `~/.workbuddy/video-pipeline/bin`），再检查已知本机离线目录与 PATH。所有子脚本必须把解析出的绝对路径传递给下游，不得在中途重新按 PATH 查找。禁止为修复 PATH 而擅自修改用户 shell 配置。

**OpenCV 规则：** 人物检测依赖未就绪或检测不可靠时 fail-closed：关闭 overlay / 人物避让依赖的浮层，不得假装检测通过；不影响原有粗剪、字幕、B-roll 和基础渲染链路。

人物检测环境必须独立于豆包 Python 沙箱和 Docling/MCP 环境。首次部署时运行 `python3 scripts/visual_director/setup_vision_env.py`，在 `~/.workbuddy/video-pipeline/vision-venv` 建立隔离环境，并验证 NumPy、cv2、`haarcascade_frontalface_alt2.xml` 文件存在且可加载。只有验证 JSON 返回 `status=pass` 且 `cascade_loadable=true`，才允许调用该环境执行 `analyze_subject.py`；调用时必须使用 `~/.workbuddy/video-pipeline/vision-venv/bin/python`。检测完成后，必须运行 `scripts/visual_director/apply_subject_analysis.py`，将检测结果按源文件、时长、画布校验后写入 shot-plan；失败时清空人物区域并 fail-closed，不得自行补画坐标。详细流程见 `v6/references/subject-detection-runtime.md`。不得复用 Docling 的 cv2，也不得把 pip 安装成功当作检测器可用。

**六态统一合成器：** 阶段 A 锁定 clean A-roll、最终时间轴 SRT 与 EDL 后，必须由 erduo / 当前宿主创作链完成镜头资产，再调用 scripts/visual_director/render_visual_timeline.py 统一装配六种 treatment（speaker / overlay / split / pip / cover / cutaway）。该脚本只负责确定性主时间轴合成，不替代 erduo 的视觉创作权。cover/cutaway 缺少真实媒体资产必须停止；其他状态缺素材可安全退回主持人原画并在报告标记。知识场景 JSON 必须先运行 scripts/visual_director/render_knowledge_scene.py --html-only 生成可编辑的 GSAP composition HTML，再交给 erduo 主引擎按当前父 Skill 流程尝试镜头落位与渲染，并必须核验真实 MP4/PNG 产物；若 erduo 不支持该 HTML，不得伪称完成，应停止并请求用户明确批准 HyperFrames 降级。Vibe-Knowledge 只负责按需生成图像/分层视觉资产，不得误报为最终渲染器；不得把 HTML 直接当作视频素材。HyperFrames 仅是明确降级方案，只有用户明确同意后才可使用 --allow-hyperframes-fallback，并在报告中标注 fallback_engine=hyperframes。

统一合成器必须：每镜按计划裁切 clean A-roll 或使用已批准视觉素材；按顺序拼接；在最终输出阶段只从 clean A-roll 映射一次原声；最后叠加固定底部字幕安全区与最终 SRT；自动执行 qc_gate.py。QC 不通过时禁止交付，报告中必须区分 rendered / qc_pass / qc_fail。

当前开发状态必须如实标注：V6 六态确定性合成器、ASS 字幕与独立 OpenCV 环境引导已迁入开发分支；知识场景 JSON→GSAP HTML 生成已实现但 erduo 实际渲染尚未验收、外部创作 Skill 在豆包宿主内的真实调用闭环、完整 Stage A→B→QC 端到端回归仍未全部验收。不能仅凭模块自检宣称 V6 完整版交付。


## V6 生产执行顺序（默认自动完成，不要求用户手工搬运中间文件）

1. **环境与备份**：执行 scripts/check_env.py --json；原片只读，建立本任务工作目录和源文件备份。若 Stage A blocked，先修复实际缺项，不得假报 ready。
2. **Stage A 保留链路**：按原 pipeline-stage-a.md 执行 auto-editor、Whisper、VAD、保守语义删减、EDL、clean A-roll 与最终 SRT；所有时间码统一以 clean A-roll 为基准。
3. **人物保护**：先检查 check_env.py JSON 中 components.vision_runtime；若未就绪且本任务需要人物保护，首次使用运行 setup_vision_env.py；随后用 vision-venv 执行 analyze_subject.py，再用 apply_subject_analysis.py 校验源文件、时长、画布并写入 shot-plan。分析失败则 fail-closed。
4. **导演计划**：根据口播语义、人物区域与时长生成 v6/examples/shot-plan.example.json 同结构的 shot-plan；执行 validate_shot_plan.py。overlay / split / pip 必须有 asset_ref；不得编造人物坐标或素材来源。
5. **知识画面**：对每个知识场景 JSON 执行 validate_knowledge_scene.py；用 render_knowledge_scene.py --html-only 生成 composition HTML 与本地 assets，再交给 erduo 主引擎按当前父 Skill 流程尝试镜头落位和渲染，并核验实际 MP4/PNG 产物；若不支持该 HTML，停止并请求明确批准 HyperFrames 降级。Vibe-Knowledge 仅提供所需视觉资产。HyperFrames 只有用户明确批准后才可用 --allow-hyperframes-fallback。
6. **B-roll 与资产**：erduo 为唯一 B-roll 主引擎；Wallstreet 提供逐镜调度；Vibe-Knowledge 按需生成图像/分层视觉资产；video-use 只作辅助。每个资产写来源、授权/生成记录、shot_id 和 asset_ref。不得把规划 JSON 当成已生成资产。
7. **统一合成**：完成真实媒体资产后执行 render_visual_timeline.py，输入必须是与 shot-plan.project.source_file 完全一致的 clean A-roll；project.duration_sec / canvas 必须与源片一致。合成器只从 clean A-roll 回贴一次原声，最后叠加最终 SRT 与固定底部安全带。
8. **验收与交付**：不使用 --skip-qc。只有 report.status=qc_pass 才是无降级通过；qc_pass_degraded 表示可选素材缺失并回退主持人画面，必须在交付说明中逐镜列出；qc_fail 禁止交付。最终输出 MP4、SRT、EDL、shot-plan、subject-merge-report、知识场景 HTML/资产、skill-integration-report、render-report、QC JSON 与关键帧联系表。

若任一外部 Skill 无法在当前宿主内真实调用，记录 PARTIAL / BLOCKED 和缺失能力；不得伪造调用日志。不得要求用户把中间文件在豆包、WorkBuddy 或其他软件之间手动搬运。

## v4.1 单软件端到端执行规则（最高优先级）

**一次剪辑任务只允许使用一个宿主软件：豆包或 WorkBuddy，二选一。禁止把导演、剪辑、渲染、质检拆给两个软件协作，也不得要求用户在两个软件之间搬运文件或提示词。**

1. 开始任务时确认当前宿主软件，并在本次任务全程保持不变；用户未指定时，使用当前对话所在的软件，不擅自切换。
2. 当前宿主软件独立负责：读取素材 → 理解口播 → 生成剪辑/导演计划 → 执行剪辑与渲染 → 质检 → 交付。不得把另一个软件写成必需的下一站。
3. 先检测当前宿主是否同时具备本地文件读取、终端/脚本执行、FFmpeg及渲染环境访问能力。能力齐全则在当前软件内跑完整流程；缺少能力则明确指出具体缺项，并在当前软件可完成的范围内交付，不得伪称已渲染。
4. **豆包模式**与**WorkBuddy模式**只是两种独立运行配置，不是前后工序。每种模式都必须从输入素材开始，且只能使用当前软件实际拥有的工具和权限。
5. 阶段 A 默认由当前宿主单智能体完成；阶段 B 的 erduo 原生质量流程需要当前宿主支持其独立 Director / fresh Creator / Parent / Reviewer 上下文。仅在宿主原生支持时启用内部多智能体；不支持时必须标记 PARTIAL，不得用同上下文角色扮演冒充独立审美审核。任何子任务不得转交给另一款软件。
6. 运行日志与交付报告必须注明本次宿主软件、已实际执行的命令、通过/失败的检查项，以及未执行的环节。没有真实命令执行或渲染产物时，不得报告“剪辑完成”。
7. 用户更换宿主软件时，视为下一次独立任务；不得要求两款软件同时在线或共享上下文。

## v4.2 专业 Skill 集成规则（必读）

执行阶段 B 前必须读取 `references/skill-integration-contract.md`。本仓库不打包或自动安装四个外部 Skill；必须在当前宿主 Skill 根目录中发现真实安装。四个外部 Skill 不是平级剪辑引擎：

- **erduo-broll-loop-engineering：唯一 B-roll 创作/镜头工程主引擎**；必须读取本机父 Skill 的真实 `SKILL.md`，按其当前版本执行。上游要求独立 Director、fresh Creator、Parent 渲染和独立 Reviewer；宿主不支持内部独立上下文时只能标记 PARTIAL，不能伪称完成完整接力。
- **Wallstreet：镜头调度模块**；为 erduo Director 提供逐镜景别、镜头运动、主持人状态、转场机制和承接对象，不另建第二套最终分镜。只借镜头语言，不调用其完整渲染、混音或配音链。
- **Vibe-Knowledge：视觉资产模块**；按镜头需要生成图片/分层插画，并把真实生成文件交给 erduo 使用。不得把它降级为“参考几种 SVG 动效”；不得调用它的 TTS、默认 BGM、cine 或最终成片链。付费生图先估价、获用户同意。
- **video-use：转写阅读/时间线分析辅助**；只调用已验证兼容的 `pack_transcripts.py` / `timeline_view.py` 和兼容的正确性规则，不调用它的 Scribe 云转写、render.py、grade.py 作为第二套剪辑引擎。

主流水线负责阶段 A、模块路由、时间码契约、总合成和质检；不再用自有 HyperFrames 通用模板静默替代 erduo 的 B-roll 创作。只有 erduo 缺失或当前宿主不兼容时，才可在同一宿主内使用 HyperFrames 降级路径，并必须先向用户说明降级，不得宣称等同于 erduo 原生质量闭环。

每次任务必须交付 `skill-integration-report.json`，分别记录每个模块 available / invoked / skipped / blocked / partial、实际读取路径、实际执行工具、输出文件与失败原因。安装存在不等于调用成功。

## v4.0 总导演规则（必读）

目标是把45秒至5分钟中文口播剪成节奏自然、信息清楚、视觉有记忆点、可发布的短视频。执行前必须读取 skill-integration-contract.md、viral-editing-director.md、duration-profiles.md、agent-compatibility.md、mainland-network.md、transition-recipes.md、director-plan.schema.json 和 validate_director_plan.py。

总原则：阶段A保留原有两步剪辑与保守EDL；阶段B由 erduo 主引擎制作 B-roll，Wallstreet 提供逐镜导演调度，Vibe-Knowledge 按需提供真实生成的图片/分层视觉资产，video-use 提供兼容的转写阅读与时间线检查。本仓库自有 HyperFrames + GSAP 通用模板仅作为 erduo 不可用时的明确降级路径，不得静默取代 erduo。不得把第二套完整渲染器、云端配音或联网字体设为必需依赖。

1. 识别目标时长和内容类型，按时长档选择节奏密度，不以固定“每几秒必须切镜”作为硬规则。
2. 识别钩子、冲突/反差、核心观点、证据、解释、结论和CTA。默认不创造新事实；重排时保留源时间码并避免重复。
3. 生成导演计划JSON，包含镜头时间、口播锚点、观众获得的信息、画面处理、视觉家族、转场、素材和事实状态；运行 validate_director_plan.py，失败不得渲染。
4. 主持人先建立信任；抽象概念、数字、列表、因果机制才用图解。全屏信息镜必须不透明底板，不遮脸和字幕安全区。
5. 原声优先，音乐/音效不得盖过人声；未经授权不生成配音。
6. 45秒短片压缩铺垫；5分钟短片按段落安排峰谷、章节视觉和主持人回归，不持续高频闪切。
7. 渲染后执行 preflight、qc_gate 和关键帧复核。无可用渲染环境时交付计划、EDL/SRT和依赖清单，不得声称成片已完成。

## 概述

本技能固化一套已在生产中多轮验证的口播视频后期流程，分两个阶段：

- **阶段 A · 两步剪辑**：auto-editor 粗剪（只切长空白）→ 本地 Whisper 精修（去口误/重复句）→ 输出干净版成片 + SRT/逐字稿
- **阶段 B · 专业 B-roll 创作**：以 SRT 为时间轴骨架，由 erduo 主引擎制作 B-roll；Wallstreet 提供镜头调度字段，Vibe-Knowledge 按需生成图片/分层资产，video-use 提供兼容的转写阅读与时间线辅助；本仓库自有 HyperFrames + GSAP 模板仅为用户明确同意后的降级路径；erduo 自身锁定的 HyperFrames runtime 仍是其正常主链。

**v3 变更**：新增 Step 0 环境自检与按结果路由；新增 `check_env.py` / `transcribe_local.py` / `setup_model.py` 三个确定性脚本；新增 `references/environment.md` 记录实测路径与跨平台差异。已验证的剪辑参数、风格规范、三档成本开关与质检项全部保留。

**v3.1 二次自检加固**（实测验证过，见 `references/environment.md` 第九节）：官方 8 个 HyperFrames Skill 已从"会被安装器自动删除的临时暂存目录"实体化到长期目录；自检修掉断链假阳性（死链不再被算作已安装）、`stage_b` 漏检官方技能、HF 缓存模型假报；新增 `env_exports` 与 `broken_skill_links` 字段；`setup_model.py` 支持 `VIDEO_PIPELINE_HOME` 并幂等；`transcribe_local.py` 兼容模型绝对路径。

**v3.2 实测加固**（首次真实口播交付，见 `references/environment.md` 第十节）：新增「粗剪保守性校验」——auto-editor 默认阈值对偏轻原片会误切轻声字，粗剪后必须逐字比对原片/粗剪转写，发现丢字即改用保守 EDL；新增 `scripts/probe_segments.py`（VAD 分句，解决长静音处词时间戳失真）、`render_edl_template.py` / `build_srt_template.py` 两个参考实现；固化 ffmpeg `-ss` 前置、两遍线性响度归一化、以及归一化后 `spacing=0` 时的字符级对齐 SRT 退化方案。

**v3.3 阶段 B 首次跑通**（真实口播片 4 镜 + 决策页试看片，34.218s，见 `references/stage-b-rendering.md` 与 `environment.md` 第十一节）：新增 `references/stage-b-rendering.md`（HyperFrames 确定性渲染路径：资源本地化、项目结构、composition 契约、lint 预检、渲染命令、拼接、审核）与 `references/templates/broll/` 5 个可直接改用的 composition 模板；固化 9 个实测坑（字体族声明、对比度、元素遮挡、lint 多文件误报、tween 边界、fast capture 失败、全屏底板露黑底、concat copy 时基错乱、check JSON 前缀）。**阶段 B 从"仅前置条件就绪"变为"渲染链路已真出片"**。

**v3.5 底部黑条根治 + 高清 final 实测**（2026-12-02，见 `references/stage-b-rendering.md` 第 7 步）：用户反馈成片底部「黑条条忽有忽无」。密集抽帧量化后定位为 HyperFrames 渲染层在 y>854(540×960 基准) 有时不绘制 video/DOM，露出 `body{background:#000}` 形成纯黑带；s3 因 body 为浅色而无此现象。实测排除三种无效修法（放大 video 高度、加 DOM 底板、背景视频重编码密集关键帧），**正解 = composition 的 body 一律 `#eef4fc` + 渲染后用 ffmpeg overlay 一层恒定不透明的公司蓝字幕安全区底板**（从字幕条下沿 y=854 起，不遮挡白字；`-loop 1` 的 PNG 次输入必须配 `overlay=...:shortest=1` 否则无限编码）。新增高清 final 路径：`--resolution=portrait --quality high --fps 30 --crf 15`（DPR=2，composition 保持 540×960），并新增「底部一致性」质检专项（密集抽帧验证无纯黑且颜色恒定）。用户已明确 **⑤ 玻璃拟态/长投影/共享开关手感保留、⑥ 开关贯穿全片保留**，不得再追问。

**v3.6 返工前置拦截 + 实测账单校准**（2026-12-03，见 `references/cost-control.md` 第六节、`references/troubleshooting.md`）：用本会话 452 条 `rawUsage.credit` 原始记录复盘，全流程 1,070.38 分，其中真正剪片 617.53 分（较旧工作流 3,997 分降 84.6%）；4 个剪辑请求共 292 次工具调用、≥4 轮全量重渲、41 次诊断/实验脚本。**结论：积分不花在渲染上，花在「渲完才发现 → 诊断 → 改 → 重渲 → 复检」的串上**。因此新增：① `scripts/preflight_composition.py` 把 12 类实测坑变成渲染前静态断言（fail 即停，退出码 1）；② `scripts/qc_gate.py` 把分散的 ffprobe/blackdetect/silencedetect/ebur128/抽帧/底部一致性收成一条命令；③ `references/troubleshooting.md` 按现象索引的故障速查（含每种坑的「已验证无效修法」，禁止重新试错）；④ 实验三断言契约（变体互异 + index.html hash 校验），杜绝「变体没写成功却拿旧 index.html 渲染」的白跑；⑤ 底部恒定底板与密集关键帧从「修复措施」升级为**默认必做工序**，不再先诊断再修。两脚本均已在 5 个成片模板与真实高清成片上做正向 + 负向测试通过。

**v3.7 样式多样化 + 内容图解 + 结尾节奏 + 停顿剪辑精进**（2026-12-03 用户反馈固化，完整规范见 `references/broll-variety.md`）：用户反馈第二条片的 B-roll「一个这么生成后其他的也都一个样」，并明确**用样式复制来省积分不可取**。固化四组规则：① **v3.7历史规则**——当时采用单片≥3种视觉骨架；v4.0已改为按时长分档（45–75秒至少2种、75–180秒建议≥3种、180–300秒建议3–5种），同一骨架最多连续1镜，内容不适合时可说明例外；每条片沉淀1–2个新骨架回模板库跨项目轮换；② **概念驱动图解**——通读 SRT 列出被点名的方法论清单（番茄钟/费曼/艾宾浩斯…），先 WebSearch 检索其标准呈现再设计专属可视化，禁止通用竖轴硬套；新增 shot6（全屏概念图解·番茄钟圆盘/循环）、shot7（对比双卡+VS+判定条）、shot8（关键词大字报）三个异构骨架模板，均通过 preflight 门禁与 lint（与 shot1/2 同构问题画像）；③ **结尾节奏规范**——尾句 cue 后画面停留 ≥1.2s、落版/CTA ≥2.5s、音频 0.6–0.8s 淡出、画面淡出到 #eef4fc 禁止淡黑；④ **停顿剪辑精进**——margin 按静音分位数自适应（只切 ≥P90 或 ≥1.0s）、句间保留 0.15–0.35s 自然间隙、重复检测细化到 ≥8 字字级窗口、粗剪复核收紧到 silencedetect -35dB/0.3s 并抽听 ≥3 个切点。

**v3.9 镜头调度 + 素材承接互补迭代**（2026-12-04，方法吸收自外部参考片/仓库，完整规范见 `references/director-patterns.md`）：核心需求不变——继续以门禁前置、素材复用、减少重渲来降积分，不新增第二套导演链或渲染器。四组增量：① **段落级调度**——主持人是全片地面，证据成块进出、讲完明确回归；低硬切频率、高信息状态密度，不每句换特效；② **导演表契约**——分镜 plan 每镜必填 `says`（观众多懂了什么）、画面状态、素材与形态、承接对象（接住上一镜的哪个物件/数字/人物/标题）、镜头目标、节奏作用；③ **素材多形态承接**——同一份素材登记演进链（卡片→推满 / 截图→刷黄→大数字等），一份素材出 2–3 个状态，不用完就扔、不硬塞；④ **镜头语法与转场**——挂墙浮动窗、画框推满、数字落地、桌面到立体、窗口回归、前景钉住底下换料六种语法；转场先有承接对象再选（窗口缩入长出/画框推满/图形覆盖/硬切），禁止随机叠化与无目的推镜。新增 shot9（主持人+浮动证据窗）、shot10（递进链落到结论）两个骨架模板，模板库共 11 个、6 种家族。明确不搬：深蓝织金皮肤、底部黑条、美式红绿语义、逐站确认、自研渲染器、40% 真素材硬配额。

**执行总原则：接到完整委托后连贯跑完，中间不停下来问；只有真正阻塞的决策点（素材用途不明到无法成镜、环境阻塞）才暂停。默认不再设"试看片 → 等用户确认 → 再出 final"的硬门禁。**

## Step 0 · 安装校验（v3.8 新增 · 新机器/新版本第一次开工必跑）

换机器、刚装完包、或怀疑「装的是哪一版」时，第一条命令是包自检而不是环境自检：

```bash
python3 <skill_dir>/scripts/selftest.py            # 人读；fail 退出码 1
python3 <skill_dir>/scripts/selftest.py --json     # 机读
```

它只读、离线、纯标准库，验六件事：**必需文件齐不齐 / frontmatter 合法 / VERSION 与 SKILL.md 版本一致 / 9 个 Python 脚本能否编译 / 文档里的 references 与 scripts 交叉引用有没有断链 / 11 个模板逐个放进空项目跑渲染前门禁是否 0 error**。

三个脚本的分工，别混用：

| 脚本 | 回答什么问题 | 何时跑 |
|---|---|---|
| `selftest.py` | 这份**包**完整、没被改坏吗 | 安装后 / 升级后 / 换机首跑 |
| `check_env.py` | 这台**机器**的依赖齐吗（ffmpeg / auto-editor / Whisper / HyperFrames） | 每次开工 |
| `preflight_composition.py` | 这个 **composition** 能渲吗 | 每次渲染前 |

安装与升级一律走一键脚本（可重复执行，幂等；旧版自动备份到 `~/.workbuddy/skill-backups/`）：

```bash
bash <skill_dir>/scripts/install.sh <包.zip 或 解压目录>     # 安装/升级
bash <skill_dir>/scripts/install.sh <包.zip> --dry-run      # 只预演
```

第一次装完记得把环境变量落盘一次，之后新会话 `source` 即可，不必再手敲 export：

```bash
python3 <skill_dir>/scripts/check_env.py --write-env ~/.workbuddy/video-pipeline/env.sh
source ~/.workbuddy/video-pipeline/env.sh
```

## Step 0.2 · 环境自检（每次开工第一步，不可跳过）

**在执行阶段 A 或阶段 B 之前，必须先跑：**

```bash
python3 <skill_dir>/scripts/check_env.py --json
```

脚本纯标准库、只读、不联网、不安装，输出所有组件的真实绝对路径（JSON 的 `commands` 字段）与三档状态。**按 `status` 路由，不要凭经验假设环境已就绪：**

| status | 含义 | 动作 |
|---|---|---|
| `ready` | 阶段 A / B 依赖齐全 | 正常跑，用 `commands` 里的**绝对路径**调用工具 |
| `degraded` | 阶段 A 可用、阶段 B 有缺 | 只跑阶段 A（干净版 + SRT），明确告知用户 B-roll 暂不可用及缺什么 |
| `blocked` | 阶段 A 也缺 | **停下**。按 `references/environment.md` 列出缺失项与修复命令，不盲目往下跑、不现场摸索安装 |

四条硬规则：

1. **一律用 `commands` 里的绝对路径**（`ffmpeg`、`ffprobe`、`auto_editor`、`transcribe_python`、`whisper_model`、`browser`），不要假设 PATH 已配置——非交互 shell 的 PATH 常与用户终端不同
2. **进入阶段 B 渲染前，先逐条执行 JSON 里 `env_exports` 的 export 语句**（`HYPERFRAMES_BROWSER_PATH`、`HYPERFRAMES_NO_TELEMETRY`、`PATH`、`VIDEO_PIPELINE_HOME`）。这些是上次安装时手动 export 的，**新会话不会继承**；不设置会导致 HyperFrames 找不到浏览器
3. **转写必须走 `scripts/transcribe_local.py`**（内置 PyAV >= 19 兼容补丁，输出与 video-use 兼容的 `words` JSON）；不要临时重写转写脚本。用 `commands.transcribe_python` 运行，模型用 `--model-dir <commands.whisper_model>`（该值是**绝对目录路径**，不是模型名）
4. **缺模型时**用 `commands.transcribe_python` 跑 `scripts/setup_model.py --model large-v3-turbo`（串行下载、可重试、走国内镜像、幂等）。⚠️ 不能用系统 `python3`：该脚本依赖 `huggingface_hub`，只有 venv 里有；`check_env.py` 是纯标准库才可以用系统 python3

**另外注意 `broken_skill_links` 字段**：非为空说明有技能软链接指向已删除目录，必须先按 `references/environment.md` 修复，否则 `ready` 也不可信。

自检把"试探环境"从大模型推理变成一次确定性命令，是省积分的关键一步：环境不对时立即停下，避免一路 `command not found` 后现场排障烧掉整轮积分。

## Step 0.5 · 渲染前静态门禁（阶段 B 必跑，v3.6 新增）

**在写/改完 composition 之后、跑任何 `hyperframes render` 之前，必须先跑：**

```bash
python3 <skill_dir>/scripts/preflight_composition.py \
  --dir <sources/final> --mode final \
  --expected-duration <干净版时长> --check-continuity --json
```

`status=fail`（退出码 1）**立即停止渲染**，按 `findings[].fix` 一次修完所有 error 再重跑。warning 不阻断但必须一次看全。这一条把本轮最贵的返工（渲完才发现字幕被截断、body 纯黑、字体未声明、二维码残留、时间轴缺口）全部前移到零成本阶段。

门禁覆盖 12 类断言：纯黑 body、字幕 `bottom<11%`、video 缺 id/media-start、root 契约与 9:16、字体未 `@font-face`、字幕 clip 契约与 track-index 唯一、字幕块含 `transform`、GSAP 主时间轴唯一、单文件多 `<audio>`、final 模式二维码/决策页残留、时间轴覆盖与段间连续性、项目目录混入多 HTML。

配套两条实验断言（做 A/B 变体实验时**必须**跑，防止白跑一轮）：

```bash
python3 <skill_dir>/scripts/preflight_composition.py --assert-distinct exp/A.html exp/B.html exp/C.html
python3 <skill_dir>/scripts/preflight_composition.py --assert-index shots/index.html sources/final/exp/A.html
```

## 用户硬性偏好（每次任务都必须遵守，优先级最高）

1. 保持口播者的大白话表达逻辑与顺序，严禁调换语句顺序
2. 不过度剪辑、不为快节奏牺牲呼吸感；0.4–0.9s 的自然换气必须保留
3. 拿不准是不是口误的地方，宁可保留，绝不误删
4. 剪辑阶段两步连贯跑完，中间不停
5. 默认直接出全片 final，不设"先出试看片等确认"的硬性暂停；仅当用户明确说"先出个样/内部草稿/给我看看风格"时才先出短试看片
6. 素材按内容对应使用，不为用完而硬塞；用途不明的素材在试看片/决策页标出让用户定
7. 公司标准色 **#004da2**：所有动效/B-roll 生成元素的上色以它为核的蓝色阶
8. 最终成片**内嵌口播字幕**（按 SRT cue 逐条对齐，白字 + 公司蓝半透明底板，置于底部 y78–100% 字幕安全区）；SRT / 逐字稿 / 带时间码 md 仍单独交付，便于后期替换文案
9. 原片画面（环境色、人脸、肤色、背景画质）一个像素都不动，标准色只作用于生成的叠加层
10. **B-roll 样式多样性（v4.0按时长分档）**：45–75秒至少2种、75–180秒建议≥3种、180–300秒建议3–5种视觉骨架；内容不适合时可说明例外。禁止同一骨架换文案批量复制；省积分不得以样式复制为代价
11. **内容概念必须图解（v3.7 新增）**：内容点名的方法论（番茄钟/费曼学习法等）先检索理解，再设计专属可视化呈现，不用通用模板硬套
12. **结尾不仓促（v3.7 新增）**：尾句后画面停留 ≥1.2s、落版 ≥2.5s、音频淡出收束，禁止戛然而止
13. **镜头要有承接、素材要复用（v3.9 新增）**：每镜写清接住上一镜的哪个具体物件/数字/人物/标题；同一素材多形态承接，不用完就扔、不硬塞；转场有明确视线落点，禁止随机叠化与无目的推镜

## 成本档位开关（进入阶段 B 前必须先判定）

**默认走「质量档」（erduo 当前原生质量流程），无需询问用户。** 用户明确提出节省积分或仅需草稿时，才降低视觉资产数量或选择降级路径；不得为了省成本静默绕开 erduo 的独立审美闭环。

| 档位 | 触发语 / 场景 | 阶段 B 结构 | 独立视觉审核 |
|---|---|---|---|
| **质量档（默认）** | 日常更新、常规招生片、无特别说明 | erduo 当前版本的 Director → fresh Creator → Parent 渲染 → 独立 Reviewer → 定点返修；Wallstreet 与 Vibe 按镜头需要参与 | 完整独立审美审核与返修闭环 |
| **经济档** | "省积分 / 少生图 / 经济档" | 保留 erduo 主流程和独立审核；优先复用素材、减少非关键生图、降低非必要复杂镜头 | 完整独立审美审核；不得用同构模板复制替代创作 |
| **极简档** | "先随便出个样 / 内部草稿 / 给自己看 / 快速预览 / 别太费积分" | 仅用户明确接受降级后使用单上下文或 HyperFrames fallback | 至少一次真实画面检查；标记 PARTIAL / draft，不冒充 erduo 完整质量流程 |

**不可突破的底线：无论哪一档，独立视觉检查至少保留一次。** 实测 7 轮 B-roll 的审核每轮都判 `revise`，且阻塞项都是真实可见缺陷（下半屏空窗、人物白化、白雾淡入、字幕断词）——创作者自审有确认偏误，漏到交付再由用户打回，代价是一整轮 500–900 积分。

完整档位定义、实测积分基线、每档预估与决策树见 **references/cost-control.md**。

## 已确认的默认偏好（2026-12-02 用户确认 · 勿再就同一批事项追问）

| 事项 | 默认做法 |
|---|---|
| 公司标准色 | `#004da2` 及蓝色阶，**已确认**，直接用 |
| 海报 / 证书 / 产品图 | 授权已确认，可入画；**本地没有真实素材文件时不伪造、不造假图**，拿到文件后按小尺寸玻璃卡插入 |
| 二维码 | **一律不放**，占位框也不要，禁止伪造假码；决策页里也不再列这一项 |
| 字幕 | **成片需要字幕**：按 SRT cue 内嵌到每个 composition；底部 y78–100% 为字幕安全区，**字幕条 `bottom` 必须 ≥11%**（渲染层在底部约 9% 有裁切/覆盖线，6.2% 会被拦腰截断），字幕是唯一占用元素 |
| 素材决策页 | 只出现在试看片，**成片必须整段移除** |
| 未出样段 | 试看片跳过的段在成片必须补齐，时间轴要连续 |
| 玻璃拟态 / 长投影 / 共享开关 | **用户已确认「保留」**：原设计全保留、贯穿全片不再改动，不再解释名词或追问；共享开关分母随镜头数改 |
| 底部黑条 / 字幕安全区 | **禁止出现忽有忽无的黑条**：composition 的 `body` 一律 `#eef4fc`（禁用 `#000`）；拼接阶段叠加恒定不透明公司蓝底板（见 stage-b-rendering.md 第 7 步） |
| 渲染前门禁 | 阶段 B 每次渲染前必跑 `preflight_composition.py`，`fail` 即停止渲染；A/B 变体实验必跑实验三断言 |
| 底板 / 关键帧默认工序 | 拼接阶段**无条件**叠加恒定公司蓝底板、背景视频**默认**重编码密集关键帧；不再「先诊断黑条再决定修」（见第 8 步） |
| B-roll 样式多样性（v4.0） | 按时长分档设置骨架数量；同骨架最多连续1镜、占比≤50%；内容不适合时记录例外；模板库按需混用（见 references/broll-variety.md） |
| 镜头承接与素材复用（v3.9） | 每镜 `says` + 承接对象写清；素材多形态演进；段落调度主持人↔证据↔回归；转场有视线落点（见 references/director-patterns.md） |
| 概念图解（v3.7） | 内容点名的方法论**先 WebSearch 检索再设计专属可视化**；映射表见 broll-variety.md 第二节 |
| 结尾节奏（v3.7） | 尾句 cue 后停留 ≥1.2s、落版 ≥2.5s、音频 0.6–0.8s 淡出、淡出到浅色**禁黑** |
| 其余未明确项 | **按最优解直接执行**，不为拿不准的细节停下来问 |

## 控制积分的执行纪律（优先级高于降档，四条都零质量风险）

按以下顺序执行，**先把不损质量的优化吃干净，再考虑降档**：

1. **一条视频开一个新会话**：实测同一会话内 `inputTokens` 会累积到 25 万并每轮全额重算，这是积分爆掉的主因。切断历史可砍 30–40% input，效果比降档还大，画质零影响
2. **一次把要求收齐、中途不分版**：公司色、字幕、手感等已固化偏好直接执行，不再追问；真正拿不准的少数事项在交付说明里一次性列清，不在渲染中途停下来等确认，禁止 v1/v2/v3 分版（实测分 3 版多花约 900 积分）
3. **渲染前先门禁、再 lint/check**：Step 0.5 的 `preflight_composition.py` 拦截已知坑，随后 `hyperframes lint --json` + `check --json` 收齐平台级问题，**一次修完再渲**。实测「渲完才发现」是积分的主要去向（4 个剪辑请求 292 次工具调用、≥4 轮全量重渲）
4. **渲染后一条命令质检**：`scripts/qc_gate.py` 一次跑完规格/解码/黑段/静音/响度/时长对齐/底部一致性/审核拼图，别分多次手敲命令反复滚上下文
5. **最后才考虑降档**：仅当上述都做完仍嫌贵，才按档位开关降级

## 流程路由

| 用户诉求 | 走哪条路 |
|---|---|
| "剪干净版 / 去停顿 / 去口误重复" | Step 0 自检 → 阶段 A 全程（见 references/pipeline-stage-a.md） |
| "转写逐字稿 / 生成 SRT 字幕" | Step 0 自检 → 阶段 A 第 3 步（对成片重新转写对齐后导出） |
| "动效包装 / B-roll / 试看片 / 最终成片" | Step 0 自检 → 阶段 B（见 references/pipeline-stage-b.md），需要 SRT 时先跑阶段 A 第 3 步；**先判定成本档位**；**样式多样性与概念图解硬规则见 references/broll-variety.md（出分镜 plan 前必读）**；**镜头调度、承接对象与素材演进链见 references/director-patterns.md（v3.9，出 plan 前必读）**；**落地命令、composition 契约与实测坑见 references/stage-b-rendering.md，可从 references/templates/broll/ 的 shot1–10 按时长档选择合适数量的骨架混用** |
| "省积分 / 控制成本 / 降级 / 换档位" | 见 references/cost-control.md |
| "环境检查 / 依赖没装 / 换机器 / 装工具" | Step 0 自检 → 见 references/environment.md 的安装记录与修复指引 |
| "安装/修复 auto-editor、video-use、erduo、Whisper、ffmpeg" | 见 references/environment.md 与 references/pitfalls.md |
| "减少出错 / 少返工 / 积分复盘 / 这次花了多少分 / 成片在哪 / 找不到文件" | 见 references/troubleshooting.md（按现象速查）与 references/cost-control.md 第六节（本机实测账单）；工作簿改名时成片在实际工作簿目录下，不要按旧绝对路径找 |

## 阶段 A · 两步剪辑（概要）

详细步骤、命令与已验证参数见 **references/pipeline-stage-a.md**。骨架：

1. **预处理**：用 `commands.ffprobe` 探测规格；DJI 素材先剥离多余数据流/缩略图流
2. **auto-editor 粗剪**：用 `commands.auto_editor`；先静音探测定 margin（经验值 0.5–0.6s，只切片头/片尾/≥1s 长空白），粗剪后复核无 ≥1s 静音、无碎片切口；**随后必须逐字比对原片与粗剪转写，发现轻声字被误切则改走保守 EDL**（见 stage-a.md 第 1.5 / 1.6 步）
3. **本地转写精修**：用 `commands.transcribe_python` 跑 `scripts/transcribe_local.py --model-dir <commands.whisper_model>`；只删客观确认的重复/口误，切点放静音里 + 30ms 音频淡变；响度归一化 -14 LUFS；**v3.7 精进项见 broll-variety.md 第四节**（margin 分位数自适应、句间保留 0.15–0.35s、字级重复检测、复核 -35dB/0.3s + 抽听切点）
4. **成片复核**：重新转写确认删减正确、扫黑段/长静音/削波
5. **字幕交付**：对最终成片重新转写导出 SRT + 逐字稿 txt + 带时间码 md（含同音字校对表与待确认清单）

## 阶段 B · 动效包装（概要）\n\n**V6 调用证据门禁：** 每次任务开始时先用 `scripts/skill_integration_report.py init` 创建 `skill-integration-report.json`；每次真实读取/调用 erduo、Wallstreet、Vibe-Knowledge、video-use 后，使用 `record` 写入 action、退出码和真实存在的证据/产物；结束时执行 `finalize`。禁止仅凭安装存在记录 invoked。详细命令见 `references/skill-integration-reporting.md`。

详细 SOP、镜头规划规则、专业 Skill 调用契约与质检项见 **references/pipeline-stage-b.md** 和 **references/skill-integration-contract.md**；**HyperFrames 降级路径、命令、实测坑与可复制模板见 references/stage-b-rendering.md**。骨架：

1. 读取 skill-integration-contract.md 与当前外部 Skill；依托 SRT 通读理解全片内容，由 erduo Director 负责最终镜头边界，Wallstreet 的 camera_direction 作为导演输入 → 逐段定为三种处理之一：**保留原画 / 人物旁动效 / 人物退出全屏**；**v3.7：列概念清单 + 按 broll-variety.md 确保按时长分档检查视觉家族数量（45–75秒至少2种；更长视频建议≥3种）**；**v3.9：按 director-patterns.md 写导演表（says/承接/素材形态），段落级调度主持人与证据**
2. **按档位**执行 erduo 当前版本的创作接力：质量档完整独立上下文闭环；经济档保留闭环、减少非关键资产成本；极简档仅在用户明确同意后降级
3. Vibe-Knowledge 对需要的镜头生成真实图片/分层资产并登记；erduo Creator 使用 Wallstreet camera_direction 与 Vibe 资产制作逐镜 B-roll；Parent 渲染并由独立 Reviewer 实际审看。只有用户明确接受降级时，才使用本仓库模板与 HyperFrames fallback。
4. 主流水线按时间码把 erduo 镜头与阶段 A 干净版、原声和字幕合成；若走 HyperFrames fallback，则按 stage-b-rendering.md 的 preflight、底部底板和编码规则执行；**结尾镜按 broll-variety.md 第三节放宽退场（停留 ≥1.2s / 落版 ≥2.5s / 音频淡出）**
5. 全片质检走 `scripts/qc_gate.py` 一条命令：规格/解码/黑段/静音/响度/时长对齐/底部一致性/审核拼图一次出齐，`status=fail` 禁止交付

## 环境与踩坑

**环境是否就绪一律以 Step 0 的 `check_env.py` 输出为准**，不要相信"应该装好了"。各机器的实测路径、安装记录、跨平台差异与缺失项修复命令见 **references/environment.md**；已验证的平台坑与修复方案见 **references/pitfalls.md**；阶段 B 渲染专项坑见 **references/stage-b-rendering.md**。

## Resources

- `scripts/check_env.py` — **Step 0 必跑**：环境自检，输出绝对路径与 ready/degraded/blocked 状态；`--write-env <path>` 落盘 env.sh（v3.8）
- `scripts/selftest.py` — **V6 · 安装校验**：包自检（文件/版本/编译/文档引用/模板门禁/六态合成/字幕 ASS/Skill 调用报告器/环境检查），`--json`、`--require-ready`、`--skip-env`，fail 退出码 1
- `scripts/install.sh` — **v3.8 · 一键安装/升级**：吃 zip 或目录，自动备份旧版、装完自动自检，`--dry-run` 预演
- `VERSION` / `CHANGELOG.md` — **v3.8**：当前版本号与逐版变更记录（selftest 会校验两者一致）
- `scripts/preflight_composition.py` — **v3.6 · Step 0.5 必跑**：渲染前静态门禁，12 类断言 + 时间轴覆盖/连续性 + 实验三断言；`--json`，fail 退出码 1
- `scripts/qc_gate.py` — **v3.6 新增**：成片一次性质检（规格/解码/黑段/静音/响度/时长对齐/底部一致性/审核拼图），`--json`，fail 退出码 1；Pillow 缺失时自动降级
- `scripts/transcribe_local.py` — 本地 Whisper 转写（内置 PyAV 兼容补丁，输出 words JSON 契约）
- `scripts/setup_model.py` — 串行下载 faster-whisper 模型（国内镜像、可重试）
- `scripts/probe_segments.py` — **v3.2 新增**：VAD 分段转写，输出准确分句边界；含长静音时词级时间戳不可靠，定剪辑切点必须用这个
- `scripts/render_edl_template.py` — **v3.2 新增模板**：保守 EDL 渲染（分段精确重编码 + 30ms 淡变 + 无损拼接 + 两遍线性 loudnorm），含 `-ss` 前置等关键坑注释
- `scripts/build_srt_template.py` — **v3.2 新增模板**：字符级对齐生成 SRT / 逐字稿 / 带时间码 md（响度归一化后 `spacing=0` 时的退化方案）
- `references/pipeline-stage-a.md` — 两步剪辑完整流水线（命令、参数、复核清单）
- `references/pipeline-stage-b.md` — erduo 主引擎与专业 Skill 协作 SOP（镜头规划、资产生成、返修与质检）
- `references/skill-integration-contract.md` — erduo / Wallstreet / Vibe-Knowledge / video-use 的真实调用边界与输入输出契约\n- `references/skill-integration-reporting.md` — V6 外部 Skill 调用证据记录、命令示例与状态门禁
- `references/stage-b-rendering.md` — **v3.3 新增**：阶段 B 首次跑通的 HyperFrames 确定性渲染路径（资源本地化、项目结构、composition 契约、lint 预检、渲染命令、拼接、独立审核、9 个实测坑表）
- `references/templates/broll/` — **v3.9**：11 个可直接改用的 composition 模板，**分属 6 种骨架家族可轮换**：shot1–5 玻璃拟态系（5 镜成片版，已内嵌字幕 + 素材决策页）、shot6 全屏概念图解（番茄钟圆盘/循环流程）、shot7 对比双卡（误区 vs 正解）、shot8 关键词大字报（金句/关键词轰炸）、shot9 主持人+浮动证据窗、shot10 递进链落到结论；shot6–10 均已通过 preflight 门禁与 lint（assets 需复制进真实项目）
- `references/broll-variety.md` — **v3.7 新增 · 阶段 B 出分镜 plan 前必读**：样式多样性规则（按时长分档设置骨架数量、同构即 revise）、概念驱动图解流程（先检索再设计，映射表）、结尾节奏规范、停顿剪辑精进清单、模板库对照表与分镜验收清单
- `references/director-patterns.md` — **v3.9 新增 · 阶段 B 出分镜 plan 前必读**：段落级调度（主持人地面/证据块/回归）、导演表契约（says/画面状态/素材形态/承接对象/镜头目标/节奏作用）、素材多形态演进链、六种镜头语法、转场选择规则与省积分对应表
- `references/cost-control.md` — 实测积分基线、三档开关定义与决策树、零风险优化优先级、每档预估与边界说明
- `references/environment.md` — **v3 新增**：本机实测路径、安装记录、Mac/Windows 差异、缺失项修复指引（含第九/十/十一节自检与实测记录）
- `references/pitfalls.md` — 环境事实、平台坑与已验证修复方案（按平台标注）
- `references/troubleshooting.md` — **v3.6 新增**：按「现象」索引的故障速查（根因 / 已验证正解 / 明确无效不要再试的修法 / 对应门禁规则），遇到异常先查这里，不要重新试错
- `references/upgrade-options.md` — 可选外部工具升级方案（FunASR/Paraformer 热词转写、FunClip、WhisperX），按收益排序并含切换策略
