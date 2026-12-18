# 阶段 B · erduo 主引擎 + 专业 Skill 协作

目标：以阶段 A 的干净版成片和最终 SRT 为时间轴基准，保留 erduo 已验证的 B-roll 创作与审美返修方式；erduo Director 拥有最终镜头计划，Wallstreet 提供逐镜 camera_direction 输入；Vibe-Knowledge 按需生成视觉资产；video-use 只提供兼容的文本/时间线分析。**本阶段不再默认绕开 erduo、直接用通用 HyperFrames 模板重做 B-roll。**

开工前必须读取：
- `references/skill-integration-contract.md`
- 当前安装的 erduo 父 Skill 完整 `SKILL.md`
- 当前安装的 Wallstreet `SKILL.md` 及对应导演参考
- 当前安装的 Vibe-Knowledge `SKILL.md` 及视觉资产相关参考
- 本文与 `director-patterns.md`、`broll-variety.md`、`transition-recipes.md`

## 0. 模块与宿主能力探测

1. 只选择当前宿主（豆包或 WorkBuddy），禁止跨软件协作。
2. 检查 erduo v1.1.1 父 Skill、角色参考文件和 task preparer 是否在位；确认当前宿主是否能提供上游要求的独立 Director / fresh Creator / Parent / Reviewer 上下文。新流程只加载父 Skill 角色参考，不加载旧 broll-* stage Skills。
3. 检查 Wallstreet、Vibe-Knowledge 的真实安装路径；不能仅凭主流水线文档里出现名称就认为已安装。
4. 检查 video-use 的 `pack_transcripts.py`、`timeline_view.py` 是否存在且可运行。
5. 输出模块状态：`FULL / PARTIAL / BLOCKED`。若 erduo 独立上下文能力不可用，暂停正式 B-roll 生产，报告 PARTIAL；只有用户明确接受质量降级后，才可使用后文 HyperFrames fallback。

## 1. 建立阶段 B 时间轴与内容基准

1. 只使用阶段 A 最终干净版和与它重新对齐的最终 SRT；禁止混用原片时间码和干净版时间码。
2. 通读完整 SRT，标记段落、观点、证据、情绪峰值、结论与 CTA。
3. 如 video-use 已安装且 helper 兼容，运行 `pack_transcripts.py` 生成 `takes_packed.md`；在歧义切点、转场或质检点按需运行 `timeline_view.py`。不运行其 Scribe 云转写或 render/grade 链。
4. 保留原口播原声、原意和原有品牌规范；不使用 Vibe-Knowledge 的配音、音色克隆、默认 BGM 或 cine 成片流程。

## 2. Wallstreet 镜头调度输入：必须落成逐镜字段

读取 Wallstreet 原始 Skill，不只读取本仓库的摘要。Wallstreet 不另建第二套最终分镜，而是为 erduo Director 的最终镜头计划提供镜头调度输入。针对 9:16 口播，重点使用它的真人口播/竖屏导演规则。每一镜必须在导演计划中明确：
- 景别：wide / medium / close / detail / graphic；
- 镜头运动：locked / push_in / pull_out / pan / tilt / orbit / parallax / push_through；
- 主持人状态：full / floating_evidence / pip / window / absent；
- 转场机制：carry / match_cut / evidence_enter / evidence_exit / frame_fill / host_return / hard_cut；
- 承接对象：上一镜留下的具体人物、物件、数字、截图或标题；
- 镜头目的与观众视线落点。

本仓库的 `director-plan.json` 是模块交接简报，不是 erduo 最终 `broll-plan.json`。它必须通过 `validate_director_plan.py`，然后作为输入交给 erduo Director；erduo Director 结合完整原始 SRT/design 生成最终 `broll-plan.json` 与 shot cards。如果每镜只有 visual_family / visual_brief，却没有 camera_direction，不能声称调用了 Wallstreet。

只吸收镜头调度和视觉承接，不复制 Wallstreet 的深蓝织物舞台、金色皮肤、字体、素材、配音、混音或渲染器。

## 3. Vibe-Knowledge 视觉资产：真实生成、真实落镜

1. 根据导演计划建立“需要视觉资产”的镜头清单；主持人原画、可读的简单文字卡不必强制生图。
2. 对抽象知识机制、具体器物、写实场景、历史场景和关键记忆点，优先调用 Vibe-Knowledge 的图片/分层资产生成能力。
3. 生成前列出镜头、提示词、风格参考、资产数量和费用；涉及付费平台/积分时等待用户明确同意后再生成。
4. 每个生成文件登记到 `vibe-assets.json`，包含 shot_id、prompt、style_reference、file_path、asset_type、fact_status、来源/许可和费用批准记录。
5. 生成文件必须真实存在，并在 erduo 的对应镜头源码中被引用；只写 prompt、只生成占位 SVG、或图片未进入最终画面，都不算调用成功。
6. 不允许 AI 图片冒充真实新闻、真实人物证据、真实产品截图或真实数据；示意画面标注为 illustrative。

## 4. erduo 主引擎：唯一 B-roll 创作与逐镜审美返修流程

