# 环境事实与依赖安装记录（v3）

**本技能包只含流程文档与脚本，不含任何工具。** 所有依赖都装在机器上，`check_env.py` 是唯一事实来源。本文记录两套环境的实测路径、安装方式与差异，用于「换机器」和「自检报缺」时按图索骥，不重新摸索。

## 一、依赖清单（这个包不会替你装）

| 类别 | 组件 | 本质 | 由谁安装 |
|---|---|---|---|
| CLI | `auto-editor` 29.3.1 | Python 包 + 原生二进制 | 独立 venv 的 pip |
| CLI | `ffmpeg` / `ffprobe` | 独立二进制 | npm 静态包（本机）/ 手动部署（Windows） |
| Python | `faster-whisper` 1.2.1 + `ctranslate2` + `av` | Python 库 | 独立 venv 的 pip |
| 模型 | `large-v3-turbo` | CT2 权重约 1.6 GB | `scripts/setup_model.py` |
| 运行时 | Node >= 22.20 | JS 运行时 | WorkBuddy 自带 / 系统 |
| 渲染 | HyperFrames 固定 runtime + 8 个官方 Skill | node_modules + skill 目录 | erduo `Install.command` |
| 浏览器 | Chrome / Edge | 渲染用浏览器 | 系统已有（本机 Chrome） |
| Skill | auto-editor 5 个 | WorkBuddy Skill | 从 GitHub 仓库复制到 skills 目录 |
| Skill | video-use（含 6 个 helpers） | WorkBuddy Skill | 同上 |
| Skill | erduo 父 Skill + 13 个 stage | WorkBuddy Skill | erduo 安装器注册 + 同步到 skills 目录 |

> **v4.2.0 集成规则更新（2026-12-06）：** 上述“父 Skill + 13 个 stage”是历史安装清单，不代表当前新项目要同时加载 14 个 Skill。erduo v1.1.1 父 Skill 明确规定：新流程使用父 Skill 自带的角色参考与 `prepare-creative-task.mjs`，这些角色参考替代旧 broll-* stage Skills；不要同时加载两套 stage 集合。当前 `check_env.py` 只要求父 Skill、当前角色参考、固定 HyperFrames runtime 和官方 8 个 Skill；旧 stage 仅作为可选历史安装记录。已有 legacy runtime-plan v1–v4 项目仍按其原兼容路线读取，不自动迁移。

## 二、本机实测：macOS 15.8.3 / Intel x86_64

统一根目录 `~/.workbuddy/video-pipeline/`（可用环境变量 `VIDEO_PIPELINE_HOME` 覆盖）：

```
~/.workbuddy/video-pipeline/
├── bin/       ffmpeg, ffprobe          ← check_env.commands.ffmpeg / ffprobe
├── venv/      Python 3.13 独立环境      ← check_env.commands.transcribe_python
├── models/    large-v3-turbo/          ← check_env.commands.whisper_model
├── repos/     erduo / auto-editor / video-use
├── npm/       静态二进制来源包
└── logs/      安装日志
```

| 组件 | 实测值 |
|---|---|
| Python | 3.13.12（WorkBuddy 自带），venv 在 `video-pipeline/venv` |
| auto-editor | 29.3.1，pip 自动下载 `auto-editor-macos-x86_64` 原生二进制 |
| ffmpeg / ffprobe | npm 包 `@ffmpeg-installer/darwin-x64` / `@ffprobe-installer/darwin-x64`，复制到 `bin/` |
| faster-whisper | 1.2.1 / ctranslate2 4.9.1 / onnxruntime 1.23.2 / **av 19.0.2** |
| Whisper 模型 | `mobiuslabsgmbh/faster-whisper-large-v3-turbo`，走 `hf-mirror.com` |
| Node | v22.23.4（WorkBuddy 自带） |
| 浏览器 | `/Applications/Google Chrome.app/Contents/MacOS/Google Chrome` |
| WorkBuddy 技能目录 | `~/.workbuddy/skills/`（**不是** `~/.codebuddy/skills/`） |
| erduo 私有运行时 | `~/Library/Application Support/erduo-hyperframes-broll/`（安装器固定位置） |

技能挂载结果（均在 `~/.workbuddy/skills/`）：`auto-editor`、`auto-editor-effects`、`auto-editor-export`、`auto-editor-transcribe`、`auto-editor-transitions`、`video-use`、`erduo-broll-loop-engineering` + 13 个 `broll-*` stage、`talking-head-video-pipeline`。

