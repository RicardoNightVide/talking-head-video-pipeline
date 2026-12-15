# 口播短视频导演与剪辑系统 V5.0

面向40–50秒中文口播短视频。目标是把原有废话删除、原声剪辑、图片生成、B-roll生成、镜头调度和成片质检整合成一条清晰流水线，减少外部Skill堆叠与重复渲染。

## V5重构原则

- 单宿主工作：默认豆包，不要求跨软件搬运素材。
- 一份导演计划：镜头、素材、运动和时间码统一管理。
- 原声优先：保守去废话，保护轻声字、气口和自然尾音。
- 视觉服务语义：人物、图片、B-roll、截图和图解按内容切换。
- 镜头动作真实执行：数字推拉先渲染到人物底片，再进入最终合成。
- 本地优先：Intel Mac兼容，不依赖MLX Whisper，不全局升级HyperFrames。
- 可核验：区分计划、调用、渲染、质检和人工画面复核。

## 快速安装/更新

在豆包桌面端发送：

~~~text
请更新我的 talking-head-video-pipeline Skill 到 V5.0。
先定位当前会话实际加载的 talking-head-video-pipeline 安装目录；若找到，安装时将 SKILL_INSTALL_DIR 设为该目录的父目录，确保升级的是正在使用的那一份。
然后执行：
WORK=$(mktemp -d /tmp/talking-head-v5.XXXXXX)
git clone --depth 1 -b v5.0-shortform-rebuild https://github.com/RicardoNightVide/talking-head-video-pipeline.git "$WORK"
bash "$WORK/scripts/install.sh" "$WORK"
安装脚本会先备份旧版，再镜像安装并清理旧版残留文件；默认优先检测 .agents/skills，其次检测 .workbuddy/skills。
不要删除备份，不要修改其他Skill。
安装后运行 python3 scripts/v5_selftest.py、python3 scripts/v5_plan.py --self-test、python3 scripts/v5_env.py。
不要自动升级HyperFrames或安装MLX Whisper。
最后报告版本、安装路径、自检结果和不可用能力。
~~~

## 单条视频使用

~~~text
请用V5流程剪辑这条40–50秒口播视频。
保留原声和原意，删除确认无信息量的废话/重复/口误，拿不准的保留。
根据口播内容生成必要的图片和B-roll，设计有承接的镜头调度。
先完成逐字稿与剪辑决策，再完成导演计划、资产生成、镜头执行、最终合成和质检。
一次交付全片，不要先生成多版。
~~~

## 目录

- SKILL.md：唯一主流程和硬规则。
- references/shortform-workflow.md：短视频流程与时间线契约。
- references/pipeline-stage-a.md：保守去废话、重录take、切点保护与字幕规范。
- references/jinchenma-adaptation.md：吸收的审稿、take选择、动效和QA方法。
- references/visual-direction.md：镜头调度与图片/B-roll规范。
- references/capability-adapters.md：图片生成、B-roll、镜头语言和时间线辅助的可选适配器。
- references/intel-mac.md：Intel Mac运行约束。
- references/mainland-network.md：中国大陆网络与离线优先策略。
- scripts/v5_plan.py：导演计划验证与全局帧量化。
- scripts/v5_camera.py：人物画面数字推拉执行器。
- scripts/v5_selftest.py：离线自检。
- 现有Stage A脚本：本地转写、保守剪辑、SRT构建和QC工具。

## 版本边界

V5不把Erduo、Wallstreet、Vibe-Knowledge、video-use或Jinchenma上游Skill设为硬依赖。当前宿主若确实拥有相应生成/渲染能力，可作为能力调用；否则必须按报告标记降级，不得假装调用。