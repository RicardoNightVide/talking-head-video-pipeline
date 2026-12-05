# 转场与动画组件配方 v4.0

本文件是导演与实现契约，不代表仓库已内置独立跨镜渲染器。每种配方先在现有 HyperFrames + GSAP 模板中实现并通过 lint/preflight，才可标记为可用。

| key | 视觉动作 | 实现边界 | 失败降级 |
|---|---|---|---|
| match_cut | 同一物件/数字/色块在切点前后延续 | 独立渲染段用首尾构图匹配 | 同色硬切 |
| push | 卡片/截图由小推满 | 单 composition 内实现 | 直接全屏切换 |
| zoom | 主持人局部推近/拉远 | 单镜头缩放 | 轻量 punch-in |
| blur | 前镜元素模糊退为背景 | 单镜内部实现；跨镜只做构图衔接 | 淡切 |
| card | 证据卡展开/收起 | GSAP时间轴 | 静态证据卡 |
| whip | 方向性运动模糊 | 需模板实测，避免过度晕动 | 快速硬切 |
| parallax | 前/中/背景层差速移动 | SVG/PNG分层；不得把单张图称为真实3D | Ken Burns平移 |
| cover | 不透明全屏图解接管画面 | 必须覆盖主持人原画 | 回到speaker |

vibe-knowledge式组件类型：layers（分层视差）、plate（图片推拉）、keyword/counter（关键词与计数）、bars/ring（数据条/环形图）、chapter/seriesCard（章节卡）、trail/spread（路径/展开）、choice（选择对比）、focus/marker（聚焦标注）、lowerThird/srcChip/capNews（信息条/来源标签/新闻卡）、diagram/flow（因果链/流程/脑科学机制图）。用原生SVG、CSS、GSAP按内容调用，不引入第二渲染器，不复制第三方代码或素材。所有组件满足字号、安全区、可读性、离线字体和reduced-motion降级。

动效参考：元素入场0.2–0.35秒；焦点转移0.5–1秒。重点数字在对应口播锚点出现；结构底图可提前少量建立但不可泄露悬念答案。同一硬切/推满/甩镜不连续重复；复杂图解先给结构再逐层揭示。