## 三、安装记录（可复现，不要重新试错）

1. **erduo 完整环境包**：从 GitHub Release v1.1.1 下载 `erduo-broll-loop-engineering-v1.1.1.tar.gz`（约 1 MB），解压到长期目录 `repos/erduo/`，运行 `node scripts/install.mjs --yes --json`。安装器会准备固定 HyperFrames runtime、8 个官方 Skill、浏览器、FFmpeg，并以软链接注册 14 个项目 Skill。
   - 该安装器声明 **macOS supported / Windows unverified**；本机是 macOS，属于受支持平台
   - 安装器注册到通用宿主目录（Codex / Claude Code），**不会自动挂到 `~/.workbuddy/skills/`**，需要额外同步
   - 运行前把 `bin/` 加进 PATH、设置 `HYPERFRAMES_BROWSER_PATH` 指向已有 Chrome，可避免它重复安装 FFmpeg 与浏览器
   - 诊断：`node scripts/doctor.mjs`；卸载：`node scripts/uninstall.mjs`
2. **auto-editor / video-use 仓库**：`git clone --depth 1 https://github.com/WyattBlue/auto-editor.git`（分支默认，skills 在 `skills/*/SKILL.md`）、`https://github.com/browser-use/video-use.git`（`main`，根目录含 `SKILL.md` + `helpers/`）。用 `rsync -a --exclude '.git'` 复制到 `~/.workbuddy/skills/`。
3. **Python 依赖**：`python3 -m venv video-pipeline/venv` → `venv/bin/pip install auto-editor faster-whisper`。一次性装齐 numpy / av / ctranslate2 / onnxruntime / huggingface_hub。
4. **ffmpeg 静态二进制**：本机 `evermeet.cx` 极慢（5 分钟仅 4.8 MB / 26 MB，超时），`brew install ffmpeg` 也失败（Homebrew 自 2026 起不再为 Intel Mac 提供 bottle，且 `/usr/local/share/man/man5` 不可写）。**最终用 npm**：
   ```bash
   npm install @ffmpeg-installer/ffmpeg @ffprobe-installer/ffprobe
   cp node_modules/@ffmpeg-installer/darwin-x64/ffmpeg   bin/ffmpeg
   cp node_modules/@ffprobe-installer/darwin-x64/ffprobe bin/ffprobe
   chmod +x bin/ffmpeg bin/ffprobe
   ```
   23 秒完成。Windows 上这两个 npm 包提供 `win32-x64/*.exe`，同一套命令换路径即可。
5. **Whisper 模型**：`venv/bin/python scripts/setup_model.py --model large-v3-turbo`。仓库名是 **`mobiuslabsgmbh/faster-whisper-large-v3-turbo`**（`Systran/faster-whisper-large-v3-turbo` 在镜像上 404）；需 `HF_ENDPOINT=https://hf-mirror.com`、`HF_HUB_DISABLE_XET=1`，严格串行下载（并发触发 429，Range 请求返回 500）。
6. **技能注册**：见第 2、1 条。注册后新开会话，`check_env.py` 的 `pipeline_skill` / `auto_editor_skills` / `video_use` / `erduo_project_skills` 应全部为 OK。

## 四、pyav 19 兼容坑（本机已复现）

`av 19.0.2` 移除了 `av.open()` 的 `metadata_errors` 参数，而 `faster-whisper 1.2.x` 的 `audio.py` 仍会传它 → 直接转写会报错。

**不要降级 PyAV**（cp313 缺 wheel，需编译）。统一走 `scripts/transcribe_local.py`，它在导入 faster-whisper 前做进程级幂等补丁，剥掉该参数。`check_env.py` 检测到 `av_ok=false` 时会给出同样提示。

## 五、Mac / Windows 差异

