# V6.0 集成状态与验收边界

当前分支以 `archive/pre-rebuild-main-20261217` 的 v4.2.0 为生产基线。原则是增量升级，不重写、不删除旧链路。

## 已保留的原生产能力

以下文件直接继承自 v4.2.0 基线，未由 V6 Alpha2 替换：

- 阶段 A：auto-editor 静音粗剪、faster-whisper 本地转写、保守去口误/重复表达、VAD 分段、EDL 渲染、SRT/逐字稿生成。
- 阶段 B：erduo B-roll 主引擎调用契约、Wallstreet 镜头调度、Vibe-Knowledge 视觉资产路由、video-use 时间线辅助。
- HyperFrames 降级渲染流程、composition preflight、原声/字幕合成规则。
- qc_gate：规格、解码、黑段、静音、响度、时长、抽帧与底部一致性质检。

注意：erduo / Wallstreet / Vibe-Knowledge / video-use 是外部 Skill，仓库保留调用契约，不把“文档存在”误报成这些外部 Skill 已安装或成功调用。

## 已迁入的 V6 模块

- 六状态导演计划门禁：speaker / overlay / split / pip / cover / cutaway。
- 人物区域保护分析（可选 OpenCV；依赖缺失时 fail-closed）。
- FFmpeg zoompan 数字运镜执行器及执行收据。
- 知识画面结构门禁、纸片动画 HTML 样板、镜头入口/中段/退场抽帧审片。
- V6 模块位于 `scripts/visual_director/`；样例、Schema、导演规则与模板位于 `v6/`。

## 本轮已修复的本机调用根因

V6 Alpha2 原有三个脚本只调用 `shutil.which()`，而豆包 Agent 的 PATH 不包含本机离线 FFmpeg 目录。

新增 `scripts/visual_director/media_tool_resolver.py`，解析顺序：

1. CLI 显式参数；
2. `VIDEO_PIPELINE_FFMPEG` / `VIDEO_PIPELINE_FFPROBE` 环境变量；
3. `VIDEO_PIPELINE_HOME/bin`，默认 `~/.workbuddy/video-pipeline/bin`；
4. 用户验收报告中已存在的 `~/WorkBuddy/2026-12-01-14-33-38/neuron-video/bin`；
5. `/usr/local/bin`、`/opt/homebrew/bin`；
6. 当前 PATH。

因此不需要改动 .zshrc / .bash_profile，也不需要重复安装机器上已有的 FFmpeg。执行器会把解析出的绝对路径传递给下游子进程。

## 尚未完成 / 不得宣称完成

- 六种状态统一时间轴渲染器（目前 V6 运镜脚本只输出无声 A-roll 中间片）。
- B-roll 自动检索/下载/授权记录与最终镜头合成；原有 erduo 路由仍需在豆包宿主中实测调用能力。
- OpenCV 在豆包 Python 3.14.7 环境的安装与真人干净 A-roll 检测。
- V6 知识画面/纸片动画在实际 HyperFrames 0.7.104 环境中的渲染。
- 字幕、唯一原声、全部视觉状态、B-roll 与音轨最终装配后的端到端 QC。
- 用户 Intel Mac + 豆包宿主的完整 40–50 秒真实成片验收。

## 验收原则

- 不以计划 JSON 通过代替渲染通过。
- 不以无声中间片代替最终 MP4。
- 不以合成测试图代替真人口播审片。
- 不以外部 Skill 已安装代替实际调用。
- 最终验收必须输入一段原片，输出一条完整 MP4、SRT、EDL、镜头计划、模块调用报告、关键帧审片图与 QC JSON；原始素材只读。
