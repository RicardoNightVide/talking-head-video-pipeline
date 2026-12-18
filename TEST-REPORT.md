# Visual Director 6.0 Alpha 2 — Test Report

Date: 2026-12-18

## Environment

- Python 3.13
- FFmpeg 7.1.5 / FFprobe
- OpenCV 4.13.0 installed in the test container (optional subject-analysis dependency)
- Linux container, not the user's Intel Mac or Doubao runtime

## Automated tests

| Test | Result | Evidence |
|---|---|---|
| Shot-plan regression | PASS | 10/10 checks, including rejection of pan at 1.0x and out-of-bounds camera focal points |
| Example shot plan | PASS | `validate_shot_plan.py` returned 0 errors and 0 warnings |
| Knowledge-scene contract | PASS | Example scene passes |
| Camera push-in smoke test | PASS | Static test pattern; 4 seconds, 540×960, 30fps; mean pixel delta 45.06 |
| Camera horizontal-pan smoke test | PASS | Static test pattern; 4 seconds, 540×960, 30fps; mean pixel delta 45.53 |
| Camera execution receipt | PASS | 2 motion events recorded; MP4 dimensions and duration verified by FFprobe |
| Review-frame extraction | PASS | 18 frames (entry / middle / exit for 6 V3.9 plan shots) previously extracted |
| Python compilation | PASS | All Python scripts compile |

## What is established

- The plan validator rejects tested cases of translucent full-screen cover, face-overlapping overlay, floating B-roll, missing presenter return, false push-in, pan at 1.0x, and crop focal points beyond source bounds.
- FFmpeg `zoompan` creates visible frame-varying movement on a static synthetic test pattern.
- The camera executor emits a machine-readable receipt and verifies output dimensions and duration.
- The knowledge-scene schema requires a declared concept, opaque background, multiple components, spoken anchors, and motion events.

## What is not established

- Subject detection was **not** visually validated on the user's clean, uncomposited talking-head source. Haar face detection is not robust face/hand tracking.
- The earlier 46-second multi-shot render used `broll-final.mp4`, which already contains overlays. It is only a renderer smoke test, not clean A-roll visual acceptance.
- The paper-cut HTML has not been rendered through the target Doubao + HyperFrames installation. It requires local GSAP and font assets that are not bundled in this package.
- This alpha does **not** implement filler-word / false-start semantic deletion, local transcription, EDL generation, external B-roll search and rights ledger, full-screen cover/cutaway/overlay composition, final subtitle assembly, final audio restoration, or full-length finished-video QC.
- Mac + Doubao / WorkBuddy compatibility remains untested.

## Conclusion

Alpha 2 is a tested set of director/camera components, **not a complete production Skill**. Install only into a separate Skill directory and test against a clean A-roll source. Do not replace the existing editing pipeline with this alpha.
