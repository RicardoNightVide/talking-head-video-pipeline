# 外部 Skill 集成契约 v4.2

本文定义本流水线如何调用已安装的专业 Skill。**Skill 安装存在不等于能力已调用；文档提及某种风格也不等于执行过对应 Skill。** 每次任务必须记录实际读取的 Skill 路径、实际调用的工具/脚本和产物。

**发行边界：** 本仓库只包含 talking-head-video-pipeline 的编排、契约、校验器和模板；不会把 erduo、Wallstreet、Vibe-Knowledge、video-use 的完整上游 Skill 源码复制进来，也不会静默替用户安装。它们必须在当前宿主可扫描的 Skill 根目录中独立存在。`check_env.py` 的 `creative_modules` 只报告发现状态，不会替代真实调用。Wallstreet 或 Vibe 缺失时，状态为 PARTIAL，不能把本仓库中的摘要文档当作上游 Skill 已安装。

## 1. 总体架构与唯一执行权

一次任务只使用一个宿主软件（豆包或 WorkBuddy 二选一）。模块可以在当前宿主内部协作，但不得跨软件委派、搬运中间文件。

| 模块 | 唯一职责 | 不得接管 |
|---|---|---|
| erduo-broll-loop-engineering | B-roll 的视觉创作、镜头工程、素材融合、逐镜渲染组织与审美返修 | 阶段 A 原声剪辑、最终主片时间线之外的其他剪辑引擎 |
| wallstreet-explainer | 导演与镜头调度：主持人状态、景别、镜头运动、证据进出、视觉承接 | 最终渲染、配音、混音、品牌皮肤 |
| vibe-knowledge | 需要时生成高质量静帧/分层视觉资产、知识插画及资产提示词 | 口播脚本重写、TTS、默认 BGM、最终成片、cine 渲染队列 |
| video-use | 口播逐字数据的压缩阅读、时间线/波形/关键帧检查，以及可兼容的剪辑正确性规则 | 主导演、最终 EDL、独立渲染链、独立字幕样式 |
| talking-head-video-pipeline | 阶段 A/B 编排、输入输出契约、校验、环境检测、主片合成与总质检 | 覆盖 erduo 的视觉创作决策 |

**最终主时间轴只允许一个合成责任者。** erduo 负责 B-roll 创作、逐镜源码和镜头媒体渲染；主流水线只负责把已冻结的 erduo 镜头媒体与阶段 A 干净口播、原声和字幕按时间码确定性合成，不重新设计或重做 B-roll。不得同时运行 erduo、Wallstreet、Vibe-Knowledge、video-use 各自的完整成片流水线。

## 2. erduo：主 B-roll 创作引擎

上游：<https://github.com/erduo1998-cell/erduo-broll-loop-engineering>（当前冻结版本 v1.1.1）

上游 README 已声明项目停止维护；本项目应固定使用已经验证的 v1.1.1 安装，不自动追新版本。其支持矩阵目前标记 macOS + Codex 为 supported core、macOS + Claude Code 为 experimental；Doubao / WorkBuddy 没有官方验证。必须在实际宿主中验证新上下文委派，不能把“能读取 SKILL.md”当作兼容证据。

