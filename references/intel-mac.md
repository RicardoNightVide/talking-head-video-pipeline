# Intel Mac运行约束

目标平台：macOS 15、Intel x86_64、Intel Core i9-8950HK、32GB RAM。

- ASR优先使用仓库现有faster-whisper本地路径；不得调用MLX Whisper。
- FFmpeg优先libx264 CPU编码。只有ffmpeg -encoders明确列出h264_videotoolbox且短测通过时才启用VideoToolbox。
- 不假设CUDA、NVENC、AMD AMF或Apple Silicon专属能力存在。
- HyperFrames沿用当前机器已验证的本地版本；禁止全局npm upgrade。
- 不把图片/视频生成服务作为本地依赖。生成能力必须由当前宿主实际可用工具提供。
- 缺少Pillow等可选库时，先判断是否阻断必需任务；不能把可选时间线预览缺失说成整条流水线成功。
- 新增依赖前先确认Intel兼容、国内网络可获取、离线降级路径和回退方式。