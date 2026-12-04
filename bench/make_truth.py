import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import cleanskel
import fullbody
import video2bvh as v

FPS = 30.0
SECONDS = 6.0


def build(seconds=SECONDS, fps=FPS):
    joints, rot, pos, blend, names = cleanskel.make(seconds, fps)
    n = len(pos)
    t = np.arange(n) / fps
    w = lambda p: 2 * np.pi * t / p
    ease = lambda p, ph=0.0: 0.5 - 0.5 * np.cos(w(p) + ph)
    rot["Hips"][:, 2] = 14 * np.sin(w(6))
    rot["Chest"][:, 2] = 16 * np.sin(w(4))
    rot["Chest"][:, 1] = 8 * np.sin(w(5))
    rot["Head"][:, 2] = 28 * np.sin(w(3))
    rot["Head"][:, 1] = 10 * np.sin(w(2.5))
    pos[:, 0] += 0.03 * np.sin(w(6))
    step = np.clip(np.sin(w(3)), 0, None)
    ctl = {
        "arm_L_abd": 70 * ease(6), "arm_L_fwd": 55 * np.sin(w(6)), "arm_L_elbow": 70 * ease(3),
        "arm_R_abd": 25 * np.sin(w(4)) + 10, "arm_R_fwd": 70 * ease(5), "arm_R_elbow": 90 * ease(2.5),
        "foot_L_z": 0.18 * step, "foot_L_y": 0.09 * step ** 2, "foot_L_pitch": -15 * step,
        "foot_R_x": -0.06 * np.clip(np.sin(w(4) + 1), 0, None),
        "curl_L": 0.6 * ease(3), "curl_R": 0.6 * ease(2),
    }
    fullbody.solve(joints, rot, pos, ctl)
    return joints, rot, pos, blend, names


def main(out=None):
    out = out or os.path.join(HERE, "out", "truth.bvh")
    joints, rot, pos, blend, names = build()
    files = v.export(out, joints, rot, pos, FPS, "human", None, False, blend, names, None)
    print(files[0], len(pos))


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else None)
