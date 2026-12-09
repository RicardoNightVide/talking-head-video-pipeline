# 中国大陆网络与离线优先规范 v4.3

核心工作流local-first：媒体探测、静音粗剪、已缓存模型的转写、EDL、SRT、导演计划校验、HyperFrames渲染和质检尽可能本地运行。外网不可用不得阻塞离线可完成的阶段A。连通性随运营商、地区、时段和代理状态变化；不得把域名永久标记为必通或必封。VPN不代表所有子进程自动继承代理。

## 可选下载通道
- npm：可选 npm_config_registry=https://registry.npmmirror.com；先检查镜像连通和版本一致性。
- Python：可选 UV_DEFAULT_INDEX=https://mirrors.tuna.tsinghua.edu.cn/pypi/web/simple 或用户认可的镜像。
- 模型：优先复用本地 faster-whisper 模型；首次下载失败先停止重试，提供官方源、用户选择的镜像或手动离线放置；下载后校验完整性。
- Chromium：优先本机Chrome；浏览器下载失败先探测HyperFrames所需版本，再准备匹配缓存；禁止硬编码旧版build。
- 字体：优先仓库/本机字体，提供Noto Sans CJK、苹方、微软雅黑等系统回退；禁止渲染时强制请求Google Fonts。
- GitHub：网络不稳时允许可联网环境下载ZIP后离线安装；运行时不依赖在线拉取。

## 代理安全
不自动读取/回显代理凭据、Token、Cookie；不写入仓库、日志或计划文件；不擅自修改系统级代理。禁止 curl | bash 直接执行远程脚本；先下载并检查来源/哈希。默认不要求VPN。

## 平台与硬件
Python、FFmpeg/FFprobe、CPU H.264是通用基线；Intel Mac、Apple Silicon、Windows x64先按CPU检查。AMD Radeon仅在FFmpeg -encoders探测到AMF且驱动支持时启用h264_amf，否则回退libx264；不得套用CUDA/NVENC参数。macOS先探测VideoToolbox；Intel与Apple Silicon不共用未经验证参数。GPU编码失败不得阻塞成片。


## v4.3 镜头执行器

镜头执行计划、校验和 FFmpeg 渲染全部本地执行，不依赖在线服务。CPU/libx264 是默认回退；AMD AMF 只有在本机 FFmpeg 编码器列表确认存在且短片实测成功后才能启用。不得为一次剪辑任务自动下载模型或上传原片。
