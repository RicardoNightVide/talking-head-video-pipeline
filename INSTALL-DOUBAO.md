# 豆包 / WorkBuddy 安装说明（V6.0.0-alpha.2）

## 先确认你使用的宿主

把 ZIP 当作附件发到普通聊天里，不等于已经安装 Skill。宿主必须支持读取 Skill 文件并运行本地 Python / FFmpeg。

本项目 V3.9 测试记录中的本地目录是 `~/.workbuddy/skills/`。如果这次仍然由 WorkBuddy 执行豆包模型，请使用下面的安装命令。若你使用的是独立豆包网页聊天，且它没有本机终端和本地 Skill 安装目录，则不能靠上传 ZIP 让它直接运行这些 Python / FFmpeg 脚本；需要在具备本地文件与命令执行能力的 Agent 宿主中安装。

## macOS 安装（推荐：先解压，再执行安装脚本）

1. 将 `talking-head-visual-director-v6.0.0-alpha2.zip` 解压。
2. 在终端进入解压后的 `v6-visual-director` 文件夹。
3. 执行：

```bash
bash ./install.sh "$HOME/.workbuddy/skills/talking-head-visual-director"
```

安装器会先备份同名旧目录，再安装，并运行离线自检。它不会删除原来的 `talking-head-video-pipeline`。

如果你的 Skill 宿主不是 WorkBuddy，不要猜路径；先让宿主说明它实际加载的 Skill 目录，再把上面命令中的目标目录替换为真实路径。

## 安装后自检

```bash
python3 "$HOME/.workbuddy/skills/talking-head-visual-director/scripts/selftest.py"
python3 "$HOME/.workbuddy/skills/talking-head-visual-director/scripts/validate_shot_plan.py" \
  "$HOME/.workbuddy/skills/talking-head-visual-director/examples/shot-plan.example.json" --json
python3 "$HOME/.workbuddy/skills/talking-head-visual-director/scripts/validate_knowledge_scene.py" \
  "$HOME/.workbuddy/skills/talking-head-visual-director/examples/knowledge-scene.example.json" --json
python3 "$HOME/.workbuddy/skills/talking-head-visual-director/scripts/camera_smoke_test.py"
```

最后一条需要本机已经安装 FFmpeg 和 FFprobe。

## 给豆包 / Agent 的使用指令

```text
请读取 talking-head-visual-director 的 SKILL.md，并先运行 scripts/selftest.py。
这次只测试 V6 Alpha 已经实现的独立模块，不要把它误报成完整剪辑流水线。

测试素材必须是没有叠加字幕卡、B-roll、图解的干净真人原片。先检查输入信息，再运行人物区域分析；人物检测置信度不足就禁止浮层，不要猜测人脸位置。

镜头调度测试必须生成 camera plan，运行 validate_shot_plan.py，再用 execute_camera.py 真实渲染；提供 camera-receipt.json 和推近/横移前后帧。不能只写计划 JSON。

专业知识点可按 knowledge-scene schema 制作全屏不透明图解或纸片动画样板，但必须明确标注示意内容，并在最终画面合成前检查字幕安全区。

重要限制：V6 Alpha 尚未实现废话/口误语义删除、完整 A-roll EDL、自动 B-roll 搜索与授权登记、六种画面状态的全片合成、最终成片音频回贴与完整 QC。不要自行声称这些功能已经通过测试，也不要覆盖旧 Skill。完成后逐项列出已执行命令、真实生成文件和未实现项目。
```

## 本次 Alpha 的范围

V6.0.0-alpha.2 是导演与视觉执行模块，不是 V3.8/V3.9 的完整替代品。请先在副本项目中验证，不要覆盖正在使用的正式剪辑 Skill。
