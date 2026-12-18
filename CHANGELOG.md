## 6.0.0-dev.10 — 2026-12-18

- 最终六态渲染强制要求有效 Stage A SRT，避免字幕缺失时仍产出无字幕成片。
- 集成报告器增加历史失败保留与 erduo 五阶段独立证据校验。
- 修复 ASS 品牌蓝底透明度与报告声明不一致。
- 修复外部 Skill 参考路径误报为仓库断链的问题。
- GitHub Actions：包自检、六态合成、最终 QC 与导演计划校验全部通过。
- 本版本为 Doubao Desktop 宿主验收候选版；不宣称外部 Skill 实际调用或 Intel Mac 实机验收已完成。

## 6.0.0-dev.10 — 2026-12-18

- 最终生产渲染现在强制要求 Stage A 最终 SRT；缺少字幕参数、字幕文件不存在或字幕没有有效 cue 时，在渲染任何镜头前立即停止。
- 将 SRT→ASS 转换与 cue 校验前移到渲染前置阶段，避免整片渲染后才因字幕问题失败，也避免意外交付无字幕成片。
- 六态端到端 smoke test 新增“缺少 SRT 必须 fail-closed”的负向用例。

## 6.0.0-dev.9 — 2026-12-18

- 加固 erduo 证据门禁：Director、fresh Creator、Parent render、independent Reviewer、targeted revision 五阶段必须分别提交不同的真实证据/产物文件，禁止重复使用同一 plan 或日志凑齐五阶段。
- 集成报告事件现在保存 phase 字段，并对跨阶段证据路径复用直接拒绝。
- 增加回归测试：验证五阶段证据独立、历史 PARTIAL 无法被后续成功覆盖。
- 继续保留 dev.8 的历史失败状态 fail-closed 规则。

## 6.0.0-dev.8 — 2026-12-18

- 加固 Skill 集成报告器：历史任一阶段出现 PARTIAL / BLOCKED，即使后续重试成功，也不能把整次任务追认为 FULL，避免最新状态覆盖失败历史。
- 增加回归测试：模拟 Wallstreet 首次失败、随后重试成功，最终状态仍必须为 PARTIAL。
- 保留 dev.7 文档断链修复、ASS 品牌蓝底透明度校准与六态真实合成 QC 门禁。

## 6.0.0-dev.7 — 2026-12-18

- 修复外部 Skill 操作文档中的错误本地链接：erduo 的 creative-director 参考文件明确标注为上游安装目录内容，避免包自检把外部文件误判为本仓库断链。
- 校正 ASS 半透明品牌蓝底的 Alpha 通道：将透明度从 0x88 调整为 0x77，使约 53% 的底色不透明度与 render-report 声明一致；字幕文字与 cue 时间码不变。
- 自检同步更新颜色断言；继续保留真实字幕参与六态合成与最终 QC 的 CI 门禁。

## 6.0.0-dev.6 — 2026-12-18

- 最终合成器新增 libass / FFmpeg ass filter 前置检查；缺少字幕渲染能力时在开始分段渲染前立即停止，避免无字幕成片或白跑。
- render-report 增加字幕渲染元数据：ASS 格式、cue 数、字体、白字、#004DA2 半透明蓝底、90ms cue fade、11% 安全边距。
- 六态 smoke test 现在验证真实 ASS 字幕参与最终 FFmpeg 合成、报告元数据正确，并完成 QC。
- Skill 报告器进一步要求 Vibe / video-use 等可选模块必须显式记录 invoked 或带原因的 skipped；没有 erduo 五阶段证据与 Wallstreet 完整逐镜字段，不能输出 FULL。
- GitHub Actions 已通过字幕 + 六态合成 + QC，以及 Skill 报告器完整路径单元测试；Intel Mac / 豆包宿主仍需真实验收。

## 6.0.0-dev.5 — 2026-12-18

- V6 最终 SRT 不再使用普通白字描边：新增 SRT→ASS 转换，恢复品牌蓝半透明字幕底、白色粗体字与逐 cue 淡入淡出；字幕保留 11% 底部安全边距。
- 修正 ASS 的换行转义与 libass 兼容问题，并按 ASS 的 BGR 色彩顺序写入公司蓝 #004da2。
- 新增 Skill 调用证据报告器：必须有真实 action、成功退出码和存在的 evidence/output 文件才可记为 invoked；缺少独立审核或 Wallstreet 逐镜调度证据时不得报告 FULL。
- 新增外部 Skill 报告操作手册；包自检覆盖字幕转换、报告器防虚报门禁与六态真实合成 + SRT + 最终 QC。
- GitHub Actions 已通过字幕转换和六态合成的完整回归；Intel Mac / 豆包宿主及外部 Skill 的真实调用仍待实机验收。