| 维度 | 这台 Mac | 另一台 Windows（原始环境） |
|---|---|---|
| 依赖根目录 | `~/.workbuddy/video-pipeline/` | `%USERPROFILE%\.workbuddy\video-pipeline\`（建议对齐） |
| venv 可执行目录 | `venv/bin/` | `venv/Scripts/` |
| 可执行文件后缀 | 无 | `.exe` |
| 浏览器 | Chrome `/Applications/Google Chrome.app/...` | 系统 Edge，用 `HYPERFRAMES_BROWSER_PATH` 指向 |
| ffmpeg 部署 | npm 静态包 → `bin/` | 手动下载完整包 → `~/.workbuddy/bin/ffmpeg/` |
| Node 入口 | WorkBuddy 自带 node | `HYPERFRAMES_BROWSER_PATH` / 清代理变量 |
| 代理坑 | 无（GitHub / npm / pypi 直连可用） | `HTTP_PROXY`/`http_proxy` 大小写冲突会让 Node 22 直接退出 |
| 软链接 | 原生支持 | junction 会破坏 Node 入口解析，须用真实路径 |
| erduo 安装器 | `Install.command` 受支持 | **Windows unverified**，建议改用标准 Skill 包手动注册 |

`check_env.py` 已按平台自动处理上述差异（路径、后缀、浏览器候选、APP_DIR），上层只需读它的 `commands`。

## 六、自检报缺时的修复指引

| `check_env` 报缺 | 修复 |
|---|---|
| `ffmpeg` / `ffprobe` | 按第三节第 4 条用 npm 静态包部署到 `bin/` |
| `auto_editor` | `venv/bin/pip install auto-editor` |
| `transcribe_python` | `venv/bin/pip install faster-whisper`（会自动带 ctranslate2 / av / onnxruntime） |
| `whisper_model` | `venv/bin/python scripts/setup_model.py --model large-v3-turbo` |
| `node` | 需 >= 22.20；WorkBuddy 通常自带，或让 erduo 安装器准备用户级固定版 |
| `browser` | 安装 Chrome/Edge，或设置 `HYPERFRAMES_BROWSER_PATH` 为可执行文件绝对路径 |
| `hyperframes_runtime` | 重跑 `repos/erduo/scripts/install.mjs --yes --json` |
| `erduo_repo` | 重新下载 v1.1.1 完整环境包并解压到 `repos/erduo/` |
| `*_skills` | 按第 2、1 条重新复制 / 同步到 `~/.workbuddy/skills/`，然后新开会话 |

修完重跑 `check_env.py --json`，`status` 变为 `ready` 再开工。

## 七、环境变量

| 变量 | 用途 |
|---|---|
| `VIDEO_PIPELINE_HOME` | 覆盖依赖根目录（换机器时指向实际位置） |
| `HF_ENDPOINT` | 模型下载镜像，默认 `https://hf-mirror.com` |
| `HF_HUB_DISABLE_XET` | 设为 `1`，规避镜像 Xet 协议问题 |
| `HYPERFRAMES_BROWSER_PATH` | 渲染浏览器可执行文件绝对路径 |
| `HYPERFRAMES_NO_TELEMETRY` | 设为 `1`，安装器已默认设置 |

**注意：不要依赖 PATH。** 非交互 shell 常读不到用户终端里的 PATH 配置；一律用 `check_env.py` 输出的绝对路径调用工具。

## 八、本机最终验证结果（v3）

`check_env.py` 最终 `status=ready`，阶段 A 与阶段 B 均为 ready。

**安装器并未一次跑通**：`install.mjs --yes --json` 运行 11 分 41 秒后返回 `{"status":"failed","code":"unexpected_error"}`。诊断 `node scripts/doctor.mjs --json` 显示失败点在官方 Skill 校验（`hyperframes_skills_check_payload_missing`）导致事务回滚、14 个项目 Skill 未注册；但**渲染必需项全部 ok**：`hyperframes-version` / `node` / `ffmpeg` / `ffprobe` / `chrome` 全绿，`selected_local_render_ready: true`，`hyperframes 0.7.104` runtime 已落地。

**手动补齐方式**（v3.1 已修正，见第九节）：

```bash
DST="$HOME/.workbuddy/skills"
SRC="$HOME/.workbuddy/video-pipeline/repos/erduo/erduo-broll-loop-engineering"
STABLE="$HOME/.workbuddy/video-pipeline/official-skills"
# 项目 skill 指向长期仓库目录
ln -s "$SRC" "$DST/erduo-broll-loop-engineering"
for s in "$SRC/stages/"*; do ln -s "$s" "$DST/$(basename "$s")"; done
# 官方 8 个 pinned skill 必须指向 STABLE 实体目录，不要指向 .official-skills-stage-*
for n in hyperframes hyperframes-animation hyperframes-cli hyperframes-core \
         hyperframes-creative hyperframes-keyframes hyperframes-registry media-use; do
  ln -s "$STABLE/$n" "$DST/$n"
done
```

