# Glo.Skel 1.3

**English** | [Русский](README.md)

Turn a video of a person or an animal into a skeleton animation (`.bvh`) for Blender.
Everything runs offline on your PC: the neural nets are downloaded once, then no internet is needed.

## Where to download

1. Open the release: **[Download Glo.Skel 1.3 for Windows (GloSkel-1.3-win64.zip, about 440 MB)](https://github.com/dbFirG/Glo-Skel/releases/download/v1.3/GloSkel-1.3-win64.zip)**. All versions: [Releases](https://github.com/dbFirG/Glo-Skel/releases).
2. Unzip it to any folder.
3. Run `GloSkel.exe`. No Python needed, the neural nets are already in the `models` folder.
4. If Windows shows "Windows protected your PC": click "More info", then "Run anyway" (the program is not signed with a certificate).
5. Pick a video or a photo (Enter on the "Video" row), press "Start". Open the finished `.bvh` in Blender: File > Import > Motion Capture (.bvh).

Needs Windows 10 or 11, 64-bit, about 1.5 GB of free space; a graphics card is not required. It also runs from source, see the "Run" section.

![demo: input video and the resulting skeleton](docs/demo_en.gif)

Left: the input clip. Right: the skeleton drawn straight from the `.bvh` the program wrote
([examples/runner_in_place.bvh](examples/runner_in_place.bvh), calls in [examples/](examples/README.md)).
Demo clip: [stock video 9835653 on Pexels](https://www.pexels.com/video/9835653/).

Dance clip: video, Glo.Skel 1.1 and Glo.Skel 1.2 side by side ([mp4](docs/compare_v11_v12_dance1.mp4), labels in Russian):

![video, 1.1 and 1.2 skeleton, both hands close up](docs/compare_v11_v12_dance1.gif)

What is new in 1.3: more accurate from side and angled shots, the left/right mix-up is fixed, the precise mode now also uses RTMPose-m and MotionBERT-Lite (already in the `models` folder), and the torso no longer collapses when the person is half out of the frame. 1.2 vs 1.3: [tai chi at an angle](docs/compare_v12_v13_taichi.mp4), [fast turn](docs/compare_v12_v13_turn.mp4) (labels in Russian). To be honest: on real clips the difference is mostly visible on the turn. Details and numbers: [reports/v1.3.md](reports/v1.3.md) (in Russian).

What is new in 1.2: pick the person in the frame, a precise mode, 22 light animations (blink, talk, breath...) with your own ones, pose from a photo, a clean skeleton with full-body animations, better fingers and fists, step continuation when legs leave the frame. [Video comparing 1.1 and 1.2](docs/compare_v11_v12_dance1.mp4) on a dance clip. Details: [reports/v1.2.md](reports/v1.2.md).

## Run

**exe (Windows):** download `GloSkel-1.3-win64.zip` from [Releases](https://github.com/dbFirG/Glo-Skel/releases), unzip, run `GloSkel.exe`.

**From source** (Python 3.10+):

```
pip install -r requirements.txt
python tui.py
```

On every start the program checks the models in `models/` and downloads the missing ones (about 227 MB in total).
Put videos next to the program or pick any file with Enter on the "Video" row.
Then in Blender: File > Import > Motion Capture (.bvh).

## What it does

- Only what is in the frame: if the legs (or an arm, or the head) are cut off or hidden, no bones are made for them (`--keep-all` turns this off); a part that disappears for a while is filled in from the frames before and after (a smooth curve for short gaps, an easing to the rest pose for long ones, never beyond what that joint really did in the video), and a `.fill.json` next to the `.bvh` lists which stretches were filled in.
- Human: basic skeleton (body, arms, legs) or full (+ fingers, jaw, eyes, face blendshapes as JSON, optional hair bones).
- Animal: four-legged skeleton from a side view.
- Hands: an optional second model looks for each hand on a crop around the wrist and retries with sharpening and zoom on fast or blurry frames (`--hands smart`).
- Pick body parts: the face, a hand, a leg, the tail and so on, in one file or one file per part.
- Seamless loop, no foot sliding, treadmill (in place) mode, smoothing, trimming, output FPS.
- Interface in Russian, English and Chinese, five colour themes.

## Put it on your own character

`blender/apply_bvh_to_model.py` applies the `.bvh` to a ready-made model in Blender (Mixamo, VRM, Rigify-style, MMD):
open it in the Scripting workspace, select the model's armature, press Run and pick the `.bvh` in the window.
It aims the arms, legs and fingers the same way as the source, so T-pose and A-pose models both work.
Details: [blender/README.md](blender/README.md).

## Mixing videos and the face

`face2bvh.py` (menu: "Face only") records a face close-up; `apply_bvh_to_model.py --src body.bvh:body,hands --src face.bvh:face` puts the body of one video and the face of another on one model and keys the model's face shape keys. See [blender/README.md](blender/README.md).

## Character build (sections)

Menu item "Character build": pick a separate video for the face, the body and the fingers, press Build. You get one file per section and `character.glo.json`; `apply_bvh_to_model.py -- --project character.glo.json` puts them all on one model (body first, the face last so the head follows the face video).

## Optional: NVIDIA cloud for depth (your own key)

Settings → "Depth and travel". Paste your own API key from build.nvidia.com; it is kept only in `settings.json` on your computer. Then the hip travel (forward/back and sideways) comes from NVIDIA's 3D Body Pose service; everything else stays local. **The video is sent to NVIDIA servers**, it needs `ffmpeg`, and with no key or on any error the offline estimate is used. CLI: `--cloud` with `NVIDIA_API_KEY`.

The same settings page has a button that plays a short video tutorial (`help/nvidia_tutorial.mp4`) on getting the key.

## File format

Menu item "File format" or `--format bvh|glb|bvh+glb`. GLB (glTF) opens in Blender, Godot, Unity and Unreal; it carries the skeleton and the animation. For retargeting onto your own model use the BVH.

## A held object

`--prop cup|bottle|phone|book|stick|sword|ball|box|file` (or the menu page "Prop in hand") puts a marker bone in the hand and writes a `.prop.json`; the Blender script creates the object (a preset, your parameters or your own 3D model) and attaches it to the hand. See [blender/README.md](blender/README.md).

## Limits

- The points come from a flat picture, so depth and turns around the body are approximate.
- Works best when the whole body is in the frame and not too small.
- Fingers are found only when the hands are big enough in the frame.
- Animals: side view only, four legs.
- No GPU needed, everything runs on the CPU, so the first pass over a long video takes minutes
  (the result is cached next to the video, changing settings afterwards is instant).

## Command line

```
python video2bvh.py video.mp4 out.bvh --plus --loop --foot-lock
python animal2bvh.py dog.mp4 out.bvh --loop
python tui.py --version
```

## Models

| File | Source |
|---|---|
| `pose_landmarker_heavy.task` | MediaPipe (Google) |
| `holistic_landmarker.task` | MediaPipe (Google) |
| `efficientdet_lite0.tflite` | MediaPipe (Google) |
| `hand_landmarker.task` | MediaPipe (Google), finds hands on crops around the wrists |
| `rtm_animal_fp16.onnx` | RTMPose AP10K, Apache-2.0, via Hugging Face (mlboydaisuke/RTMPose-Animal-AP10K-OpenVINO) |

Telegram: https://t.me/GloSkel
