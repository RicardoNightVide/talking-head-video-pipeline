# 豆包 / WorkBuddy 单软件运行规范 v4.2

## 核心原则：二选一，不串联
一次视频任务只使用**豆包或 WorkBuddy 中的一款软件**。两者是可独立运行的宿主环境，不是分工搭档；不允许“豆包写脚本、WorkBuddy剪辑”或相反，也不要求用户在两个软件之间传文件、复制中间结果或维持双端会话。

## 专业模块兼容等级

本项目的阶段 B 目标是 erduo v1.1.1 父 Skill 角色接力 + Wallstreet 镜头调度 + Vibe-Knowledge 视觉资产 + video-use 分析辅助。erduo 新流程使用父 Skill 自带的角色参考，禁止同时加载旧 broll-* stage Skills。必须先检查当前宿主是否真的能读取这些 Skill、启动 fresh contexts、运行 helper、调用图片生成工具和审看实际渲染媒体。

- **FULL**：当前宿主能够加载 erduo 当前父 Skill，并原生支持其要求的独立 Director / Creator / Reviewer 上下文；Wallstreet、Vibe-Knowledge 按需真实调用；video-use 兼容 helper 可运行。
- **PARTIAL**：Skill 文件可读取，但当前宿主不能提供 erduo 所需的独立上下文，或 Wallstreet / Vibe-Knowledge / video-use 某个模块缺失。报告具体缺项；不能声称完成缺失模块。
- **BLOCKED**：无法读取素材、Skill 或执行必要的本地工具。停止对应阶段并报告最小补救步骤。

**重要：** erduo v1.1.1 上游支持矩阵目前标记 macOS + Codex 为 supported core、macOS + Claude Code 为 experimental；上游 README 已声明停止维护。豆包或 WorkBuddy 没有官方验证，只有通过当前会话真实能力验证后才能标记兼容；不能因能读取 SKILL.md 或能运行 Shell 就推断 FULL。不得将同一上下文中的角色扮演称为独立 Creator / Reviewer。

## 单软件端到端工作流

当前宿主软件必须在自身权限范围内依次完成：
1. 读取输入视频、字幕、素材和用户要求；不覆盖原始文件。
2. 理解口播内容，确定45秒至5分钟目标时长、9:16默认画幅、保留原声和剪辑边界。
3. 使用本项目本地 Whisper / EDL 生成干净版与 SRT；video-use 仅作为兼容的转写阅读和时间线辅助。
4. 读取 erduo 父 Skill；Wallstreet 输出逐镜导演字段；Vibe-Knowledge 按需生成实际视觉资产；校验 director plan。
5. 由 erduo 主引擎制作 B-roll；只在 erduo 缺失或不兼容且用户接受降级时使用 HyperFrames fallback。
6. 由当前宿主检查实际媒体、音画、字幕、镜头承接和视觉资产落地；交付模块调用报告。

## 开工能力探测（必须先做）

逐项检查当前宿主软件是否实际具备：
- 读取本机视频和项目目录的权限；
- 运行 Python 3、Shell 命令的能力；
- 访问 ffmpeg / ffprobe、auto-editor、Whisper 模型和渲染环境的能力；
- 读取 erduo、Wallstreet、Vibe-Knowledge、video-use 的实际 Skill 路径；
- erduo 内部独立上下文能力；
- Vibe-Knowledge 图片生成能力及付费额度审批机制；
- 创建文件、渲染 MP4、读取渲染结果的权限。

## 豆包独立运行配置
- 豆包读取 Skill 后，必须先检测当前豆包入口是否有本地文件访问、终端/代码执行、文件写入和渲染权限；不能根据“能读取 GitHub”推断有这些权限。
- 若不支持 erduo 的独立上下文接力，标记 PARTIAL；未经用户同意不得静默切换为质量降级的通用 HyperFrames 模板。
- 无终端或本地文件权限时，只能交付已实际完成的导演计划、剪辑决策表、SRT/EDL及明确的权限缺口。
- GitHub 不可访问时，使用完整仓库 ZIP 离线导入；不可只读取 SKILL.md 而忽略 references、schemas、examples 和 scripts。

## WorkBuddy 独立运行配置
- WorkBuddy 独立读取授权目录，按视频创建独立项目目录，禁止覆盖源片。
- 使用探测得到的 Python、FFmpeg、auto-editor、Whisper、渲染工具实际路径；不得假定 PATH、GPU 编码或浏览器路径可用。
- 只有 WorkBuddy 当前版本确实能启动 erduo 所需的独立上下文时才标记 FULL；否则标记 PARTIAL。
- CPU 是默认编码基线；仅在 FFmpeg 明确探测到 AMD AMF 等可用编码器后才启用硬件编码，否则回退 libx264。
- 国内网络不可用时优先本地缓存和离线模式；镜像只用于可选依赖下载，不得成为每次剪辑的运行时依赖。

## 统一交付记录
每次交付注明：当前宿主软件、FULL/PARTIAL/BLOCKED 状态、各 Skill 实际读取路径、实际运行的命令、模块调用状态、测试结果、产物路径、未完成事项。未执行的步骤明确标为“未执行”，不得补造日志。