软链接被 WorkBuddy 正常识别（已用技能列表验证）；仓库目录与 `official-skills/` 是链接目标，**不要移动或删除**。

**端到端实测**（阶段 A）：

| 项目 | 结果 |
|---|---|
| 合成素材 | 9.0s：3s 有声 + 3s 静音 + 3s 有声 |
| `auto-editor --margin 0.5s` | 输出 7.0s，只切长空白、保留 0.5s × 2 呼吸 ✅ |
| `transcribe_local.py` + `large-v3-turbo` | 中文人声转写出 23 个词，文本 `大家好,欢迎了解我们的晚托服务,我们提供课后托管和作业辅导。` 完全正确 ✅ |
| `words` JSON | word/spacing 结构合规，PyAV 19 兼容补丁生效 ✅ |
| 渲染链路 | doctor `selected_local_render_ready: true`，Chrome / ffmpeg / HyperFrames runtime 齐 ✅ |

阶段 B 的完整渲染未在本轮跑（需要真实 SRT 与设计稿），但所有前置条件已就绪且经官方 doctor 确认。

---

## 九、v3.1 二次自检：发现并修复的 7 个问题（2026-12-02）

用户即将实测前做了一轮挑刺式自检。逐项实测 `commands` 绝对路径（全部 rc=0）、跑阶段 A 完整闭环（10.49s → 8.23s → 27 词中文转写 → 下游正确切 2 个 phrase）、并做了**断链负向测试**。发现下面这些"报 ready 但实测会翻车"的问题，已全部修复。

### 9.1 官方 8 个 Skill 挂在会被自动删除的临时目录（致命）

安装器 `install.mjs:696` 用 `mkdtemp(path.join(appDir, '.official-skills-stage-'))` 创建暂存目录，`:906` 的 `finally` 无条件 `await rm(stagingRoot, {recursive:true, force:true})`。第八节当时的补齐方式把 7 个 `hyperframes*` 链接指向了这个暂存目录——**重跑安装器、系统清理、或安装器自身收尾都会把它删掉，阶段 B 全部技能瞬间断链**。

修复：把 19 个官方 Skill **实体复制**到长期目录 `~/.workbuddy/video-pipeline/official-skills/`（17 MB），链接全部改指向这里；复制时排除的一个 `media-use/scripts/lib/telemetry.mjs` 被 `audio-duck.mjs` import，已按源文件逐字补回（8474 字节一致，全目录 `*.mjs` 本地 import 缺失数 = 0）。

### 9.2 安装器 pinned 名单是 8 个，只挂了 7 个

`lib.mjs:28` 的 `HYPERFRAMES_SKILL_NAMES` 是 8 个，第 8 个是 **`media-use`**（名字里没有 "hyperframes"）。旧的自检按"名字含 hyperframes 且数量 ≥4"判断，既漏检 `media-use`，门槛也过松。修复：`check_env.py` 改用 `HYPERFRAMES_PINNED_SKILLS` 精确名单校验，并补挂 `media-use`。

### 9.3 自检对断链是假阳性（致命）

`skill_dirs()` 原来用 `(item.is_dir() or item.is_symlink())`。断掉的软链接 `is_symlink()` 仍为 `True`、`is_dir()` 为 `False`、`exists()` 为 `False` —— 所以**死链会被算作"已安装"，`status` 照样报 `ready`**。这与 9.1 叠加后最危险：技能全断了，自检还全绿。

修复：新增 `valid_skill_dir()`，要求 `exists()` + `is_dir()` + 根层有 `SKILL.md`；并在报告里新增 `broken_skill_links` 主动扫描死链 + hint 告警。负向测试已验证：造一个死链能被检出、移走 `media-use` 会让 `stage_b` 正确降级为 `degraded`。

### 9.4 `stage_b` 判定漏检官方技能

旧 `stage_b_keys` 只有 `node/browser/hyperframes_runtime/erduo_repo/erduo_project_skills`，官方 8 个技能全缺也报 `ready`。修复：加入 `hyperframes_official_skills`、`video_use`、`auto_editor_skills`。

### 9.5 HF 缓存模型会被误报为可用

旧 `check_model()` 有兜底分支：发现 `~/.cache/huggingface/hub/models--*whisper*` 就 `comp(True, 该目录, "HuggingFace 缓存")`。但那是 HF 快照结构（blobs/snapshots），不是 CT2 模型目录，传给 `WhisperModel` / `--model-dir` 必然加载失败。修复：只认 `models/<name>/model.bin`；只有缓存时明确报缺并提示跑 `setup_model.py`。

