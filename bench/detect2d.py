import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import run_bench as rb

OUT = os.path.join(HERE, "out")
VID = os.environ.get("BENCH_VIDEO", "xbot")
PATHS = {c: f"{VID}/{c}.mp4.pose.npz" for c in ("front", "q45", "side", "high")}
LM = {"LArm": 11, "LForeArm": 13, "LHand": 15, "RArm": 12, "RForeArm": 14, "RHand": 16,
      "LUpLeg": 23, "LLeg": 25, "LFoot": 27, "RUpLeg": 24, "RLeg": 26, "RFoot": 28}
BON = [("LArm", "LForeArm"), ("LForeArm", "LHand"), ("RArm", "RForeArm"), ("RForeArm", "RHand"),
       ("LUpLeg", "LLeg"), ("LLeg", "LFoot"), ("RUpLeg", "RLeg"), ("RLeg", "RFoot")]


def ang2(a, b):
    a = a / (np.linalg.norm(a, axis=1, keepdims=True) + 1e-9)
    b = b / (np.linalg.norm(b, axis=1, keepdims=True) + 1e-9)
    return np.degrees(np.arccos(np.clip((a * b).sum(1), -1, 1)))


ti, tp, tw, _ = rb.load(os.path.join(OUT, "truth.bvh"))
print("front camera only: the 2D landmark direction against the true image-plane direction (degrees)")
d = np.load(os.path.join(OUT, PATHS["front"]))
img = rb.v.unflip(d["world"], d["img"], d["vis"])[1]
det = np.isfinite(img).all((1, 2))
n = min(len(img), len(tp))
print(f"frames with a person found: {int(det[:n].sum())} of {n}")
for a, b in BON:
    tv = tp[:n, ti[b]] - tp[:n, ti[a]]
    m = det[:n]
    t2 = np.stack([tv[:, 0], -tv[:, 1]], 1)
    m2 = img[:n, LM[b]] - img[:n, LM[a]]
    print(f"{a + '>' + b:<22}{ang2(t2[m], m2[m]).mean():6.1f}")
for cam, pp in PATHS.items():
    dd = np.load(os.path.join(OUT, pp))
    print(cam, "frames found", int(np.isfinite(dd["img"]).all((1, 2)).sum()), "of", len(dd["img"]), "mean visibility of arms and legs", round(float(np.nanmean(dd["vis"][:, [13, 14, 15, 16, 25, 26, 27, 28]])), 2))
