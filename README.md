# Glo.Skel 1.0

**English** | [Русский](README.ru.md)

Turn a video of a person or an animal into a skeleton animation (`.bvh`) for Blender.
Everything runs offline on your PC: the neural nets are downloaded once, then no internet is needed.

![demo: input video and the resulting skeleton](docs/demo_en.gif)

Left: the input clip. Right: the skeleton drawn straight from the `.bvh` the program wrote
([examples/runner_in_place.bvh](examples/runner_in_place.bvh), calls in [examples/](examples/README.md)).
Demo clip: [stock video 9835653 on Pexels](https://www.pexels.com/video/9835653/).

A second example, a dance clip, shown as the skeleton only (front and side view):

![second demo: skeleton, front and side view](docs/demo2_en.gif)

## Run

**exe (Windows):** download `GloSkel-1.0-win64.zip` from [Releases](https://github.com/dbFirG/Glo-Skel/releases), unzip, run `GloSkel.exe`.

**From source** (Python 3.10+):

```
pip install -r requirements.txt
python tui.py
```

On every start the program checks the models in `models/` and downloads the missing ones (about 105 MB in total).
Put videos next to the program or pick any file with Enter on the "Video" row.
Then in Blender: File > Import > Motion Capture (.bvh).

## What it does

- Human: basic skeleton (body, arms, legs) or full (+ fingers, jaw, eyes, face blendshapes as JSON, optional hair bones).
- Animal: four-legged skeleton from a side view.
- Pick body parts: the face, a hand, a leg, the tail and so on, in one file or one file per part.
- Seamless loop, no foot sliding, treadmill (in place) mode, smoothing, trimming, output FPS.
- Interface in Russian, English and Chinese, five colour themes.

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
| `rtm_animal_fp16.onnx` | RTMPose AP10K, Apache-2.0, via Hugging Face (mlboydaisuke/RTMPose-Animal-AP10K-OpenVINO) |

Telegram: https://t.me/GloSkel