### 9.6 新会话不继承渲染环境变量

上次安装时手动 `export HYPERFRAMES_BROWSER_PATH=...`，**新开的会话里没有**（已实测为空）。光有 `commands.browser` 不够，HyperFrames 读的是环境变量。修复：`check_env.py` 新增 `env_exports` 字段，输出可直接执行的 4 条 export（浏览器路径、`HYPERFRAMES_NO_TELEMETRY`、`PATH`、`VIDEO_PIPELINE_HOME`），SKILL.md 与 stage-b.md 都写明"渲染前逐条执行"。

### 9.7 三个脚本的契约缺陷

| 脚本 | 问题 | 修复 |
|---|---|---|
| `setup_model.py` | 不支持 `VIDEO_PIPELINE_HOME`，换机器会下错目录；且系统 python3 没有 `huggingface_hub` 会直接 ImportError | 跟随同一根目录解析规则；缺依赖时打印明确指引（用 `commands.transcribe_python`）；模型已完整则幂等跳过，加 `--force` 可强制补缺 |
| `transcribe_local.py` | `commands.whisper_model` 是绝对目录路径，而 `--model` 期望模型名，文档表述含糊 | `resolve_model()` 显式兼容三种传法；SKILL.md / stage-a.md 统一写死 `--model-dir <commands.whisper_model>` |
| `check_env.py` | 无 env 输出、无死链扫描（见 9.3 / 9.6） | 新增 `env_exports`、`broken_skill_links` |

### 9.8 同时补进流程文档的确定性命令

- stage-a.md 之前只有裸命令 `auto-editor ...`，AI 会靠猜参数。现在写成 `<commands.auto_editor> ... --margin 0.5s --no-open`（`--no-open` 必带，否则非交互环境会卡在系统播放器），并补完整转写命令与实测基线
- stage-b.md 前置改为三条硬检查（stage_b ready / 无断链 / 执行 env_exports）

### 9.9 已实测通过的边界

- `commands` 里 7 个绝对路径逐条实跑全部 rc=0（ffmpeg / ffprobe / auto-editor 29.3.1 / venv python / Whisper 模型 / node 22.23.4 / Chrome 158）
- ffmpeg（evermeet N-92718）与 ffprobe（N-109856）版本不同源但能力齐全：`loudnorm` / `libx264` / `aac` / `concat demuxer` / `drawtext` / `subtitles` 均实测 OK，够阶段 A 用
- 阶段 A 闭环：8.23s 成片转写出 27 词、文本正确、时间戳单调、`spacing` 最大 0.76s，下游 `pack_transcripts.py` 切成 2 个 phrase
- **仍未验证**：阶段 B 的完整渲染（需要真实 SRT 与设计稿）。前置条件由官方 `doctor.mjs` 与本次自检双重确认

---

## 十、v3.2 首次真实口播交付实测（2026-12-02）

用户给了企业微信缓存里的真实口播 `.mov`，跑完整阶段 A。这是第一次用真实素材端到端验证，暴露了三个二次自检没覆盖到的坑，已全部修复并固化。

### 10.1 素材与环境

| 项 | 值 |
|---|---|
| 源片 | 70.037s / 1080×1920 / 29.97fps / HEVC yuv420p10le / AAC 48kHz 立体声 / 193MB / 23Mbps |
| 多余流 | 3 个 data 流 + 1 个 mjpeg 缩略图流（720×1280），用 `-map 0:v:0 -map 0:a:0 -c copy -dn -sn -write_tmcd 0` 剥离成 171MB mp4 |
| 响度基线 | I=-31.8 LUFS / LRA=14.8 / TP=-12.6dBFS（明显偏轻，是后面所有坑的根源） |
| Step 0 | `status=ready`、`stage_a/b=ready`、断链 0、`env_exports=4` |

### 10.2 坑一：auto-editor 误切轻声字（致命）

`--margin 0.5s --no-open` 把 70.04s 剪成 49.72s（切掉 20.32s），而 silencedetect(-35dB) 判定的 ≥1s 长静音总量只有约 12.3s。转写原片与粗剪版做 `difflib` 逐字比对，发现 4 处删除：

