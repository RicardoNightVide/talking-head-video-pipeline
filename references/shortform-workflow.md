# V5短视频工作流与时间线契约

## 项目结构

~~~text
project/
  input/
  work/
    transcript/
    edit-decision.json
    shot-plan.json
    timeline.json
    camera_shots/
    camera_base.mp4
    compositions/
  assets/
    images/
    broll/
    graphics/
    manifest.json
  output/
    clean_cut.mp4
    captions.srt
    final.mp4
    qc-report.json
    execution-report.json
~~~

## 时间线

导演计划使用原始干净版时间线秒数。渲染前统一计算：
- start_frame = round(start_sec × fps)
- end_frame_exclusive = round(end_sec × fps)
- frame_count = end_frame_exclusive - start_frame

所有段落使用同一全局帧边界，不允许每段分别round(duration × fps)后累加。相邻镜头的前一镜end_frame_exclusive必须等于后一镜start_frame。

## 资产契约

每项图片、B-roll、截图和图形资产必须登记：
- asset_id
- path（项目内相对路径）
- type（image/video/screenshot/graphic/audio）
- used_by_shot
- source（generated/user_supplied/licensed/local_graphic）
- generation_tool（实际调用时填写）
- prompt_or_note
- rights_status

素材文件不存在、无法解码或不在项目目录时，计划不得通过最终渲染门禁。

## 渲染顺序

1. clean_cut.mp4：阶段A剪辑后的原声底片。
2. camera_base.mp4：执行shot-plan中的人物镜头运动。
3. composition：叠加图片、B-roll、图形和字幕。
4. final.mp4：最终编码与音轨封装。
5. QC：只检查final.mp4，并与clean_cut.mp4核对原声同步。

最终合成必须以camera_base.mp4为人物底片。若最终合成仍使用clean_cut.mp4，则镜头运动没有进入成片，不能标记camera_motion完成。

## 时长与节奏

默认目标40–50秒。建议4–7个主要视觉段落；全屏图解通常不超过总时长约三分之一。该比例是审美预警，不是机械限制。遇到概念解释确实需要更长全屏图解时，在计划中说明理由。

## 交付完整性

执行报告对每个能力记录状态、工具、输入、输出、退出码和失败原因。只有文件存在且ffprobe可读才算RENDERED；只有定量QC通过才算QC_PASSED；人工抽帧检查后才算VISUALLY_REVIEWED。