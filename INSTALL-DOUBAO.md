# 豆包 Desktop 安装与验收（V6.0.0-dev.10）

## 安装

1. 从本仓库 GitHub Actions 最近一次成功的 **Skill self-test** 运行记录中，下载名为 `talking-head-video-pipeline-v6.0.0-dev.10` 的 ZIP Artifact。
2. 解压 ZIP，得到 `talking-head-video-pipeline` 文件夹。
3. 打开终端，进入解压出来的文件夹，执行 `bash scripts/install.sh --doubao`。脚本会自动备份同名旧版，再安装到豆包 Desktop Skill 目录：

   `~/Library/Application Support/Doubao/Default/.doubao/agent_mode/workspace/.user_skills/talking-head-video-pipeline/`

4. 确认该目录第一层直接包含 `SKILL.md`、`VERSION`、`scripts/`、`references/`、`v6/`。不要把文件夹再套一层同名目录。
5. 安装脚本会保留旧版备份；不要手动删除备份。

## 豆包内一次性验收指令

请完整读取当前已安装的 talking-head-video-pipeline Skill。先运行包自检：

```bash
python3 scripts/selftest.py --skip-env
```

然后运行：

```bash
python3 scripts/check_env.py --json
```

以本机 93.827 秒竖屏 MOV 测试素材执行一次完整任务。必须严格按 SKILL.md 的 Stage A → 人物检测 → erduo / Wallstreet / Vibe-Knowledge / video-use → 六态合成 → 最终字幕与原声 → qc_gate 顺序执行。不要跳过阶段，不要把 HTML/JSON 当作已渲染视频，不要伪造外部 Skill 调用证据。任何外部 Skill 不支持或无法调用时如实记录 PARTIAL / BLOCKED，不要自动改用 HyperFrames；先停止并报告缺项。

交付 MP4、SRT、EDL、shot-plan、实际媒体资产、skill-integration-report.json、render-report、QC JSON 与关键帧联系表。

## 验收边界

GitHub Actions 已通过 Ubuntu 合成回归，不代表豆包宿主、Intel Mac OpenCV、第三方 Skill 接力或真实素材端到端已经通过。此次安装就是唯一一次真实宿主验收。正式替换旧版前，先核对完整报告；原生产版本保持不动。