| 差异 | 判定 |
|---|---|
| `再往下滑一下` | 片头低音量场记嘀咕（VAD 直接过滤），可接受删除 |
| `习`（`假学习→假学`） | **误切实义字，不可接受** |
| `听`（`讲给你听→讲给你`） | **误切实义字，不可接受** |
| `在我们有点慢了` | 自我纠正前奏，可接受删除 |

结论：偏轻原片上 auto-editor 的默认音量阈值会把词尾轻声字当静音切掉。**粗剪输出不可直接交付**，必须用「原片 vs 粗剪」逐字比对校验；丢字即改走保守 EDL。

### 10.3 坑二：长静音处词级时间戳失真

`transcribe_local.py` 输出 `spacing=0`，且词时间戳在长静音段被拉伸（12 个词跨 8 秒，中间是 4.93s 长静音），完全不能用来定切点。改用 `vad_filter=True, min_silence_duration_ms=300` 的 VAD 分段转写，得到 32 个 segment，边界准确，还自动修正了 `可疑问三不知→可一问三不知`、`假学习`、`讲给你听`。已固化为 `scripts/probe_segments.py`。

VAD 分段把重复结构理清：34.03–36.35 第一遍「教授他人能逼他自己」（说一半）、36.35–39.89 完整第二遍、39.89–46.54「在我们有点慢了」、48.99–55.75 第一遍长句、约 61.07–68.58 最完整第二遍。

### 10.4 坑三：ffmpeg `-ss` 位置导致整段音频丢失（最难察觉）

分段渲染写成 `-i SRC -ss S -t D`，本机 ffmpeg 把 `-t` 解释成「停止于输入时间戳」而非「输出时长」：K1 只取到 `25.83-8.25=17.58s`，余下 8s 静音填充；K2/K3 几乎全静音。而 ffprobe 显示各段音频流时长、包数都正常（25.83s / 1212 包），**只有对成片重新转写才暴露**（83 字 vs 预期 180 字，静音扫描显示 17.6s 后 19.7s 全静音）。正确写法 `-ss S -i SRC -t D`，已写进 `render_edl_template.py` 注释。

### 10.5 最终保守 EDL 与渲染参数

只删 4 个区间，3 个保留段，**所有 0.2–0.9s 自然换气 100% 保留**：

| 保留段 | 原片时间 | 时长 |
|---|---|---|
| K1 | 8.25–34.08 | 25.83s |
| K2 | 36.38–39.88 | 3.50s |
| K3 | 60.70–68.58 | 7.88s |

删除：`[0,8.25)` 片头空白+场记嘀咕、`[34.08,36.38)` 第一遍短句、`[39.88,60.70)` 自我纠正+第一遍长句+其间所有长停顿、`[68.58,70.04)` 片尾空白。

渲染链：`-ss` 前置分段（libx264 CRF15 / yuv420p / 29.97fps / AAC 192k 48kHz 立体声 / 每段 30ms afade）→ `concat` demuxer `-c copy` 无损拼接 → 两遍线性 `loudnorm`（`I=-14:TP=-1.2:LRA=11`，视频 `-c:v copy`）。

### 10.6 复核结果（全部通过）

- 成片 **37.312s / 47MB / H.264 1080×1920 29.97fps / AAC 48kHz 立体声**
- 重新转写 **180/180 字与预期 100% 一致**，零丢字；4 处重复/场记内容残留 0 次
- 响度 **I=-14.0 LUFS**、true peak **-1.1dBFS**（`TP=-0.9` 时实测只有 -0.8，故留余量设 -1.2）
- 黑段 0、无 ≥0.8s 静音、无削波；首尾与两个拼接点抽帧画面一致、无跳变
- SRT：字符级对齐 180/180 字、0 未映射、2 处等长同音修正（费慢→费曼）；18 条 cue、最短 1.04s、0 重叠 0 越界、ffmpeg 可解析

### 10.7 本次新增到 Skill 的资产

| 文件 | 作用 |
|---|---|
| `scripts/probe_segments.py` | 通用 VAD 分句探针，解决词时间戳失真 |
| `scripts/render_edl_template.py` | 保守 EDL 渲染参考实现（含 `-ss` 前置、两遍 loudnorm） |
| `scripts/build_srt_template.py` | 字符级对齐生成 SRT / 逐字稿 / 带时间码 md |
| stage-a.md 第 1.5 / 1.6 步 | 粗剪保守性校验 + 保守 EDL 备选流程 |
| pitfalls.md 5 条 | 上述坑与峰值余量 |

