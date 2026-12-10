## 4.4.0 — 2026-12-10

- 引入 Jinchenma 口播精剪与动态图形兼容层：吸收逐字稿审阅、take 选择、真实音频边界保护、接口风险扫描与语义驱动动效编排。
- 明确 Intel Mac 不采用上游 MLX Whisper；沿用本仓库 faster-whisper 本地转写链。
- 新增 capability_gate.py 区分本地命令/依赖发现与真实宿主权限；明确本机环境探测不能证明豆包会话拥有同等权限。
- 明确 HyperFrames 0.7.104 与上游 0.10.14 运行时隔离，禁止全局升级或混用依赖。
- 新增 references/jinchenma-integration.md；本轮仅建立兼容契约和工具能力门禁，尚未声称完成 0.10.14 迁移、Erduo 原生闭环或 AI 生图后端接通。
- 基于 2026-12-10 实际 Stage B 交付包新增证据复盘：确认 camera_execution 仅 dry-run、HyperFrames fallback 实际渲染、Erduo 未调用、Vibe 仅基础档、video-use timeline 被 Pillow 阻断。
- 新增 plan_ready 与 rendered 状态隔离、camera transform 最终合成证据、全屏图解多样性、视觉 QC 必须基于最终媒体、全局帧边界防漂移等门禁。

## 4.3.1 — 2026-12-09

- 将默认剪辑设备统一为 macOS 15 / Intel x86_64 Mac，移除 AMD Windows / RX 6800 / Ryzen 作为当前默认设备的表述。
- 镜头执行器默认 CPU/libx264；VideoToolbox 仅允许在本机编码器检测与短片验收通过后启用。
- Mac 默认配置不调用 CUDA、NVENC 或 AMD AMF；补充豆包本机权限探测与 BLOCKED 诚实降级规则。
- 保留 v4.2.0 基线与 v4.3.0 功能，未改变主分支；真实渲染仍须由豆包在用户 Mac 上验证。

## 4.3.0 — 2026-12-09

- 新增 camera-execution-plan schema、示例与离线 FFmpeg 执行器，将描述性镜头方向转为逐镜时间码裁切与数字推近/拉远。
- 明确语义导演计划与可执行镜头计划分离；镜头段先无声渲染，最终只贴回完整原声一次。
- 增加中国大陆网络友好策略：镜头规划/校验/执行不依赖云端生图、在线素材、云端 TTS、API Key 或 VPN；网络只用于可选安装更新。
- AMD RX 6800 仅在 FFmpeg 确认 AMF 编码器并通过短片实测后启用；默认 CPU/libx264，不使用 CUDA/NVENC 假设。
- 保留 v4.2 Erduo/HyperFrames 既有路径与回退，不宣称执行器等同于 Erduo 原生 B-roll 闭环；仍需在豆包宿主用真实素材验收。
## 4.2.0 — 2026-12-06

- 明确 erduo-broll-loop-engineering 为唯一 B-roll 创作主引擎；旧的 legacy/read-only stage 不再作为绕开父 Skill 的理由。
- 将 Wallstreet 从“参考语法”升级为真实导演模块：每镜结构化记录景别、镜头运动、主持人状态、转场机制、承接对象和镜头目的。
- 将 Vibe-Knowledge 从“SVG/CSS/GSAP 组件参考”升级为按需视觉资产模块：生成真实图片/分层资产、登记来源与费用批准，并交给 erduo 落镜；不接管 TTS、BGM、cine 或最终成片。
- 将 video-use 限定为兼容的 transcript pack / timeline view 辅助及正确性规则，不再与主剪辑/渲染引擎争夺执行权。
- 新增 Skill 集成契约、模块状态报告和可验证导演字段；环境检测分别报告 Wallstreet / Vibe-Knowledge 是否实际安装。
- HyperFrames + GSAP 改为用户明确同意后的降级路径；erduo 独立上下文能力不可用时必须报告 PARTIAL，不得伪称完成原生审美接力。

# Changelog

## 4.1.0 — 2026-12-05

- 将豆包与 WorkBuddy 从“分工协作”改为“二选一、单软件端到端执行”。
- 新增 FULL / PARTIAL / BLOCKED 权限探测，区分读取 Skill、读取本机素材、运行脚本与真实渲染能力。
- 明确默认单智能体；仅允许当前宿主软件内部原生多智能体，不允许跨软件委派或用户搬运中间文件。
- 同步更新 SKILL.md、阶段 B SOP、README 与适配规范；真实渲染必须有实际产物和质检记录佐证。


