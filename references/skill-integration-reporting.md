# V6 外部 Skill 调用记录操作说明

本工具只负责记录证据，**不会代替豆包调用 Skill**。调用必须先在当前 Doubao Desktop Agent 会话内真实发生，再写入报告。禁止先写 invoked 再补产物。

## 1. 初始化本次任务报告

在当前项目工作目录执行：

```bash
python3 scripts/skill_integration_report.py init \
  --report skill-integration-report.json \
  --host doubao \
  --skill-root "$HOME/Library/Application Support/Doubao/Default/.doubao/agent_mode/workspace/.user_skills"
```

## 2. 记录真实调用

`--action` 写真实工具名/脚本命令；`--exit-code 0` 只用于真实成功返回；`--evidence` 或 `--output` 必须指向当前任务中真实存在的文件。工具会检查文件存在性。只读 Skill 的 SKILL.md 可作为读取证据，但不能仅凭发现安装目录记录 invoked。

### erduo

Director、fresh Creator、Parent render、independent Reviewer、targeted revision 每完成一个阶段，分别记录一次。Reviewer 的 evidence 必须是实际审看记录/联系表批注或宿主可导出的审核文件，不能用 Creator 自评代替。

```bash
python3 scripts/skill_integration_report.py record --report skill-integration-report.json \
  --module erduo-broll-loop-engineering --status invoked \
  --action "Doubao native agent: erduo Director task" --exit-code 0 \
  --skill-path "/实际安装目录/erduo-broll-loop-engineering/SKILL.md" \
  --version "1.1.1" --phase director --evidence "broll-plan.json"
```

把 `--phase` 依次替换为 `fresh_creator`、`parent_render`、`independent_reviewer`、`targeted_revision`。每次证据文件都必须真实存在。

### Wallstreet

```bash
python3 scripts/skill_integration_report.py record --report skill-integration-report.json \
  --module wallstreet-explainer --status invoked \
  --action "Doubao native agent: Wallstreet camera direction" --exit-code 0 \
  --skill-path "/实际安装目录/wallstreet-explainer/SKILL.md" \
  --evidence "director-plan.json" --shot-count 8 --camera-fields-complete
```

`camera-fields-complete` 仅在每镜的 framing、camera_move、host_state、transition_mechanism、continuity_anchor、shot_purpose 六项都真实填写时添加。

### Vibe-Knowledge / video-use

只在本次确实需要并成功调用时记录 `invoked`；如果不需要，记录 `skipped` 并说明原因。Vibe 的 output 必须是生成且落盘的图片/分层文件；video-use 的 output 必须是 helper 实际产出的 transcript pack 或 timeline view。

```bash
python3 scripts/skill_integration_report.py record --report skill-integration-report.json \
  --module vibe-knowledge --status invoked \
  --action "Doubao native agent: Vibe image asset generation" --exit-code 0 \
  --output "assets/knowledge-01.png" --generated-count 1 \
  --cost-approval "free/local or user-approved"
```

未安装、不可调用、宿主不支持独立上下文等情况，记录 `blocked` 或 `partial`，并写清原因；不得用同一上下文角色扮演冒充独立 Agent。

## 3. 完成本次报告

```bash
python3 scripts/skill_integration_report.py finalize --report skill-integration-report.json
```

只有 erduo 五阶段全部有真实证据、Wallstreet 每镜六项调度字段齐全，且无 blocked/partial 时，报告才会给出 `full`。Vibe 与 video-use 可按任务需要跳过，但必须明确记录原因。其他情况一律 `partial` 或 `not_started`。

## 4. 状态含义

- `available`：发现安装/可读取，不代表已调用。
- `invoked`：有成功执行记录及真实存在的证据/产物文件。
- `skipped`：本次不需要或未调用，必须说明原因。
- `blocked`：依赖或权限阻断。
- `partial`：只完成部分能力，或宿主不支持要求的独立上下文。
