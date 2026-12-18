---
name: talking-head-visual-director
version: 6.0.0-alpha.2
description: 真人口播视觉导演模块：镜头计划约束、人物安全区域分析、FFmpeg 数字运镜、全屏知识图解规格与审片工具；不是完整剪辑流水线。
---

# Talking-head Visual Director 6.0 · Alpha 2

这是全新视觉导演模块，不是 V3.8 / V3.9 的补丁。本 alpha 交付导演状态门禁、人物区域分析、真实数字运镜执行、全屏知识画面规格与纸片动画样板。**它不是可直接替换 V3.8 的完整生产 Skill**：完整 Stage A 语义剪辑、B-roll 检索与授权、各状态全片合成、字幕/音轨最终装配仍需接入。

## 不可妥协的导演原则

1. **真人口播是默认画面。** 开场、观点、情绪、解释、总结和结尾优先保留真人。没有新增信息收益时不换画面。
2. **B-roll 不是装饰。** 每个 B-roll 必须对应具体口播锚点、具体对象/动作、来源和退场节点；“说到学习就放学生”“说到科学就放实验室”一律不通过。
3. **六种状态不可混淆：** `speaker`、`overlay`、`split`、`pip`、`cover`、`cutaway`。禁止把全屏知识图解做成一堆半透明卡片。
4. **专业知识点允许全屏接管。** `cover` 是 opacity ≥0.98 的不透明全屏图解/插图/纸片动画，完全盖住真人底片；完成解释后下一镜必须回到真人。
5. **Overlay 必须经过人物避让。** 人脸、头部、肩膀、手势和字幕区都是 keep-out 区。没有可靠人物区域时，禁止 overlay，降级为干净真人或不透明 cover。
6. **镜头计划必须能执行。** 推近 / 拉远 / 横移 / 景别跳切必须有数值变化，真实渲染后留执行收据。不能因为 plan 里写了 `push_in` 就报成功。
7. **技术 PASS ≠ 视觉 PASS。** 必须抽取实际视频关键帧和完整预览，检查画面；每个 overlay / cover / cutaway 至少看进场、中段、退场。
8. 原片只读，锁定口播音轨统一贴回一次；事实、数据和论文结论不得由画面模型编造。

## 安装

先阅读 `INSTALL-DOUBAO.md`。WorkBuddy 已知安装路径可用 `bash ./install.sh "$HOME/.workbuddy/skills/talking-head-visual-director"`。不要把 ZIP 作为普通聊天附件就当成已安装。

## 执行步骤

1. `inspect_inputs`：探测原片分辨率、时长、帧率、音轨，确认源文件。
2. **当前版本缺失的 Stage A**：语义转写、重启/口误/重复识别、废话删除和 EDL 生成尚未实现。必须由已有剪辑流水线先提供干净 A-roll、最终 SRT 与锁定时间轴；不得声称 V6 Alpha 自己完成了这些工作。
3. 对**干净 A-roll**运行人物区域分析：
   ```bash
   python3 scripts/analyze_subject.py clean-a-roll.mp4 --interval 0.5 --window 3 --out subject-analysis.json
   ```
   如果检测置信度低于 0.65、多人或位置不稳定，关闭浮层；不要假装识别成功。
4. 导演生成 `shot-plan.json`，每段明确 `spoken_anchor / takeaway / treatment / camera / visual / overlays / return_to_speaker`。
5. 强制门禁：
   ```bash
   python3 scripts/validate_shot_plan.py shot-plan.json --json
   ```
   有 error 不渲染。
6. 对全屏知识段生成 `knowledge-scene.json`，并运行：
   ```bash
   python3 scripts/validate_knowledge_scene.py knowledge-scene.json --json
   ```
   选择流程、循环、因果、曲线、对照、解剖结构等对应画面 grammar；不能把专业知识一律画成卡片。
7. 执行真实真人镜头（只输出无声 A-roll 运镜中间片，不负责 cover/cutaway/overlay 合成）：
   ```bash
   python3 scripts/execute_camera.py --video clean-a-roll.mp4 --plan shot-plan.json --out camera-a-roll.mp4
   ```
   它会生成 `camera-a-roll.mp4.camera-receipt.json`。这是真正执行的视频中间片，只有输出可解码、时间和画幅通过且存在实际镜头事件才可报告 PASS。
8. **当前版本缺失的全片合成器**：将 `cover` 以不透明全屏 HTML/SVG/Canvas/纸片动画渲染；`cutaway` 使用有来源的全屏视频或图片序列；`overlay` 只能在通过人物和字幕避让的区域合成。Alpha 只提供样板与规格门禁，不提供统一自动合成命令。
9. 统一拼接画面、字幕和唯一音轨；输出关键帧拼图、完整预览和 QC 报告。
10. 抽取每段入口、中段和退场关键帧：
   ```bash
   python3 scripts/extract_review_frames.py --video final.mp4 --plan shot-plan.json --out-dir review-frames
   ```
11. 视觉审片：任何遮脸、无关 B-roll、封面漏底、字幕遮挡、静态卡片堆叠或镜头计划未执行，均为 revise，不得交付。

## 代码范围和限制

- `scripts/validate_shot_plan.py`：拒绝无效状态、透明 cover、浮层 B-roll、压脸/压字幕、错误回归、假运镜和会裁掉主体的构图。
- `scripts/analyze_subject.py`：可选 OpenCV Haar 人脸采样；仅输出保守人物包围区域。多人、检测置信度低或素材复杂时 fail-closed。
- `scripts/execute_camera.py`：FFmpeg `zoompan` 实际执行推近、拉远、横移、跳切。它只生成无声真人 A-roll 运镜中间片，不渲染 cover/cutaway/overlay；它是数字取景，不声称是真实光学摄影机运动或 AI 跟踪。
- `scripts/camera_smoke_test.py`：用静态测试图证明 push 与 pan 有实际像素变化。
- `templates/paper-cut-task-breakdown.html`：全屏不透明知识画面样板；依赖项目本地 GSAP、Noto Sans SC 字体和 HyperFrames 工程包装，尚非任意概念自动生成器。
- 当前 alpha 未替代完整转写/EDL、B-roll 搜索/授权核验、全片合成和视觉审片链路；不得把本 alpha 称为完整生产版。


## Alpha 2 运镜边界修正

- `pan_x` / `pan_y` 必须有至少 1.04× 的裁切余量，1.0× 全画幅时禁止宣称横移成功。
- 焦点窗口超出原素材边界时，计划校验失败，避免被 FFmpeg clamp 后实际运动不足。
- 这些检查由 `scripts/selftest.py` 做正向与负向回归。
