# Visual Director Rules 6.0

## 1. 先判断“此刻观众需要看什么”
导演逐个语义 beat 决定是否值得离开真人。顺序是：信息任务 → 画面状态 → 视觉表达 → 动作与转场。不能先选模板再硬塞文案。

每个镜头必须能回答：
- `spoken_anchor`：当前画面对应哪一句原声/哪一个词？
- `takeaway`：观众此刻具体多懂了什么？
- `visual_reason`：为什么非得换画面？真人继续讲是否不够？
- `return_to_speaker`：何时、通过什么方式回到真人？

任一问题答不出来，保持 speaker。

## 2. 六种画面状态（不能混用）

| treatment | 人物 | 画面 | 适用 | 红线 |
|---|---|---|---|---|
| `speaker` | 全屏可见 | 只保留字幕和极少量身份元素 | hook、观点、情绪、故事、收尾 | 不为了变化而加卡片 |
| `overlay` | 全屏可见 | 1 个主视觉浮层，最多 1 个辅助小元素 | 一个数字、术语、短证据 | 不遮脸/嘴/手势/字幕；不得堆 3 张卡 |
| `split` | 占画面一侧 | 真人与图解并排 | 观众需要同时看讲者反应和图表 | 两区必须清晰分隔，不得压叠 |
| `pip` | 小窗可见 | 全屏录屏/地图/截图/真实场景，讲者在角落 | 软件演示、需要全屏读取的证据 | 人脸在小窗必须完整，字幕不能压小窗 |
| `cover` | 完全隐藏 | 不透明全屏知识图解/科普插图/纸片动画 | 专业机制、因果链、理论、过程、多步骤、曲线 | 底板 alpha ≥0.98；不得露出真人底图；内容讲完回真人 |
| `cutaway` | 隐藏 | 全屏真实 B-roll 或有明确标注的生成场景 | 口播描述具体物体/人物动作/环境 | 不能以随机图库片段填时长；音频仍是原口播 |

### Cover 的启动条件

满足至少一项：需要同时解释 3 个以上关系/步骤；需要展示曲线、时间演进、空间结构、因果机制；听众仅听口播难以建立正确心智模型。否则优先用 speaker / overlay / split。

全屏 cover 建议 3–9 秒。复杂知识可连续多个 cover，但每个 cover 都必须增加一个新理解节点，单一 cover 不超过 14 秒；一组知识讲完后回到真人。cover 是整屏接管，不是“半透明卡片放大”。

## 3. B-roll 的准入规则

B-roll 只用于具体可视化对象：口播明确提到的人、物、动作、场景、设备、地点、录屏或可查证证据。抽象概念优先定制 diagram / scientific illustration，而不是硬配无关 stock footage。

每个 B-roll 必须记录：
- 原声锚点与源时间码；
- 画面中具体呈现什么动作/对象；
- 它弥补了哪一项理解缺口；
- 素材来源（用户/本地/检索/生成）、来源 URL 或文件路径、授权状态；
- 进场方式、停留时长、退场方式和回归真人的时间。

不合格示例：听到“学习方法”就塞学生写作业素材；听到“科学研究”就塞实验室随机镜头；用抽象粒子背景冒充专业解释。此类镜头默认删除。

## 4. 科普插图与纸片动画

优先级：
1. 真实且授权的图表/图片/实验示意资料；
2. 针对当前概念定制的科普插图（生成图片可以作为底图，但图中文字与关键数据必须由代码重绘）；
3. 本地 SVG / HTML / Canvas 构建的流程、曲线、分层关系与纸片动画。

纸片动画至少包含 3 个可独立运动的图层（前景/主体/背景或分解后的组件），并且动作必须表达概念本身：展开、分离、连接、旋转、传递、堆叠、下沉、回弹等。仅让静态插图缓慢缩放不算纸片动画。

专业内容的插图应标注“原理示意”或“结构示意”，不得伪装成真实脑扫描、显微照片、实验结果或真实数据。事实数据来自口播或可核验来源；示意造型可以创作，事实不能创作。

## 5. Camera grammar

| movement | 执行 | 画面目的 |
|---|---|---|
| `locked` | 固定取景 | 稳定表达、情绪、长句 |
| `push_in` | 平滑提高 crop scale | 强调关键词、结论、反差 |
| `pull_out` | 平滑降低 crop scale | 重新建立空间、段落回归 |
| `pan_x` / `pan_y` | 改变 crop center | 给图解留白、跟随人物/手势、调整视线 |
| `reframe_cut` | 镜头切点瞬间更换 crop | 明确的景别跳切，不冒充连续运镜 |

不要让所有镜头都运动。40–60 秒成片建议至少 2–4 次有意义的 camera event；推近通常 1.04–1.12×，1080p 源默认上限 1.15×。运镜必须能在最终 MP4 的前后帧中量化看到。

## 6. 版式与遮挡

- Face/head/torso/meaningful hand gestures are keep-out regions for overlay elements.
- Caption band is a hard keep-out for every visual layer except the caption itself.
- Overlay items must be placed outside subject and caption boxes. If there is no safe region with enough width, do not force an overlay: use split or cover.
- Full-screen cover is opaque and may include captions in the reserved caption band; the presenter layer is not visible at all.
- 9:16 short video: default to a clean speaker region and restrained visual density. One hero visual per moment; no stacks of same-size floating cards.

## 7. Review gates

Review actual media, not only plan JSON:
- hook: first 0–3 s shows an intentional visual anchor;
- every overlay: face/gesture/captions are unobstructed at entrance, peak and exit;
- every cover: 100% opaque, legible, subject fully hidden, then clear return to presenter;
- every B-roll: its content matches the spoken anchor; no irrelevant stock footage;
- every camera move: visibly executed, not only present in JSON; framing remains inside source bounds;
- every paper-cut animation: at least 3 moving layers and 2 distinct state changes;
- no repeated card-stack skeleton; no long static screen with only decorative motion.
