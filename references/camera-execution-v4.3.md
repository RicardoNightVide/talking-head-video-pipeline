# v4.3 Camera Director → Camera Execution contract

## Purpose
v4.2 camera_direction was descriptive metadata. v4.3 adds a separate executable contract so a camera plan is not mistaken for a rendered camera move.

## One-host, local-first policy
- The current host (Doubao OR WorkBuddy) remains responsible for the entire job. Never split planning and rendering across apps.
- Planning must work offline. JSON validation and FFmpeg command compilation use Python standard library only.
- No cloud image/video generation, external stock API, login, API key, VPN, npm install, or network call is required by the camera execution path.
- FFmpeg is the only runtime requirement for rendering. Use the absolute path reported by check_env; do not assume PATH.
- Primary target device: macOS 15 on Intel x86_64 Mac. Use CPU + `libx264` by default for predictable quality and compatibility.
- `h264_videotoolbox` is optional only: first confirm it appears in `ffmpeg -encoders`, then render a short test clip and compare decode, dimensions, duration and visual quality before enabling it.
- Do not select CUDA, NVENC or AMD AMF in the Mac profile. Do not assume Intel integrated graphics or a discrete GPU provides a usable FFmpeg hardware encoder.

## Handoff files
1. `director-plan.json`: semantic and creative decisions (what the viewer should understand).
2. `camera-execution-plan.json`: executable time ranges, normalized focal point, start/end zoom and framing.
3. `camera_shots/*.mp4`: actual per-shot rendered camera crops.
4. `camera-execution-report.json`: command, codec, per-shot status, output paths and errors.
5. Final assembly: concatenate rendered camera shots in timeline order, then attach the original clean audio exactly once. Do not concatenate multiple audio tracks.

## Execution semantics
- `center_x` and `center_y` are normalized focal coordinates in the source frame (0..1).
- `zoom_start` / `zoom_end` are digital magnification factors (1.0 = no crop, 1.12 = 12% tighter).
- `locked` produces a static crop; `push_in` / `pull_out` produce a gradual digital zoom using FFmpeg zoompan.
- Digital reframing is not a true second camera angle. Do not describe it as multi-camera footage.
- For 9:16 sources, preserve the speaker's head and shoulders; reject any crop that cuts the face or hands needed by the narration. For 16:9 source to 9:16 output, center crop must be explicitly checked from sampled frames.
- No more than 8 seconds of identical framing without a content reason. Do not force cuts every few seconds; cut at semantic emphasis, sentence boundaries or evidence transitions.
- Avoid repeated identical zoom trajectories in adjacent shots. A constant bottom blue bar does not count as a camera change.

## Quality gates
- Plan gate: unique IDs, sorted non-overlapping time ranges, valid normalized coordinates, zoom 1.0–1.8, supported codec and output dimensions.
- Render gate: every requested shot file exists, decodes fully, matches output dimensions/fps and duration within 0.08s.
- Visual gate: generate a contact sheet at shot start/middle/end; inspect face/headroom, eye-line, safe areas, subtitle overlap, crop boundaries, repeated framing and whether the move has a meaningful landing point.
- Variety gate: calculate framing/crop/zoom changes between adjacent shots. Do not count segment boundaries alone, overlays, bottom bars or static cards as camera changes.
- Audio gate: rendered camera shots are silent; final assembly attaches the clean original audio once. Confirm duration delta <=0.08s and loudness remains within existing QC policy.
- Human semantic/aesthetic review remains mandatory. A JSON schema pass is not a visual-quality pass.

## Host limitations
If Doubao cannot execute local scripts or access the source directory, stop at a validated camera plan and report BLOCKED for rendering. Do not ask the user to switch to WorkBuddy mid-job. If the host cannot provide isolated Erduo contexts, Erduo remains PARTIAL; do not fake independent Director/Creator/Reviewer roles. Vibe-Knowledge is only reported invoked when real image/layer files are generated and referenced by the final composition; SVG/DOM fallback is labelled native_graphic.
