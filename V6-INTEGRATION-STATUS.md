# V6.0 集成状态与验收边界

更新时间：2026-12-18  
当前开发版本：6.0.0-dev.10  
开发分支：v6.0.0-full-production  
生产基线：archive/pre-rebuild-main-20261217（v4.2.0）

本分支始终以 v4.2.0 完整生产链路为基础增量开发。没有修改 main，也没有合并或覆盖归档生产基线。

## 已保留的原生产能力

以下生产核心直接继承自 v4.2.0，SHA 校验确认未被本轮 V6 改写：

- 阶段 A：auto-editor 静音粗剪、本地 faster-whisper 转写、保守语义删减/EDL、SRT / 逐字稿生成。
- 阶段 B：erduo B-roll 主引擎调用契约、Wallstreet 镜头调度、Vibe-Knowledge 视觉资产路由、video-use 时间线辅助。
- HyperFrames 降级渲染、composition preflight、原声/字幕合成规则。
- qc_gate：规格、解码、黑段、静音、响度、时长、抽帧与底部一致性质检。

外部 Skill 的安装与调用仍必须以当前宿主的真实执行记录为准；仓库文档不代表外部 Skill 已安装或成功调用。

## 已完成的 V6 开发工作

1. **FFmpeg / FFprobe 解析器**：显式参数、环境变量、VIDEO_PIPELINE_HOME、已知 WorkBuddy 离线目录与 PATH 多级解析；不要求修改 shell 配置。
2. **Doubao Desktop Skill 发现**：check_env.py 现在扫描 Doubao Desktop 的 .user_skills 根目录，并与 WorkBuddy / Agents 目录合并检查；同一宿主可以识别豆包侧安装的技能。
3. **独立 OpenCV 环境引导**：setup_vision_env.py 在独立 vision-venv 安装 NumPy / opencv-python-headless；check_env.py 新增可选 vision_runtime 检查，验证 cv2 导入、Haar XML 存在且可加载。
4. **人物区域安全交接**：analyze_subject.py 成功结果显式返回 status=pass；apply_subject_analysis.py 校验源文件、时长、画布，将区域写入 shot-plan；检测失败则清空区域并 fail-closed。
5. **六态统一合成器**：render_visual_timeline.py 实现 speaker / overlay / split / pip / cover / cutaway；支持图片与视频资产；全屏 takeover 缺素材时停止；主持人运镜按镜头计划执行。
6. **唯一原声与最终合成**：视觉段使用 FFV1 10-bit 无损中间文件，拼接后从 clean A-roll 只映射一次原声；最后叠加固定底部安全带与可选最终 SRT，再统一进行一次 H.264 有损编码。
7. **自动最终 QC**：合成器默认调用 qc_gate.py；只有 QC 通过才返回 qc_pass，QC 失败则阻止成功退出。
8. **回归测试**：GitHub Actions 执行 16 秒、270×480、30fps 合成视频，逐一覆盖六种画面状态；同时验证人物检测成功交接与失败 fail-closed。
9. **品牌动态字幕**：新增 SRT→ASS 转换，白色粗体、半透明 #004da2 品牌蓝底、逐条约 90ms 淡入淡出、11% 底部安全边距；字幕作为最后一道视频滤镜叠加，原始 SRT 不改写。\n10. **Skill 调用证据报告器**：新增 skill_integration_report.py 与操作手册；虚报 invoked 会被拒绝，FULL 必须有 erduo 五阶段各自独立的真实证据文件和 Wallstreet 每镜完整调度字段。

## 已通过的自动化验收

最新已通过的六态合成工作流：

- 8 个连续镜头，覆盖 speaker / overlay / split / pip / cover / cutaway。
- 生成 16 秒竖屏测试片，输出 270×480、30fps。
- clean A-roll 音轨只映射一次。
- QC：0 errors、0 warnings。
- 另验证 OpenCV 分析失败时人物区域清空，以及成功分析时区域正确写入 shot-plan。

这证明当前合成器在 GitHub Ubuntu + FFmpeg 环境下能完成六态媒体合成、音轨回贴和 QC。**这不是用户 Intel Mac 的实机验收，也不是 1080×1920 真实口播片验收。**

## 尚未完成 / 不得宣称完成

- **真实 OpenCV 安装**：尚未在用户 Intel Mac 的 Python 3.13 WorkBuddy venv 上实际安装并运行；setup 脚本与 CI 交接测试通过不等于用户主机检测成功。
- **知识场景动态生成**：新增 render_knowledge_scene.py，可按 knowledge-scene Schema 将 JSON 转成 GSAP composition HTML，并在本机发现到 GSAP 时把本地脚本一起打包；该生成器已纳入包自检。
- **知识动画真实渲染**：默认将生成的 HTML + assets 交给 erduo 主引擎按其当前支持流程处理，并核验真实 MP4/PNG 产物；若不支持该 HTML，必须停止并请求用户明确批准 HyperFrames 降级。Vibe-Knowledge 仅提供按需视觉资产。两条真实宿主渲染路径仍未在用户 Intel Mac / 豆包端验收。
- **外部 Skill 宿主闭环**：报告器与调用记录规则已实现；erduo 独立 Director / Creator / Reviewer、Wallstreet 逐镜调度、Vibe-Knowledge 真实资产生成、video-use helper 在豆包桌面端的实际调用仍需核验；不得伪称已调用。
- **字幕动效实机验收**：代码已迁入并通过 Ubuntu + FFmpeg/libass 的六态合成回归，render-report 会记录样式与 cue 数；仍需在用户 Intel Mac 的 FFmpeg/libass 环境确认字体回退、中文字形和最终视觉效果。
- **真实端到端回归**：尚未用用户提供的 Intel Mac / 豆包环境，对 40–50 秒真实素材完成 Stage A → Stage B → 六态合成 → 原声/字幕 → 最终 QC。
- 本分支已配置 GitHub Actions 自动构建并上传豆包安装 ZIP；待当前提交的工作流成功后即可下载。尚未创建正式 Release，也未合并 main。

## 最终验收标准

必须在用户指定的单一宿主软件内，使用真实 9:16 HEVC 口播素材完成：

1. 原片只读备份；Stage A 输出 clean A-roll、EDL、SRT、逐字稿。
2. 人物检测结果真实可用；失败时 overlay / split 自动 fail-closed。
3. erduo / Wallstreet / Vibe / video-use 按职责真实调用并写入 skill-integration-report.json。
4. 六种画面状态至少在适用镜头中真实落画；知识动画和 B-roll 必须是实际媒体资产，不得只交 JSON 或 HTML。
5. 最终视频只回贴一次原声，字幕与画面时间轴一致。
6. qc_gate 通过，关键帧联系表经视觉复核，交付 MP4、SRT、EDL、镜头计划、资产来源、集成报告和 QC JSON。

当前版本 6.0.0-dev.10 作为豆包宿主验收候选包，不替换原生产版本；宿主实测通过后再决定正式发布与是否合并 main。