1. 以当前安装的 erduo v1.1.1 父 Skill `SKILL.md` 与其角色参考文件为准，运行 `prepare-creative-task.mjs`，执行 Director → fresh Creator（连续章节）→ Parent 渲染 → 独立 Reviewer → 原 Creator 定点返修流程。不要同时加载旧 broll-* stage Skills。
2. 交给 Creator 的输入包括：完整原始 SRT、design、Wallstreet 导演字段、Vibe 生成资产及素材来源、品牌规范、相邻镜头承接关系。
3. Parent 负责确定性计划校验、逐镜渲染、完整解码、联系表/预览装配；Reviewer 必须实际查看渲染媒体，而不只是 JSON 或源码。
4. 质量问题回到原 Creator，只返修问题镜头和受影响的接缝；不能用重复模板、随机转场或增加无关装饰来掩盖问题。
5. 不加载或 dispatch 被标记 legacy/read-only 的旧 `broll-*` stage；不要因为旧 stage 目录存在就绕过当前父 Skill 的角色参考流程。
6. 当前宿主不能启动独立上下文时，明确标记 erduo `PARTIAL`；不得把单上下文自评冒充独立审美审核。未经用户同意，不切换到 HyperFrames fallback。

## 5. 与阶段 A 主片合成

erduo 交付的 B-roll 镜头必须保留原始 cue / 输出时间轴映射。由主流水线按已验证接口合成到阶段 A 干净版上：
- 原声连续且不被 B-roll 覆盖；
- 字幕最后叠加，且使用最终输出时间轴；
- 每段边界无爆音，overlay 时间戳准确；
- B-roll 不遮挡人物脸部和字幕安全区；
- 竖屏主体构图正确，画面没有黑帧、空洞或意外裁切。

禁止同时调用 video-use `render.py`、Wallstreet `render.mjs`、Vibe-Knowledge `queue.sh / finish.py` 作为第二套最终合成流程。

## 6. 质检与交付

必须交付：
1. 最终 MP4；
2. 最终 SRT；
3. director-plan.json；
4. vibe-assets.json（若调用 Vibe）及实际生成文件；
5. erduo 可编辑源码、逐镜文件、素材来源与完整预览；
6. `skill-integration-report.json`；
7. 最终 QC 报告。

审美检查至少覆盖：镜头调度是否实际可见、主持人是否合理回归、证据是否有进出逻辑、同一对象是否跨镜承接、图片是否真实落镜、镜头是否机械重复、动效是否与口播语义对齐。

## 7. 本仓库自有 HyperFrames 模板 fallback（仅用户明确同意降级时）

仅当 erduo 不可用或宿主不兼容，且用户明确接受降级后，才允许使用本仓库自有的 HyperFrames + GSAP 通用模板（不是 erduo 自身锁定的 HyperFrames runtime 主链）。此路径必须标注 `fallback_engine=hyperframes`，不能宣称完成 erduo 原生创作接力；Wallstreet camera_direction 和 Vibe 真实图片资产仍必须落到镜头中。渲染前继续执行 `preflight_composition.py`，渲染后执行 `qc_gate.py` 和关键帧复核。


## 8. V6 六态统一主时间轴合成

完成 erduo 镜头创作、Wallstreet 调度字段核验、Vibe 资产落镜之后，使用 scripts/visual_director/render_visual_timeline.py 作为唯一主时间轴装配器。它不生成替代性 B-roll，也不覆盖 erduo 的镜头创作权。

六种状态的执行定义：

| treatment | 合成行为 | 缺少素材时 |
|---|---|---|
| speaker | 主持人全画面 + 计划内运镜 | 继续主持人画面 |
| overlay | 主持人全画面，素材按 overlays[0].box 叠加 | 回退主持人画面并记录 |
| split | 主持人与素材左右分屏 | 有主持人则主持人全画面；无主持人则素材全屏 |
| pip | 素材全屏，主持人按 overlays[0].box 缩小叠加 | 素材存在但主持人隐藏时素材全屏 |
| cover | 素材全屏覆盖主持人 | 缺素材即停止 |
| cutaway | 真实素材全屏切出 | 缺素材即停止 |

资产引用支持 PNG/JPG/WEBP 与 MP4/MOV/M4V/WEBM/MKV；相对路径以 shot-plan JSON 所在目录为基准。HTML/JSON 知识场景不能直接传入合成器，必须先由当前宿主实际安装的 HyperFrames / erduo 渲染链输出媒体文件。不得用静态占位图冒充知识动画。

合成器从 clean A-roll 读取每段主持人画面，视觉段拼接后只从同一 clean A-roll 映射一次原声；字幕在最后阶段叠加。固定底部品牌/字幕安全带沿用既有 #003b7d 深蓝与亮边规则。渲染后自动调用 qc_gate.py，传入 clean A-roll 作为音频时长基准。只有 qc_gate.status=pass 才能报告 QC 通过。当前仍须在豆包 Intel Mac 宿主用真实 9:16 HEVC 素材完成端到端回归。
