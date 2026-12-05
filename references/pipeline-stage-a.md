# 阶段 A · 两步剪辑流水线

目标：把口播原片剪成"干净版"——只去长空白与确认的口误/重复，保留一切拿不准的内容。全程连贯跑完，不打断用户。

**前置：先跑 Step 0 环境自检（`check_env.py --json`）。`blocked` 时按 `environment.md` 修复后再开工；以下命令一律用 `commands` 里的绝对路径调用工具，不依赖 PATH。转写固定用 `scripts/transcribe_local.py`（内置 PyAV 兼容补丁，输出 words JSON 契约），不要临时重写。**

## 第 0 步 · 预处理探测

1. `ffprobe` 读取源片：时长、分辨率、帧率、编码、音轨
2. DJI 等设备素材常带多余数据流与缩略图流：先剥离再喂给剪辑工具，避免编码器踩坑
3. 记录基线规格，成片必须保持一致（分辨率/帧率/双声道）

## 第 1 步 · auto-editor 粗剪（只切长空白）

**定参流程（不要直接用默认参数）：**

1. 先做静音分布探测，列出所有静音段与时长
2. 默认参数会把 0.07s（2 帧）微停顿也切掉，产生碎片切口、破坏呼吸感——**禁止默认行为**
3. 经验甜点值：`--margin 0.5s`（短素材 0.6s 亦可）。效果：只切片头/片尾空白与 ≥1s 的长停顿，完整保留 0.4–0.9s 自然换气
4. 验证方式：跑一版后检查切口数量与位置，确认无碎片切口

**执行（`<...>` 全部替换为 Step 0 `commands` 里的绝对路径，不要写裸命令名）：**

```bash
<commands.auto_editor> input.mp4 -o roughcut.mp4 --margin 0.5s --no-open
# --no-open 必带：否则 auto-editor 会尝试用系统播放器打开成片，非交互环境会卡住/报错
# 不启用任何调速/加速
```

实测基线：10.49s（3.5s 人声 + 2.5s 静音 + 4.5s 人声）→ 8.23s，只切长空白、保留呼吸。

**复核：** 成片无任何 ≥1s 静音；首秒即有声音；时长缩短量与切掉的长空白吻合。

### 第 1.5 步 · 粗剪保守性校验（必做，v3.2 新增）

**auto-editor 的默认音量阈值对偏轻口播原片会误切轻声字。** 实测：原片 -31.8 LUFS 时，70.04s → 49.72s（切掉 20.32s，远超 silencedetect -35dB 判定的 ≥1s 静音总量约 12.3s），逐字比对发现误删 `假学习→假学`、`讲给你听→讲给你`、`再往下滑一下`、`在我们有点慢了`。多切的 8s 里混进了真实语音。

**做法（一条命令，别省）：**

1. 用 `scripts/transcribe_local.py` 分别转写**原片**与粗剪版
2. 用 `difflib.SequenceMatcher` 逐字比对，列出所有 delete / replace
3. 逐条判定：
   - 片头场记口令、自我纠正前奏 → 可接受删除，但要在交付报告里列明、可恢复
   - **任何实义内容丢字（哪怕 1 个字）→ 判定粗剪不可用**，改用下面的保守 EDL 流程
4. 同时记下原片响度（`ebur128`）。`I < -25 LUFS` 属高风险素材，务必做这一步

### 第 1.6 步 · 保守 EDL 备选流程（丢字时启用，v3.2 新增）

不依赖 auto-editor 的判定，只切「实测真静音」与「确认的重复句」：

1. **静音分布**：`silencedetect=noise=-35dB:d=0.3`，再用 `-45dB` 复扫交叉验证（-35dB 与 -45dB 一致的长段才是真停顿；原片偏轻时 -35dB 会把轻声字判成静音）
2. **分句边界**：`scripts/probe_segments.py`（VAD 分段转写）——**绝不能用 words JSON 的词级时间戳定切点**：含长静音时 Whisper 把整段当成一个 segment 并按字符比例拉伸时间戳，实测 12 词跨 8 秒
3. **构造保留段**：只删片头/片尾空白、≥1s 长停顿的中间部分、确认的重复句；**所有 0.2–0.9s 自然换气 100% 保留**；切点一律落在静音段内，前后各留约 0.2s
4. **渲染**（参考实现 `scripts/render_edl_template.py`）：
   - ⚠️ **`-ss` 必须放在 `-i` 之前**。实测放 `-i` 之后时本机 ffmpeg 把 `-t` 解释成「停止于输入时间戳」而非「输出时长」，实际只取到 `dur-start` 秒、余下用静音填充，成片后半段音频整段丢失；而 ffprobe 的流时长与包数看起来完全正常，**只有重新转写才能发现**
   - 每段 `-af "afade=t=in:st=0:d=0.03,afade=t=out:st=<dur-0.03>:d=0.03"` 防爆音
   - 统一编码参数后 `concat` demuxer `-c copy` 无损拼接
   - 两遍线性 `loudnorm`（pass1 `print_format=json` 取 measured → pass2 `linear=true` 回填），视频 `-c:v copy` 保持画面不再转码
