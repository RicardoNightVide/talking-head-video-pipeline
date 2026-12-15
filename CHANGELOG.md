# Changelog

## 5.0.0

- 重构为面向40–50秒中文口播的短视频工作流。
- 移除多Skill串联架构：Erduo、Wallstreet、Vibe-Knowledge、video-use不再是必需依赖。
- 保留保守去废话、原声剪辑、本地ASR、字幕、图片生成、B-roll生成、镜头调度和成片QC。
- 采用单一shot-plan作为镜头、素材、时间码与镜头动作的唯一事实来源。
- 吸收Jinchenma的逐字稿审阅、重录take选择、音频边界保护、语义动效组件与定量QA方法。
- 不依赖MLX Whisper，不全局升级HyperFrames，适配Intel Mac CPU路径。
- 新增全局帧边界量化、镜头执行器和离线自检。
- 保留原仓库已存在的Stage A本地剪辑脚本，旧模板和重复规则不再进入V5主流程。

## 4.x
历史版本与兼容性记录见Git历史及旧版分支。