1. 开工必须读取当前安装目录中的父 Skill `SKILL.md`，按该版本的真实流程执行；不要把本仓库旧的 `broll-*` stage 清单当成当前上游流程。
2. 上游 v1.1.1 的父 Skill 以自身的 lean-production、creative-director、creative-creator、creative-reviewer、lean-visual-direction、motion-patterns、safe-execution 角色参考文件为新流程依据，并通过 `scripts/prepare-creative-task.mjs` 准备角色任务。**这些角色参考替代旧的 broll-* stage Skills；新流程不得同时加载两套 stage 集合，也不得把整个 Skill catalog 一次性塞入上下文。**质量链为 Director → fresh Creator（按连续章节）→ Parent 确定性渲染 → 独立视觉 Reviewer → 原 Creator 局部返修。只在当前宿主原生支持相应内部上下文/子 Agent 时，才声称完成了这套接力。
3. 已标记 legacy/read-only 的旧 `broll-runtime-plan`、`broll-render`、`broll-shot-export` 等 stage 不得 dispatch；它们不是 v1.1.1 新主链的替代品。
4. 当前宿主不支持独立 Creator / Reviewer 上下文时，状态必须标为 `PARTIAL`。Parent 必须读取上述角色参考并运行 task preparer；旧 broll-* stage 文件即使仍安装，也不得与新角色参考同时加载。可以生成有明确标注的单上下文草稿，但不得把同一上下文自评说成独立审美审核，也不得宣称获得完整 erduo 质量闭环。
5. 保留原始 SRT、design、源视频和已批准素材；逐镜交付可编辑源码、素材来源、镜头媒体、完整预览及真实限制。
6. 不得擅自改写原口播语序或替换原声。B-roll 镜头的时间码必须映射回阶段 A 最终干净版时间轴。

## 3. Wallstreet：只接入导演与镜头调度

本仓库的 `director-plan.json` 是**模块交接简报**，用于承载时间码、Wallstreet camera_direction 和 Vibe 视觉资产意图；它不是 erduo 的最终 `broll-plan.json`，也不建立第二套最终镜头权。erduo Director 必须把该简报与完整原始 SRT/design 合并，生成 erduo 自己的 `broll-plan.json` 和 shot cards；最终制作以 erduo 计划为准，并保留用户明确要求与原口播事实。

上游：<https://github.com/HeyChengC/wallstreet-explainer>

每条口播片在镜头规划阶段读取其原始 `SKILL.md`，以及与任务相关的 presenter、thinking、motion、rules 参考文件；9:16 项目还需读取 Wallstreet Skill 内的 `kit/VERTICAL.md`。这些是外部 Skill 自身的相对文件，不属于本仓库。输出导演字段必须落入 `director-plan.json`：

- `framing`：wide / medium / close / detail / graphic；
- `camera_move`：locked / push_in / pull_out / pan / tilt / orbit / parallax / push_through；
- `host_state`：full / floating_evidence / pip / window / absent；
- `transition_mechanism`：carry / match_cut / evidence_enter / evidence_exit / frame_fill / host_return / hard_cut；
- `continuity_anchor`：与上一镜承接的具体人物、物件、数字、截图或标题；首镜可为 `none`；
- `shot_purpose`：这一镜的叙事作用与视线落点。

**导演权归属：** erduo Director 拥有最终镜头边界、视觉世界与制作决策；Wallstreet 只为这些镜头提供 camera_direction 输入，不另建第二份镜头计划。发生冲突时，保留用户明确要求与源视频事实，由 erduo Director 合并并在报告中记录取舍。

只迁移导演方法，不复制 Wallstreet 的织物舞台、配色、字体、场景皮肤、素材、新闻内容或渲染代码。不得调用其 `render.mjs`、`mix.py`、配音/新闻搜集流程作为第二套成片引擎。Wallstreet 不只是被“参考”：必须在日志中记录读取路径，并且每镜有可检查的导演字段。

## 4. Vibe-Knowledge：只接入视觉资产生成

上游：<https://github.com/andyhuo520/vibe-knowledge>

Vibe-Knowledge 是完整知识短片工作室，包含脚本母版、风格库、cine 引擎、配音/BGM、代码图形和 Renoise 增强层；本项目只借用与当前镜头有关的**图片/分层视觉资产生成能力**。

1. 先由 erduo / Wallstreet 判断镜头是否真的需要图片或插画；不是每镜强制生图。
2. 对写实场景、具体器物、历史场景、抽象概念主视觉、需要记忆点的关键镜头，优先调用 Vibe-Knowledge 的资产生成能力；能用真实授权素材更准确时，不用 AI 图冒充真实证据。
3. 输出 `vibe-assets.json`：`asset_id`、`shot_id`、`prompt`、`style_reference`、`file_path`、`asset_type`（still/layers/illustration）、`fact_status`、`license_or_source`、`approved_cost`。
4. 生图前如涉及付费平台/积分，先给出镜头清单与费用估算，等待用户明确同意；不得默认消耗额度。
5. 不调用 Vibe-Knowledge 的 TTS、音色克隆、默认 BGM、`film.js` / cine、`queue.sh`、`finish.py` 或其最终成片/发布包流程。原口播人声、当前项目字幕、公司品牌规范和主片时间轴保持不变。
6. 生图缺失或失败时，明确降级为真实素材/原生图形/主持人原画，不得把 SVG 占位图说成已调用 Vibe 图片生成。

