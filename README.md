# Talking-head Visual Director 6.0 · Alpha 2

全新口播视觉导演模块。针对 V3.9 测试中出现的“图解/B-roll 无理由覆盖真人”和“镜头计划写了运镜但没有真实运动”问题，加入了严格状态门禁、主体安全区检查、FFmpeg 逐帧数字运镜、知识图解规格校验与逐镜抽帧审片工具。

## 本包已经实现

- `scripts/validate_shot_plan.py`：六种画面状态、主体区域、字幕安全区、B-roll 来源与时长、cover 回归、实际镜头参数的门禁。
- `scripts/analyze_subject.py`：基于 OpenCV Haar 人脸检测采样，生成按时间分段的保守主体保护框。检测不足时要求 fail-closed；它不是高精度人物/手势跟踪器。
- `scripts/execute_camera.py`：FFmpeg `zoompan` 数字运镜，输出无声 A-roll 中间视频与 JSON receipt。它不负责 cover、cutaway、overlay 的最终合成。
- `scripts/camera_smoke_test.py`：静态测试图端到端测试推近和横移是否真的改变画面。
- `scripts/validate_knowledge_scene.py`：全屏知识图解/纸片动画的结构、字幕安全区、事实标签和动作事件校验。
- `scripts/extract_review_frames.py`：为每镜抽取进场、中段、退场帧并制作 contact sheet。
- `templates/paper-cut-task-breakdown.html`：全屏不透明纸片动画 HTML 样板，仍依赖宿主本地的 GSAP、字体和 HyperFrames 工程环境，不能单独视为可直接渲染的独立工程。

## 安装

先看 [`INSTALL-DOUBAO.md`](INSTALL-DOUBAO.md)。ZIP 附件本身不会自动成为 Skill；宿主必须支持 Skill 目录和本地命令执行。

WorkBuddy 的已知安装目录可执行：

```bash
bash ./install.sh "$HOME/.workbuddy/skills/talking-head-visual-director"
```

## 自检

```bash
python3 scripts/selftest.py
python3 scripts/validate_shot_plan.py examples/shot-plan.example.json --json
python3 scripts/validate_knowledge_scene.py examples/knowledge-scene.example.json --json
python3 scripts/camera_smoke_test.py
```

## 当前明确未实现

**本 Alpha 不能独立完成一条 40–50 秒完整口播剪辑。** 尚未集成：本地转写与语义废话/口误删除、EDL 粗剪与音频接缝、自动真实 B-roll 检索/授权台账、全屏 cover/真实 cutaway/overlay 的统一合成、字幕全片合成、原声最终回贴和完整成片 QC。

因此，它现在只能用于测试导演计划约束、人物保护区域分析、真实数字运镜组件和知识图解规格，不应覆盖你现有的正式剪辑 Skill。

## 已验证范围

- Python 3.13 / FFmpeg 7.1.5 的 Linux 容器测试。
- 10/10 导演计划回归测试。
- 知识图解示例通过。
- 静态测试图实际生成 540×960、30fps、4 秒 MP4；推近与横移均产生可测像素变化并生成 camera receipt。
- 不代表已经在 Intel Mac + 豆包 / WorkBuddy 环境或你的干净真人原片上通过视觉验收。