## 4.0.1 — 2026-12-05

- 修复 SKILL.md 中残留的 v3.7“每条视频至少3种骨架”历史要求，统一为 v4.0 按45–300秒时长分档的视觉家族策略。
- 同步默认偏好表、执行路由和模板混用说明，避免豆包/WorkBuddy读取到互相冲突的硬规则。

# Changelog

## 4.0.0 — 2026-12-05

### Added
- 中文口播网感导演规范：原话钩子识别、内容结构拆分、三态画面调度、字幕层级、声音设计与事实保护。
- 45–75秒、75–180秒、180–300秒三档导演策略，避免固定频率硬切。
- 豆包/WorkBuddy执行边界、中国大陆网络与离线优先规范。
- HyperFrames + GSAP转场配方；只吸收wallstreet导演语法和vibe-knowledge组件设计，不引入第二套渲染器。
- 导演计划JSON Schema、样例与纯Python标准库校验器；自检覆盖正例、时间边界和超时长负例。
- AMD/Intel/Apple平台编码探测与CPU回退规则；镜像、浏览器、字体与模型下载均为可选路径。

### Fixed
- 统一阶段B默认连续完成与可选试看片的冲突文案。
- 明确blurToBase只适用于主持人/浮窗状态，全屏信息镜必须不透明覆盖原画。
- 更新README、Skill路由、文件清单和包自检。

### Preserved
- v3.x两步剪辑、Whisper、本地EDL/SRT、HyperFrames + GSAP、成本控制、模板门禁、成片QC与既有品牌偏好。
- 不强制联网、不强制云端配音/生图/素材服务，不把GPU加速作为前置条件。

# 变更记录 · talking-head-video-pipeline

版本号见同目录 `VERSION`。每次改动都在本文件追加一条，`selftest.py` 会校验 `VERSION` 与 `SKILL.md` 标题一致。

## v3.9.1 · 2026-12-04 · 取消硬性确认点 + 镜头切换落地补强

- **取消阶段 B 硬性暂停确认点**：默认连贯出完整成片，不再"先出试看片等用户确认再出 final"；短试看片/决策页改为可选项，仅用户明确要样片时才出。`SKILL.md` 偏好 5、执行总原则、成本纪律，`pipeline-stage-b.md` 第 5/6 步，`cost-control.md` 决策树与边界同步改写；独立视觉检查仍保留至少一次（底线不省）。
- **补强 wallstreet 镜头切换落地**：`director-patterns.md` 新增"走法在本流水线的落地"对照表——带过、cardFocus、popWindow、frameFill、钉住换料、flat、blurToBase、横推/through、首尾呼应，逐条映射到现有模板槽位与可实现方式。
- **固化全屏信息镜底板硬规则**：shot6/7/8/10 全屏信息状态必须铺不透明浅色 stage 盖住原画，禁止半透明纱幕压原画后文字浮在人物/墙面杂讯上；漏出人物即 revise。
- 入场手感统一：小元素 0.2–0.35s、换焦点 0.5–1s、朴素淡入不回弹；同一硬切走法不连用两次。

## v3.9.0 · 2026-12-04 · 镜头调度 + 素材承接互补迭代

方法吸收自外部参考仓库 `wallstreet-explainer` 与样片，**只借剪辑组织方法，不借皮肤、渲染器、题材设定**；降积分核心需求不变。

- 新增 `references/director-patterns.md`：段落级调度（主持人地面 / 证据块 / 回归，低硬切高信息密度）、导演表契约（`says` / 画面状态 / 素材形态 / 承接对象 / 镜头目标 / 节奏作用）、素材多形态演进链、六种镜头语法、转场选择规则、与省积分的对应表。
- 新增模板 `shot9.html`（主持人 + 浮动证据窗）、`shot10.html`（递进链落到结论）；模板库共 11 个、6 种骨架家族，均过 preflight 门禁。
- `broll-variety.md` / `pipeline-stage-b.md` / `SKILL.md` 同步：分镜 plan 增加承接与素材形态字段，对照表、路由、硬性偏好、资源清单对齐 v3.9。
- 省积分口径：素材复用（一份素材 2–3 个形态）、状态变化代替换镜、plan 前置减少返工；不新增第二套导演链或渲染器，不用样式复制堆数量。
- 明确不搬：深蓝织金皮肤、底部黑条、美式红绿涨跌语义、逐站确认、自研 Playwright 渲染、40% 真素材硬配额。

