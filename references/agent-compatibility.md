# 豆包与 WorkBuddy 适配规范 v4.0

## 职责边界
- 豆包：中文任务理解、脚本/分镜分析、导演计划生成、素材描述与交付说明。是否能访问本机文件/执行 shell 取决于当前产品入口与授权，不得默认假设。
- WorkBuddy：优先承担本地文件读取、调用 Python/FFmpeg/auto-editor/Whisper/HyperFrames、创建项目目录、自检和渲染。执行前检查授权目录。
- 能读取 Skill 不代表能运行 shell。缺少权限时输出可复制命令，不虚构执行结果。

## 通用协议
1. 确认输入视频路径、目标时长（默认45秒至5分钟）、画幅（默认9:16）、是否允许重排、是否保留全部观点。
2. 读取 SKILL.md 和所引用 reference，不要只读 README 或旧压缩包。
3. 运行 python3 scripts/selftest.py --skip-env；本机执行再运行 python3 scripts/check_env.py --json。
4. 生成 director-plan.json 并校验，记录事实来源、素材授权和待核验项。
5. 本地渲染优先；外部服务不可达时走缓存、CPU fallback、无BGM模式。
6. 只有真实执行成功才能报告完成。无本机权限时交付 plan、EDL、SRT 和 WorkBuddy 指令，不得声称已生成 MP4。

WorkBuddy：按视频单独建项目，不覆盖源片；先只读扫描输入；输出到 exports、renders、plans；使用探测到的 Python/FFmpeg 绝对路径；长素材先 probe、再分段；CPU为基线，硬件编码探测通过后才启用。

豆包：以 GitHub main 分支当前 SKILL.md 为入口，继续读取 references、schemas、examples。若无法访问 GitHub，在可联网环境下载仓库 ZIP 后导入完整 Skill 目录，不要只粘贴 SKILL.md。无法读取的文件必须报告，不得自行补写。
