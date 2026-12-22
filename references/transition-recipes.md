# 镜头调度与视觉资产实现配方 v4.2

本文是实现契约，不代表仓库已内置第二套渲染器。镜头导演由 Wallstreet 输出，B-roll 创作与审美返修由 erduo 主引擎执行，Vibe-Knowledge 提供按需生成的视觉资产。HyperFrames + GSAP 仅是经用户同意后的降级渲染路径。

## Wallstreet 镜头调度字段（必须落地）

| 字段 | 可选值 | 画面要求 |
|---|---|---|
| framing | wide / medium / close / detail / graphic | 每段明确观众先看哪里 |
| camera_move | locked / push_in / pull_out / pan / tilt / orbit / parallax / push_through | 运动必须有落点，禁止无目的漂移 |
| host_state | full / floating_evidence / pip / window / absent | 主持人作为叙事地面；证据段结束明确回归 |
| transition_mechanism | carry / match_cut / evidence_enter / evidence_exit / frame_fill / host_return / hard_cut | 先确定承接对象，再选择切换方式 |
| continuity_anchor | 具体人物、数字、物件、截图或标题 | 相邻镜头接得住；首镜可为 none |
| shot_purpose | 观众多懂了什么、视线落点 | 不能只写“更有动感” |

## Vibe-Knowledge 视觉资产路由

| 镜头需求 | 首选方式 | 不应做 |
|---|---|---|
| 真实证据、官方页面、人物或产品 | 授权真实素材 | 用 AI 图冒充事实 |
| 抽象知识机制、复杂概念、写实环境、关键记忆点 | Vibe-Knowledge 图片/分层资产生成 | 只用通用 SVG 方框替代有主体的视觉表达 |
| 简单流程、数字、可读关系 | erduo 原生图形或原生组件 | 为了“调用生图”而强制生成 |
| 主持人表达、情绪、结论 | 保留原片 | 不必要地遮挡或替换人物 |

生图资产需写入 `vibe-assets.json`，并且真实存在、被对应镜头源码引用。付费生图必须先报价并取得用户明确同意。

## 原有技术动效（仅在当前渲染路径支持时使用）

| key | 视觉动作 | 实现边界 | 失败降级 |
|---|---|---|---|
| match_cut | 同一物件/数字/色块在切点前后延续 | 相邻镜头首尾构图匹配 | 同色硬切 |
| push | 卡片/截图由小推满 | 单镜头内实现 | 直接全屏切换 |
| zoom | 主持人局部推近/拉远 | 单镜头缩放 | 轻量 punch-in |
| blur | 前景元素模糊退为背景 | 单镜内部实现 | 淡切 |
| card | 证据卡展开/收起 | 当前引擎支持的时间轴 | 静态证据卡 |
| whip | 方向性运动模糊 | 需实际样片验证，避免过度晕动 | 快速硬切 |
| parallax | 前/中/背景层差速移动 | 必须有真实分层素材；单张图不称真实 3D | Ken Burns 平移 |
| cover | 不透明全屏图解接管画面 | 必须覆盖主持人原画 | 回到 speaker |

不得把上述配方当成“已调用 Vibe-Knowledge”。Vibe 调用证据是实际生成资产文件、资产清单和最终镜头引用；Wallstreet 调用证据是逐镜 camera_direction 字段与画面中的可见调度。
