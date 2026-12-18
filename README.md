# talking-head-video-pipeline

可在豆包或 WorkBuddy 任一软件内运行的口播视频流水线 Skill：两步剪辑（auto-editor + 本地 Whisper）→ SRT / 逐字稿 → erduo v1.1.1 父 Skill 角色接力作为 B-roll 主引擎；Wallstreet 提供镜头调度、Vibe-Knowledge 提供按需视觉资产、video-use 提供转写/时间线辅助。

v3.x 本地剪辑/HyperFrames 降级链路曾在真实口播片上实测；原生产基线 v4.2.0 保留在归档分支。当前 V6 开发分支版本为 `6.0.0-dev.10`，已通过 GitHub Actions 的六态 FFmpeg 合成与 QC 合成回归，但尚未完成用户 Intel Mac / 豆包真实素材验收。erduo 上游 v1.1.1 已停止维护，Doubao / WorkBuddy 不在其官方支持矩阵内；外部 Skill 的宿主调用必须在实际环境中核验。

## 目录结构

```
talking-head-video-pipeline/
├── SKILL.md                       # 流水线主文档：偏好、门禁、档位、阶段 A/B 路由与常见坑
├── VERSION                        # 当前版本号
├── CHANGELOG.md                   # 逐版变更记录
├── references/
│   ├── viral-editing-director.md # 网感导演规则
│   ├── duration-profiles.md      # 45秒至5分钟时长分档
│   ├── agent-compatibility.md    # 豆包或WorkBuddy单软件适配
│   ├── skill-integration-contract.md # 四个专业Skill的职责、调用与输入输出契约
│   ├── mainland-network.md       # 大陆网络与离线降级
│   ├── transition-recipes.md    # Wallstreet镜头字段与Vibe视觉资产路由
│   ├── pipeline-stage-a.md        # 阶段 A：两步剪辑完整 SOP 与复核清单
│   ├── pipeline-stage-b.md        # 阶段 B：erduo主引擎、专业模块协作与质检
│   ├── stage-b-rendering.md       # HyperFrames 降级渲染路径、命令、实测坑表
│   ├── director-patterns.md       # 段落调度、导演表契约、素材演进链、镜头语法与转场
│   ├── broll-variety.md           # 样式多样性硬规则、概念图解、结尾节奏、停顿剪辑
│   ├── cost-control.md            # 三档开关、实测积分基线、零风险优化优先级
│   ├── environment.md             # 本机环境路径、安装记录、跨平台差异
│   ├── pitfalls.md                # 环境事实与平台坑
│   ├── troubleshooting.md         # 按现象索引的故障速查（含已验证无效修法）
│   ├── upgrade-options.md         # 可选外部转写/对齐工具升级方案
│   └── templates/broll/            # 11 个 composition 模板，分属 6 种骨架家族
├── schemas/director-plan.schema.json # 导演计划JSON契约
├── examples/director-plan.example.json # 导演计划样例
└── scripts/
    ├── check_env.py               # 环境自检：依赖路径与 ready/degraded/blocked 路由
    ├── validate_director_plan.py # 导演计划离线校验
    ├── selftest.py                # 包自检：文件/版本/编译/文档引用/模板门禁
    ├── install.sh                 # 一键安装升级（zip 或目录，自动备份旧版）
    ├── preflight_composition.py   # 渲染前静态门禁（12 类断言 + 时间轴连续性）
    ├── qc_gate.py                 # 成片一次性质检：规格/解码/黑段/静音/响度/时长对齐
    ├── transcribe_local.py        # 本地 Whisper 转写（内置 PyAV 兼容补丁）
    ├── setup_model.py             # 串行下载 faster-whisper 模型
    ├── probe_segments.py          # VAD 分段，解决长静音处词级时间戳失真
    ├── render_edl_template.py     # 保守 EDL 渲染参考实现（分段重编码 + 淡变 + 响度归一）
    └── build_srt_template.py      # 字符级对齐生成 SRT / 逐字稿 / 时间码 md
```

## v4.2 专业 Skill 集成原则

本仓库不复制或自动安装第三方 Skill 源码。erduo、Wallstreet、Vibe-Knowledge、video-use 必须分别安装到当前宿主可扫描的 Skill 目录；`check_env.py --json` 会显示实际发现路径和缺失模块。只存在本仓库中的参考文档，不代表对应上游 Skill 已安装。

- erduo 是唯一 B-roll 创作主引擎；Wallstreet 为 erduo Director 提供逐镜镜头调度输入；Vibe-Knowledge 按需生成视觉资产；video-use 只负责兼容的转写打包与时间线辅助。
- 只有实际读取、执行并生成对应产物，才可报告调用成功；安装或提及 Skill 名称不算调用。
- 当前宿主不支持 erduo 所需的独立上下文时标记 PARTIAL，不把同上下文自评冒充独立审美审核。
- 本仓库自有 HyperFrames + GSAP 通用模板是经用户同意后的降级路径；erduo 自身锁定的 HyperFrames runtime 仍是正常主链。

## v4.0 适配原则

- 目标成片45–300秒；按时长分档调整钩子、镜头密度、图解数量与结尾节奏。
- 每次任务只选豆包或 WorkBuddy 一款软件；当前软件独立承担从素材读取到剪辑、渲染、质检和交付的全流程。不得跨软件分工。先检测当前软件权限，缺少权限就如实降级。
- 核心流程local-first；npm/PyPI/模型/浏览器镜像是可选下载通道，不是运行时强依赖。
- Intel Mac、Apple Silicon、Windows x64均支持CPU基线；AMD/Apple硬件编码须探测成功才启用。
- 不强制依赖在线素材服务、Google Fonts、云端TTS、在线生图或API Key。