5. **必须重新转写复核**：`spacing=0` 属正常（响度归一化抬升底噪，Whisper 切不出静音间隔），用逐字比对确认 0 丢字；再查黑段 / 长静音 / 峰值

## 第 2 步 · 本地转写精修（去口误/重复句）

**转写（确定性命令，不要临时改写脚本）：**

```bash
mkdir -p <project>/edit/transcripts
<commands.transcribe_python> <skill_dir>/scripts/transcribe_local.py \
    roughcut.mp4 --output <project>/edit/transcripts/roughcut.json --language zh \
    --model-dir <commands.whisper_model>
```

- 用本地 faster-whisper `large-v3-turbo`（中文准确率远高于 small；small 的错字会导致误删判断，禁止用 small 做精修依据）
- `commands.whisper_model` 是**绝对目录路径**（如 `.../models/large-v3-turbo`），必须用 `--model-dir` 传；不要塞进 `--model`
- 输出 `words` JSON 内含 `word` / `spacing` 两类条目（字段为 `type/text/start/end`）；通过结构检查后，可由 `video-use/helpers/pack_transcripts.py` 按 ≥0.5s 静音断句，生成 `takes_packed.md` 供语义阅读。该 helper 只负责转写打包，不接管剪辑决策和渲染。
- ⚠️ 不能用系统 `python3` 跑：脚本依赖 venv 里的 `faster_whisper` / `ctranslate2` / `av`

**核查（保守原则）：**
- 客观扫描 ≥6 字连续重复句——重复句即使有 ASR 错字也能被检出
- 逐段通读转写文本，区分三类：
  1. 明确说了两遍的重说句 → 删第一遍，保留完整重说版
  2. 明确口误 → 删
  3. 读着别扭但可能是 ASR 同音误差（如"晚拖→晚托"）→ **保留不动**
- 精确定位删减段边界：⚠️ **不要用 words JSON 的词级时间戳**——含 ≥1s 长静音时 Whisper 会把整段当一个 segment 并按字符比例拉伸（实测 12 词跨 8 秒），用它定切点必然切错。改用 `scripts/probe_segments.py` 的 VAD 分句边界，切点落在静音段内

**EDL 渲染：**
- 切点全部放在静音里，保留约 0.4s 呼吸
- 每段切点带 30ms 音频淡入淡出防爆音
- 分段精确重编码 + 无损拼接
- 响度归一化到 **-14 LUFS**，峰值 ≤ -0.9dBFS（原片口播常见 -30dB 以上偏轻，需正常提升；先确认底噪水平避免放大噪声）

**成片复核（必做）：**
1. 对成片重新转写：确认删减正确、无丢字、全稿连贯
2. 黑段扫描：无黑屏段
3. 静音扫描：无 ≥0.8s 静音
4. 峰值确认：未削波

## 第 3 步 · SRT / 逐字稿导出

**关键：必须对最终成片重新转写**（不是粗剪版），时间码才与画面严格对齐。

**三个交付文件：**

| 文件 | 内容 |
|---|---|
| `<成片名>.srt` | 标准 SRT：UTF-8 无 BOM、时间码逗号毫秒（`00:00:02,500`）、块间空行 |
| `<成片名>_逐字稿.txt` | 按语义分段、带标点的完整文字稿 |
| `<成片名>_带时间码.md` | 逐条时间码表 + 连续正文 + 同音字校对表 + 待确认清单 |

**断句规则：**
- 断点必须落在逗号/句号处，不得把词切开（如"扶一把"）
- 成片做过响度归一化后底噪抬升，Whisper 切不出静音间隔（`spacing=0`）→ **必然**走退化方案：用带标点校对稿做**字符级对齐**，把每个字映射回词级时间戳（每个 word 的字符线性均分到 `[start,end]`）。参考实现 `scripts/build_srt_template.py`，实测 180/180 字映射、0 未映射

**文字修正规则：**
- 只做**等长同音字修正**（逐字映射回词级时间戳的前提），如 晚拖→晚托、学习地→学习力
- 每处修正列入 md 的校对表
- 语义存疑处原样保留，列入"待确认清单"建议用户对照原片听一遍

**SRT 校验（必做）：** 0 重叠、0 越界、最短字幕 ≥1s、ffprobe 能完整读出、ffmpeg 可解析。

## video-use 辅助（可选但推荐）

本地转写完成后，如已安装 video-use 且 helper 通过输入结构检查，运行 `<video-use_skill_dir>/helpers/pack_transcripts.py --edit-dir <项目>/edit` 生成短语级阅读稿（该目录下必须已有 `transcripts/*.json`）；在歧义切点或审片时按需运行 `helpers/timeline_view.py` 生成 filmstrip/waveform。**不要运行 video-use 的 Scribe 转写、render.py 或 grade.py 来替代本阶段流程。**

## 交付清单

- 干净版成片 mp4（H.264 + AAC 48kHz 立体声）
- `.srt` / `_逐字稿.txt` / `_带时间码.md`
- 向用户报告：切掉了什么（位置+时长）、保留了什么、待确认清单