## 5. video-use：只接入兼容的分析 helper 与正确性规则

上游：<https://github.com/browser-use/video-use>

本流水线的本地 `transcribe_local.py` 已输出 `words[].type/text/start/end`（word/spacing）结构，可供 `video-use/helpers/pack_transcripts.py` 使用。允许调用：

- `helpers/pack_transcripts.py`：将本地逐字稿压缩为 phrase-level `takes_packed.md`；
- `helpers/timeline_view.py`：只在有歧义的剪辑点、切点或渲染复核时生成 filmstrip/waveform，不做全片无差别抽帧。

可吸收的正确性规则：不切词中、切点留边、每段边界短音频淡变、字幕最后叠加、overlay 时间戳正确、输出时间轴 SRT 重新对齐、缓存原始转写。

明确不调用 video-use 的 `transcribe.py` / ElevenLabs Scribe、`render.py`、`grade.py` 作为默认流程；不要求 ElevenLabs API Key；不覆盖本项目本地 Whisper、保守 EDL、erduo 固定 HyperFrames 主链。video-use 原始 Skill 的“每次剪辑前必须用户确认策略”与本项目已确认的连续执行偏好冲突，除非用户明确要求暂停确认，否则沿用本项目偏好。

## 6. 每次任务的模块调用记录

在项目目录输出 `skill-integration-report.json`，至少记录：

- 宿主软件与能力状态；
- 每个模块的 `available / invoked / skipped / blocked / partial`；
- 实际读取的 Skill 路径和版本（能读取时）；
- 实际执行的脚本/工具及退出码；
- Wallstreet 每镜导演字段是否齐全；
- Vibe 生图镜头数、资产文件、授权/费用批准记录；
- erduo 是否完成独立 Creator / Reviewer 闭环；
- video-use helper 是否运行及输入/输出路径；
- 降级原因。未调用必须写 `skipped`，不能只因安装存在而写 `invoked`。

## 7. 质量验收原则

- 技术门禁通过不等于审美通过。
- Wallstreet 的调度必须能在连续画面中看见：主持人回归、证据进出、景别/运动变化、对象承接；不能只在文字 plan 中出现。
- Vibe-Knowledge 生图必须核对最终文件确实存在、被对应镜头引用并出现在渲染画面中；仅生成 prompt 不算调用完成。
- erduo 的独立视觉 Reviewer 必须实际查看渲染媒体；仅看 JSON、HTML 或截图不等于完成动态审美复核。
- video-use 的 transcript pack 必须保留时间码与逐字文本；不允许只用摘要代替源 transcript。
- 未通过审美检查时，只返修对应镜头和受影响的相邻接缝；不通过随机转场、通用 SVG 或重复模板掩盖问题。


## 8. V6 证据门禁与调用报告器

V6 使用 `scripts/skill_integration_report.py` 生成 `skill-integration-report.json`。本工具**只记录，不会调用外部 Skill**。当前宿主必须先真实读取/调用模块，再记录真实 action、退出码和当前任务中存在的证据/产物。报告器会拒绝缺少 action、成功退出码或真实文件证据的 `invoked` 记录。

操作命令、各模块记录示例与状态定义见 `references/skill-integration-reporting.md`。每次任务先 init，调用过程中逐阶段 record，最后 finalize。只有 erduo 的 Director → fresh Creator → Parent render → independent Reviewer → targeted revision 五阶段均有证据、Wallstreet 每镜六项 camera 字段完整且没有 partial/blocked，整体状态才可为 `full`。发现安装目录只允许记录 `available`，不能记录 `invoked`。
