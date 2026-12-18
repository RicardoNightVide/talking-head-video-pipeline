# V6 Subject Detection Runtime

## Design decision

Subject analysis uses a dedicated virtual environment. It must not install into or borrow from:
- Doubao's Python sandbox;
- WorkBuddy's document/MCP environments (including Docling);
- the system Python site-packages.

## Setup

Run from the skill root:

```bash
python3 scripts/visual_director/setup_vision_env.py
```

The setup script creates `~/.workbuddy/video-pipeline/vision-venv` (or the directory under `VIDEO_PIPELINE_HOME`), installs NumPy and `opencv-python-headless>=4.8,<5` into that environment, then verifies all of the following:
1. NumPy imports;
2. cv2 imports;
3. `haarcascade_frontalface_alt2.xml` exists in the installed OpenCV data directory;
4. the cascade can be loaded by `cv2.CascadeClassifier`.

A successful pip install alone is not success. The verification JSON must report `"status": "pass"` and `"cascade_loadable": true`.

## Run analysis

Use the dedicated interpreter, not the current Agent interpreter:

```bash
~/.workbuddy/video-pipeline/vision-venv/bin/python scripts/visual_director/analyze_subject.py input.mp4 --out subject-analysis.json
```

On macOS, the executable path above is valid for the standard venv layout. If `VIDEO_PIPELINE_HOME` is customized, substitute that directory.

## Failure policy

- If environment setup or verification fails, report the exact stage and do not pretend detection ran.
- If analysis fails, keep subject regions unavailable and prohibit PIP/OVERLAY placement that depends on subject coordinates.
- Continue safe stages that do not require subject coordinates: clean A-roll, full-screen COVER/CUTAWAY, subtitles, audio, and final QC.
- Do not use the Docling cv2 installation as a fallback.
- Do not download cascade XML files at runtime. A missing cascade is an installation/packaging failure that must be fixed and re-verified.

## Capability boundary

This module performs sparse frontal-face sampling and conservative head/shoulder envelopes. It is not person re-identification, hand tracking, pose estimation, or full-body tracking. A passing runtime does not authorize arbitrary overlays. The existing confidence, multi-face, caption-collision, and manual-review gates remain mandatory.


## Shot-plan handoff

After analysis, use the deterministic handoff helper to transfer the detected time-local regions into the shot plan:

```bash
python3 scripts/visual_director/apply_subject_analysis.py \
  --plan project/shot-plan.json \
  --analysis project/subject-analysis.json \
  --out project/shot-plan-with-subjects.json
```

The helper checks source identity, duration and canvas. A failed analysis writes an empty subject-region list and a `fail_closed` report; the shot-plan validator then rejects overlay/split shots that require protected subject coordinates. A successful but low-confidence analysis preserves its measured regions and lets the validator reject unsafe windows. It never invents coordinates.