## 6.0.0-dev.4 — 2026-12-18

- 统一合成器视觉分段采用 FFV1 10-bit 无损中间文件，最终阶段统一加底部安全带 / SRT，并只进行一次 H.264 有损编码。
- shot-plan.source_file 支持相对项目目录解析；强制 shot-plan 覆盖完整 clean A-roll 时长，防止音轨与画面时间轴错配。
- 恢复 16 阶蓝色渐变底部安全带，SRT 按底部 11% 安全边距、居中白字描边样式烧录，并纳入 FFmpeg 合成回归。
- overlay / split / pip 必须声明 asset_ref；运行时可选素材缺失时安全回退主持人画面，并以 qc_pass_degraded 单独报告，不与完整通过混淆。
- 知识场景 HTML 生成加入 learner_takeaway 自动排版、GSAP timeline 与本地资源交接；HyperFrames 仍需明确批准才可降级使用。
- 环境自检新增 Doubao Desktop .user_skills 根目录扫描，使豆包内安装的 erduo / Wallstreet / Vibe / HyperFrames skills 能被统一发现，而不是只扫描 WorkBuddy / Agents 目录。
- check_env 新增可选 vision_runtime 检查，验证独立 vision-venv 中 NumPy、cv2 与 Haar XML 真正可加载；它不阻塞 Stage A/B，但会明确报告人物检测是否就绪。

## 6.0.0-dev.3 — 2026-12-18

- 六态统一合成器完成真实 FFmpeg 合成回归：speaker / overlay / split / pip / cover / cutaway 全部进入 16 秒竖屏测试片。
- 视觉分段改用 FFV1 10-bit 无损中间文件，最终阶段统一叠加底部安全带/SRT 并只进行一次 H.264 有损编码，避免先编码分段、再二次编码整片。
- 合成测试从 clean A-roll 只映射一次音轨，输出 270×480 / 30fps / 16 秒；qc_gate 结果 0 error、0 warning。
- 新增 OpenCV 检测结果到 shot-plan 的安全交接脚本，并在合成回归中验证成功交接与失败 fail-closed 两条路径。
- 新增 knowledge-scene JSON → GSAP composition HTML 生成器；本地 GSAP 资源可随 HTML 打包，默认遵循 erduo-first，HyperFrames 仅可在明确批准后作为降级引擎。
- 主包自检现覆盖 V6 镜头计划、知识场景、合成器 CLI、人物区域交接和六态合成回归。
- 仍未完成真实 Intel Mac / 豆包 1080×1920 素材端到端验收；HTML 知识场景自动生成/渲染与外部 Skill 的宿主调用闭环仍需完成。

## 6.0.0-dev.2 — 2026-12-18

- 新增六态确定性主时间轴合成器：speaker / overlay / split / pip / cover / cutaway。
- 统一从 clean A-roll 回贴一次原声，支持最终 SRT 叠加、固定底部字幕安全带与自动 qc_gate。
- 新增合成器 CLI 启动自检，并将 V6 开发分支纳入 GitHub Actions 包自检。
- 六态合成器目前支持图片与视频资产；HTML/JSON 知识场景仍须由当前宿主的真实创作渲染引擎先输出媒体文件，完整豆包端到端验收未完成。

## 6.0.0-dev.1 — 2026-12-18

- 以 archive/pre-rebuild-main-20261217（v4.2.0）为完整生产基线，保留阶段 A / B、Whisper、EDL、SRT、B-roll 路由、音频、HyperFrames 降级渲染与 QC。
- 将 V6 Alpha2 视觉导演代码迁入 scripts/visual_director/，规格、Schema、样例与纸片动画模板迁入 v6/。
- 新增统一 FFmpeg / FFprobe 解析器：支持 VIDEO_PIPELINE_HOME、VIDEO_PIPELINE_FFMPEG、VIDEO_PIPELINE_FFPROBE、旧 pipeline 默认 bin、已知 WorkBuddy 离线目录与 PATH；不要求修改 shell 配置。
- 修复 V6 运镜执行、冒烟测试、审片抽帧脚本只依赖 PATH 的问题。
- 当前仍是集成开发版：六态全片统一合成、真实干净 A-roll 人物检测、豆包端端到端渲染与最终 QC 尚未验收，不宣称完整版。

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