## 安装

把整个目录放到本机 Skill 搜索路径之一：

- `~/.workbuddy/skills/talking-head-video-pipeline/`
- 豆包 Desktop：`~/Library/Application Support/Doubao/Default/.doubao/agent_mode/workspace/.user_skills/talking-head-video-pipeline/`

豆包 macOS 可直接通过安装脚本安装 ZIP（先备份同名旧版）：

```bash
bash scripts/install.sh talking-head-video-pipeline-6.0.0-dev.10.zip --doubao
```

装完先跑包自检：

```bash
python3 scripts/selftest.py --skip-env
```

依赖外部组件（不在本仓库内，由工作台或本机 venv 提供）：`ffmpeg` / `ffprobe`、`auto-editor`、faster-whisper 模型、erduo v1.1.1 父 Skill 与其固定运行时/角色参考、Wallstreet、Vibe-Knowledge（如需生图）、video-use（兼容 helper）、Chrome 浏览器。erduo 的旧 broll-* stage Skills 不属于新流程必需项。

## 运行环境要点

- Python 脚本用独立 venv 解释器运行；系统 Python 版本过新时部分依赖可能装不上。
- 转写必须走 `transcribe_local.py`；定剪辑切点用 `probe_segments.py` 的 VAD 分段，不用词级时间戳。
- 凭据、token、本机真实学生 / 个案信息一律不进仓库、不进脚本、不进稿件。
- 原片画面零滤镜零压暗；公司标准色 `#004da2` 及蓝色阶只作用于生成的叠加层；成片内嵌口播字幕；不放二维码（含占位框 / 假码）。

## 迭代约定

- 每次按指令改完：本地改稿 → 自检脚本与文档一致 → commit → push 到 `main`。
- 参考文件与脚本的口径变更，同步更新 `SKILL.md` 路由、目录结构与本 README。
- 版本号改动时：`VERSION`、`SKILL.md` 标题、`CHANGELOG.md` 三处一起更新，`selftest.py` 会校验一致性。
- 不在仓库内提交任何凭据、token、真实个案信息；样片成片、关键帧截图与打包 zip 不进本仓库。

## V6.0 集成开发版说明

当前分支 `v6.0.0-full-production`，版本 `6.0.0-dev.10` 以归档的 v4.2.0 完整生产链路为基线，保留原有阶段 A / B 能力，并将 V6 Visual Director 模块放入 `scripts/visual_director/`。V6 尚处于集成开发阶段，不能将 Alpha2 单独当作完整生产 Skill。

FFmpeg / FFprobe 解析优先级：显式参数或 `VIDEO_PIPELINE_FFMPEG` / `VIDEO_PIPELINE_FFPROBE` → `VIDEO_PIPELINE_HOME/bin`（默认 `~/.workbuddy/video-pipeline/bin`）→ 已知 WorkBuddy 离线目录 → PATH。无需为此修改 shell rc 文件。


## V6 六态统一合成（候选验收版）

`scripts/visual_director/render_visual_timeline.py` 是主流水线的确定性合成器，不取代 erduo 的 B-roll 创作权。它读取已通过校验的 shot-plan，将 speaker / overlay / split / pip / cover / cutaway 六种状态逐镜渲染，按顺序拼接，最后只从 Stage A clean A-roll 回贴一次音轨，并可烧录最终 SRT。

示例：

```bash
python3 scripts/visual_director/render_visual_timeline.py \
  --video edit/03_clean_a_roll.mp4 \
  --plan project/shot-plan.json \
  --srt edit/final.srt \
  --out renders/v6-final.mp4
```

`visual.asset_ref` 必须指向已存在的 PNG/JPG/WEBP 或 MP4/MOV/WEBM/MKV 文件，路径相对 shot-plan JSON。cover/cutaway 缺少素材会停止渲染；其他状态缺少素材时按安全策略退回主持人画面。当前脚本不直接渲染 HTML/JSON 场景，必须先由当前宿主已安装的 HyperFrames / erduo 创作链产出真实媒体文件。正常执行自动调用 `qc_gate.py`；只有 QC 返回 pass 才报告 qc_pass。此渲染器目前仍需真实宿主端到端验收，当前作为豆包宿主验收候选包；宿主端外部 Skill 调用、OpenCV 实机与真实视频端到端仍需用户在豆包内进行最终验收。


## V6 人物检测环境（首次使用时）

```bash
python3 scripts/visual_director/setup_vision_env.py
```

该命令只创建独立 vision-venv，不修改豆包 Python 或 Docling 环境。分析 clean A-roll 后，使用 `apply_subject_analysis.py` 将检测结果按源文件、时长和画布写入 shot-plan；失败时自动 fail-closed。


## V6 知识场景生成

将 v6/examples/knowledge-scene.example.json 或自有知识场景 JSON 转成可交接的 GSAP composition HTML：

```bash
python3 scripts/visual_director/render_knowledge_scene.py \
  --scene project/knowledge-scene.json \
  --duration 8 \
  --out project/knowledge-scene.html \
  --html-only
```

HTML 与同目录 assets 文件夹交给 erduo 主引擎按其当前支持流程处理，并核验实际 MP4/PNG 产物；若不支持该 HTML，停止并请求明确批准 HyperFrames 降级。Vibe-Knowledge 仅按需提供图片/分层视觉资产。HyperFrames 只作为用户明确批准后的降级选项，命令需追加 --allow-hyperframes-fallback；不会默认绕过 erduo。


环境自检还会扫描 Doubao Desktop 的 .user_skills 根目录，因此豆包侧安装的外部技能也会纳入可用性检查；若外部技能未安装或未被当前宿主识别，报告会标记缺失，不会伪称已调用。
