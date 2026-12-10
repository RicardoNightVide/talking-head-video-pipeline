# v4.3.1 Stage B 实际执行证据复盘（2026-12-10）

本文件基于用户提供的 `skill-integration-report.json`、`director-plan.json`、`camera-execution-plan.json`、`hd_render.log`、`阶段B验收报告.md` 与 `打包清单.md`。只记录本轮文件能证明的事实，不推断未提供的 composition 源码或最终视频画面。

## 1. 实际模块状态

| 模块 | 本轮证据 | 正确状态 |
|---|---|---|
| Erduo | `invoked=false`；宿主没有隔离 Director / fresh Creator / Reviewer 上下文 | PARTIAL；原生闭环未启动 |
| Wallstreet | `invoked=read_only`；仅读取镜头规则 | AVAILABLE_READ_ONLY；不是完整导演执行 |
| Vibe-Knowledge | `invoked=basic_tier`；基础 SVG/DOM；增强档 Renoise 未连接 | PARTIAL；无生图资产 |
| video-use pack_transcripts | `ran=false`；复用 Stage A Whisper | SKIPPED；不是工具调用成功 |
| video-use timeline_view | `blocked=true`；venv 缺 Pillow | BLOCKED |
| camera_execution.py | dry-run `plan_ready`，`rendered=false` | 计划有效但没有渲染 |
| HyperFrames | 六段真实渲染、拼接、贴回音轨、QC | INVOKED / OUTPUT_VERIFIED（依据日志摘要） |

本轮 HyperFrames 成片技术 QC 通过，不代表 Erduo、Wallstreet、Vibe 增强档或 camera_execution 已经执行。

## 2. 镜头执行断点

`camera-execution-plan.json` 计划 S02 1.00→1.10 push-in、S06 1.08→1.00 pull-out；但日志明确写明未执行 `camera_execution.py --render`，没有 `camera_shots/*.mp4` 或 `camera-execution-report.json`。因此这两项数字镜头运动只能标记为 PLANNED / NOT_RENDERED，不能标记为 EXECUTED。

最终画面使用 HyperFrames + GSAP + DOM/SVG。GSAP 元素动画（如卡片、曲线、节点点亮）与视频底画面的数字裁切运动是不同能力。除非 composition 源码、渲染 trace 或逐镜抽帧能证明，否则不得把 camera plan 的运动字段当作成片中已发生的镜头运动。

## 3. 视觉结构风险

导演计划把 S03/S04/S05 连续设计为全屏图解，覆盖 11.460–28.800 秒，共 17.34 秒，约占 35.733 秒成片的 48.5%。三个段落分别为双卡、遗忘曲线、三节点递进链。此结构在逻辑上能解释知识，但连续全屏信息图解容易产生演示文稿感。

后续导演应在语义允许时混合：主持人原画、主持人局部叠加、真实/授权 B-roll、动态图形、截图/实物特写、全屏图解。不要为追求多样性而添加无关素材；也不要把“节点依次点亮”当作完整的视觉导演方案。

## 4. 技术边界与缺失证据

- 六个分段媒体时长相加为 35.800 秒，而最终成片被裁到 35.733 秒；最终帧数为 1072。分段帧数记录合计 1074。需在后续版本统一帧边界计算，避免逐段取整造成累计差异，并检查末尾内容是否被裁掉。
- `hd_render.log` 说明 HyperFrames 原始逐帧 trace 未落盘，因此无法从该日志重建每个动画实际发生的时间与持续帧。
- 本次交付压缩包只有六份 JSON/Markdown/日志文件，不含 MP4、六个 composition HTML、渲染逐镜抽帧或原始 trace。因此不能对实际视觉质量、动画流畅度、镜头运动是否可见作最终画面验收。
- 日志中的环境为 macOS 15.8.3 / x86_64 / Intel i9-8950HK / 32GB、Node 22.23.2、HyperFrames 0.7.104。此环境信息可用于当前测试，但不应写成所有用户机器的通用保证。

## 5. v4.4 必须落实的执行门禁

1. `plan_ready` ≠ `rendered`；dry-run 只能证明参数/命令可编译。
2. 每个模块状态拆分为 DISCOVERED、AVAILABLE、INVOKED、OUTPUT_VERIFIED、VISUAL_VERIFIED、SKIPPED、BLOCKED、PARTIAL。
3. camera plan 中非 locked 的动作，必须有真实执行路径与输出证据；若走 HyperFrames composition，必须把 camera transform 显式映射到 composition 的视频底画面，并对渲染结果抽帧验证；否则写 NOT_RENDERED。
4. 若 camera_execution 独立渲染与 HyperFrames composition 尚无合成接口，不得为了“调用成功”而生成与最终视频无关的 camera_shots；应先实现/验证输入输出接口。
5. Erduo 独立上下文不可用时，不得把 Wallstreet 只读和 Vibe 基础图形包装成“完整专业 Skill 协作”。只能交付已批准的 fallback，并清楚说明视觉质量边界。
6. video-use pack helper 若只是复用转写，仍可运行本地 pack helper；不能把“沿用 Stage A 结果”记作 helper 已调用。timeline helper 失败要记录实际异常，并可选安装 Pillow 或采用不依赖 Pillow 的替代预览方式。
7. 技术 QC 与视觉 QC 分开。视觉 QC 必须基于最终视频、逐镜关键帧/联系表和实际动画抽查，不能只看 JSON 或 lint。
8. 输出 `render-evidence.json`，记录实际执行命令、退出码、渲染文件、帧数、时长、抽帧路径和被最终合成引用的镜头素材。

## 6. 本轮结论

本轮 Stage B 属于 **HyperFrames fallback 成功、技术 QC 通过、专业创作闭环未完成、camera_execution 未渲染、视觉质量未被交付包独立验证**。不应简单标记为“阶段 B 全链路通过”。