## v3.8.0 · 2026-12-04 · 可交付性加固（安装 / 校验 / 换机）

本轮不改剪辑与动效规范，只解决「拿到包之后能不能确认它是好的、能不能稳定装上」。

- **新增 `scripts/selftest.py`**：包自检。一条命令验完 6 件事——必需文件是否齐全、frontmatter 是否合法、版本号是否一致、8 个脚本能否编译、文档里的 `references/` `scripts/` 交叉引用有没有断链、9 个模板逐个放进空项目跑一遍渲染前门禁是否 0 error；可选 `--require-ready` 连环境一起判、`--skip-env` 只验包。`--json` + fail 退出码 1。
- **新增 `scripts/install.sh`**：一键安装 / 升级。支持直接吃 zip 或已解压目录，自动备份旧版到 `~/.workbuddy/skill-backups/`，排除 `__pycache__`，装完自动跑 `check_env.py` + `selftest.py`；`--dry-run` 只预演。
- **新增 `VERSION` / `CHANGELOG.md`**：版本与变更可追溯，不再靠 SKILL.md 正文判断装的是哪一版。
- **`check_env.py` 新增 `--write-env PATH`**：把 `env_exports` 落成可直接 `source` 的 shell 文件，解决「新会话不继承环境变量、阶段 B 找不到浏览器」这个每次换机必踩的坑。
- **SKILL.md 新增 Step 0.1 安装校验**：开工前的自检从「只查机器」扩成「先查包、再查机器」，并把三者分工写清（check_env=机器 / selftest=包 / preflight=composition）。
- 修正文档里 `--mode draft` 的错写（实际只有 `preview` 与 `final` 两档）。

## v3.7.0 · 2026-12-03 · 样式多样化 + 内容图解 + 结尾节奏 + 停顿剪辑

- 样式多样性硬规则：单片 ≥3 种异构骨架、同骨架最多连续 1 镜、同构即 revise；新增 `references/broll-variety.md`。
- 概念驱动图解：点名方法论先检索再设计专属可视化；新增模板 shot6（圆盘/循环）、shot7（对比双卡）、shot8（关键词大字报）。
- 结尾节奏：尾句停留 ≥1.2s、落版 ≥2.5s、音频 0.6–0.8s 淡出、淡出到浅色禁黑。
- 停顿剪辑精进：margin 按静音分位数自适应、句间保留 0.15–0.35s、字级重复检测。

## v3.6.0 · 2026-12-03 · 返工前置拦截 + 账单校准

- 新增 `preflight_composition.py`（12 类实测坑变成渲染前断言）与 `qc_gate.py`（成片一次性质检）。
- 新增 `troubleshooting.md`（现象索引，含「已验证无效不要再试」的修法）。
- 真实账单复盘：全流程 1,070.38 分，剪片 617.53 分，较旧工作流 −84.6%；积分主要去向是「渲完才发现」的返工串。

## v3.5.0 · 2026-12-02 · 底部黑条根治 + 高清成片

- 定位 HyperFrames 在 y>854(540×960) 偶发不绘制、露出 body 黑底的问题。
- 正解：composition 的 `body` 一律 `#eef4fc` + 渲染后叠加恒定不透明公司蓝底板；`-loop 1` PNG 必须配 `shortest=1`。
- 高清 final 路径：`--resolution=portrait --quality high --fps 30 --crf 15`。

## v3.3.0 · 阶段 B 首次跑通

- 新增 `stage-b-rendering.md` 与 5 个可复用 composition 模板；固化 9 个渲染坑。

## v3.2.0 · 首次真实交付加固

- 粗剪保守性校验、`probe_segments.py`、`render_edl_template.py`、`build_srt_template.py`。

## v3.1.0 · 自检加固

- 官方 HyperFrames Skill 实体化、断链假阳性修复、`env_exports` 字段。

## v3.0.0 · 自适应环境

- Step 0 环境自检与按结果路由；`check_env.py` / `transcribe_local.py` / `setup_model.py`。