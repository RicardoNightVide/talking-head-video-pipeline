# 可选升级：外部工具扩展方案

默认配置（faster-whisper large-v3-turbo）已验证可用。以下升级针对真实痛点，按收益排序。**装升级工具前先跑一次默认流程，确认瓶颈真实存在再装。**

## 升级 1（推荐优先）：FunASR / Paraformer-zh —— 替换转写引擎

来源：阿里达摩院开源（GitHub 21k+ star，国内 pip 下载量最大的 ASR 工具包），MIT/Apache 协议可商用。

**解决的真实痛点：**

| 现有痛点 | Paraformer 方案 |
|---|---|
| Whisper 中文同音字错误多（晚拖→晚托），每条片要人工列校对表 | 中文 CER 显著更优（Paraformer-Large 平均 4.56%），错字少一大截 |
| **热词**无法定制 | **SeACo 热词表**：把"晚托、扫码体验、机构名"等业务词加入热词，从源头消灭同音错字 |
| 响度归一化后 Whisper 切不出静音，断句退化，需字符级对齐 workaround | **原生字级时间戳**（每字直接返回起止毫秒），断句不再依赖静音检测 |
| 标点需人工校对稿补 | **内置标点恢复**（CT-Punc） |
| 无说话人分离 | **内置 CAM++ 说话人分离**（多人口播/访谈可用） |
| 模型需经 hf-mirror 串行下载 | 模型权重走 ModelScope，国内网络直连友好 |

速度：CPU 可实时运行（220M 参数），比 large-v3-turbo 更小更快。

**安装：**

```bash
pip install torch torchaudio
pip install funasr
# 模型权重首次运行时自动下载（ModelScope 源）
```

**最小验证：**

```python
from funasr import AutoModel
model = AutoModel(model="paraformer-zh", vad_model="fsmn-vad",
                  punc_model="punc_ct-transformer_zh-cn-common-vocab272727-pytorch")
res = model.generate(input="video.mp4")
# res[0]["text"] 带标点文本
# res[0]["timestamp"] 字级时间戳 [[start_ms,end_ms],...]，与 text 逐字对应
```

**集成契约（关键）：** 写一个转换脚本，把 Paraformer 输出映射为与现有转写完全相同的 `words` JSON 结构（`type`/`text`/`start`/`end` + `spacing` 断句条目），下游 SRT 导出与精修流程零改动。热词表存成固定文件（如 `hotwords.txt`，每行一个业务词），每次转写自动加载。

**切换策略：** 保留 faster-whisper 作为回退；新片先用 Paraformer，若某条转写质量异常再回退对比。

## 升级 2（可选）：FunClip —— 按文字内容选段剪辑

同属 FunASR 生态（modelscope/FunClip，MIT）。与 auto-editor 的分工：**auto-editor 按静音切，FunClip 按文字内容切**——从转写文本里选中一段话，直接裁出对应视频片段（带偏移量微调），还能删无人声段、接 LLM 做智能选段。

适用场景：以后若做"从长视频里抽出某几句话做成短视频"、"按文案反查素材片段"这类需求再装；当前两步剪辑流程用 auto-editor 已够，**暂不装**。

```bash
git clone https://github.com/modelscope/FunClip.git && cd FunClip
pip install -r requirements.txt   # 建议独立 Python 环境，funasr>=1.4.9
python funclip/launch.py          # Gradio 界面 :7860；命令行走 funclip/videoclipper.py --stage 1/2
```

## 升级 3（备选）：WhisperX —— 仅多说话人场景

faster-whisper 后端 + wav2vec2 强制对齐（词级时间戳漂移 <100ms）+ pyannote 说话人分离。适合英文或"谁说了什么"需求。但 pyannote 分离模型要 HuggingFace token 并在模型页同意条款（当前网络环境 hf 主站不通，有卡点），且单人口播用不到分离——**收益低于升级 1，暂不装**。词级时间戳需求已被 Paraformer 原生字级时间戳覆盖。

## 不建议引入的方向

- **ElevenLabs Scribe 等云转写**：当前链路已全本地化、零账号零成本，不要回退到云服务
- **云剪辑 API**：同上，且成片质量不可控
- **在未验证平台补装重型依赖**（如 HyperFrames 官方 skills 全量 + Chrome 下载）：先小样本验证渲染链路通不通，再决定是否值得花时间下载

## 升级执行原则

1. 任何新工具先在一条已剪过的旧片上做 A/B 对比（转写错字数、断句质量、耗时），有数据再切换
2. 新工具输出必须适配现有 `words` JSON 契约，不改动下游
3. 装完把结果记进工作记忆，避免未来会话重复试错