### 10.8 后续覆盖

阶段 B 已于第十一节首次跑通。

## 十一、阶段 B 首次跑通（2026-12-02，v3.3）

### 11.1 结果

- 用第十节的干净版成片（37.312s）+ 18 条 SRT，出 **4 镜 + 3.5s 决策页试看片**
- `B-roll试看片_draft.mp4`：**34.218s / 540×960 / 15fps（r 与 avg 一致）/ 513 帧 / 3.6MB / 黑段 0 / 完整解码 OK / AAC 48kHz 立体声**
- 4 镜 + 决策页：lint 0 error / 0 warning；check 的 lint / runtime / layout / contrast 全绿
- 独立视觉审核判 `ready`；逐镜转写校验声音对应段（特征字覆盖率 97% / 97% / 100% / 100%）

### 11.2 历史落地路径（v4.2 已降为 fallback）

此处记录的是旧版 talking-head 单上下文试片方案，不再是当前默认路线。erduo v1.1.1 新流程使用父 Skill 自带的 Director / Creator / Reviewer 角色参考；旧 13 个 broll-* stage 不与新角色参考同时加载。只有用户明确接受降级时，才使用 HyperFrames CLI 写 composition → check → draft render → filter_complex 拼接。完整命令、项目结构、composition 契约与 9 个实测坑见 `references/stage-b-rendering.md`，可复制模板见 `references/templates/broll/`。

### 11.3 本次新增资产

| 文件 | 作用 |
|---|---|
| `references/stage-b-rendering.md` | 阶段 B 确定性渲染路径 + 9 个实测坑表 |
| `references/templates/broll/*.html` | 5 个已过 lint + check 的 composition 模板 |
| SKILL.md / stage-b.md / pitfalls.md | 版本与契约同步（v3.3） |

### 11.4 仍未覆盖

**阶段 B 第 6 步（v3.4 已实测）**：用户确认 4 项、2 项待看片后，已补齐 14.62–21.38s 第 5 镜、内嵌 18 条口播字幕、移除决策页与全部二维码内容、贴回阶段 A 完整音轨，输出完整时间轴成片。**仍待**：用户对玻璃拟态/共享开关手感看完片后定稿，再渲 1080×1920/30fps CRF15 高清 final。

## 十二、用户偏好固化（2026-12-02，v3.4）

用户逐条确认：① 公司色 `#004da2` 没问题；② 海报/证书/产品图入画与授权都没问题；③ **不要放二维码这类东西**（不造假码、也不用占位框）；④ **需要字幕**；⑤⑥ 玻璃拟态/长投影/共享开关手感与是否贯穿全片「不明白，先看片」；其余按最优解执行。

据此把默认偏好写进 SKILL.md 专表，并同步 stage-b.md / cost-control.md / decision 模板：**成片内嵌字幕、决策页只属试看片、二维码相关一律删除、未出样段必须补齐**。本地无真实海报/证书/产品图文件，按「不伪造」原则本版未使用真实素材，仅保留图形化信息卡；拿到文件后按小尺寸玻璃卡插入即可。


## 当前默认剪辑设备（v4.3.1 更新）

- 默认设备：macOS 15 / Intel x86_64 Mac。
- 默认编码：FFmpeg libx264 CPU 编码；质量优先、兼容优先，不以 GPU 加速为前提。
- 可选编码：FFmpeg h264_videotoolbox。只有本机 `ffmpeg -encoders` 明确列出该编码器，且短片渲染通过解码、分辨率、时长和画面质量检查后，才允许在该设备上启用。
- 禁用默认假设：不再以 AMD RX 6800、Ryzen 7 5700X3D、Windows、CUDA、NVENC 或 AMD AMF 作为用户当前设备配置。
- 本地路径：不硬编码 WorkBuddy 路径。运行时必须从当前宿主可访问的 Skill 根目录、用户素材路径和 check_env.py 输出读取绝对路径；如果豆包无法访问 Mac 本地终端或文件系统，渲染状态必须标记 BLOCKED，不得要求中途改用 WorkBuddy。
- 性能边界：当前未核实 Mac 的具体型号、Intel CPU 代际、内存和剩余磁盘空间，因此不预估渲染速度。优先使用 1080×1920、30fps；如内存或磁盘不足，先降低预览渲染规格，不降低最终成片规格。
