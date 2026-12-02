# Examples

`runner_in_place.bvh` is the real output of the program for the demo clip (9 seconds, 269 frames, 30 fps,
full human skeleton with fingers, jaw and eyes, 60 bones, in place). Import it in Blender:
File > Import > Motion Capture (.bvh).

How it was made:

```
python video2bvh.py clip.mp4 runner_in_place.bvh --plus --in-place --end 9
```

More calls:

```
python video2bvh.py clip.mp4 out.bvh                          basic human skeleton, moves like in the video
python video2bvh.py clip.mp4 out.bvh --plus --hands smart    full human, hands found on crops (finds more frames)
python video2bvh.py clip.mp4 out.bvh --plus --prop cup --prop-hand R   a held cup (marker bone + out.bvh.prop.json)
python video2bvh.py clip.mp4 out.bvh --plus --hair            full human + empty hair bone chains
python video2bvh.py clip.mp4 out.bvh --loop                   seamless loop (plays in place)
python video2bvh.py clip.mp4 out.bvh --foot-lock              travel taken from planted feet, no sliding
python video2bvh.py clip.mp4 out.bvh --plus --parts face     only the face and head
python video2bvh.py clip.mp4 out.bvh --plus --parts handL,legR --split     one file per part
python video2bvh.py clip.mp4 out.bvh --start 2 --end 8 --fps 24            trim and set the frame rate
python animal2bvh.py dog.mp4 out.bvh --loop                   four-legged animal, filmed from the side
```

Or just run the menu: `python tui.py` (or `GloSkel.exe`).
