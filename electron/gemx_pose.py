import json

import numpy as np

MP = {
    "ls": 11, "rs": 12, "le": 13, "re": 14, "lw": 15, "rw": 16, "lp": 17, "rp": 18, "li": 19, "ri": 20, "lt": 21, "rt": 22,
    "lh": 23, "rh": 24, "lk": 25, "rk": 26, "la": 27, "ra": 28, "lhl": 29, "rhl": 30, "lf": 31, "rf": 32,
}


def unit(v):
    n = np.linalg.norm(v, axis=-1, keepdims=True)
    return v / np.maximum(n, 1e-9)


def landmarks(J, names):
    if len(names) == J.shape[1] + 1:
        names = names[1:]
    ix = {n: i for i, n in enumerate(names)}
    g = lambda n: J[:, ix[n]]
    T = len(J)
    out = np.zeros((T, 33, 3))
    eye_l, eye_r, head, tip = g("LeftEye"), g("RightEye"), g("Head"), g("HeadEnd")
    eye_m = (eye_l + eye_r) / 2
    up = unit(tip - head)
    side = unit(eye_l - eye_r)
    fwd = eye_m - head
    fwd = unit(fwd - (fwd * up).sum(-1, keepdims=True) * up)
    nose = eye_m - up * 0.035 + fwd * 0.03
    out[:, 0] = nose
    for k in (1, 2, 3):
        out[:, k] = eye_l
    for k in (4, 5, 6):
        out[:, k] = eye_r
    out[:, 7] = head + side * 0.075 - fwd * 0.02
    out[:, 8] = head - side * 0.075 - fwd * 0.02
    out[:, 9] = nose - up * 0.04 + side * 0.02
    out[:, 10] = nose - up * 0.04 - side * 0.02
    for s, p in (("L", "l"), ("R", "r")):
        side_name = "Left" if s == "L" else "Right"
        out[:, MP[p + "s"]] = g(side_name + "Arm")
        out[:, MP[p + "e"]] = g(side_name + "ForeArm")
        out[:, MP[p + "w"]] = g(side_name + "Hand")
        out[:, MP[p + "p"]] = g(side_name + "HandPinky1")
        out[:, MP[p + "i"]] = g(side_name + "HandIndex1")
        out[:, MP[p + "t"]] = g(side_name + "HandThumb2")
        out[:, MP[p + "h"]] = g(side_name + "Leg")
        out[:, MP[p + "k"]] = g(side_name + "Shin")
        ankle, toe = g(side_name + "Foot"), g(side_name + "ToeBase")
        out[:, MP[p + "a"]] = ankle
        out[:, MP[p + "hl"]] = ankle + (ankle - toe) * 0.45 + np.array([0.0, 0.02, 0.0])
        out[:, MP[p + "f"]] = g(side_name + "ToeEnd")
    return out


def build_cache(fk_path, cache_path, apart=None):
    d = np.load(fk_path)
    names = json.loads(str(d["names"]))
    cam = landmarks(d["incam"].astype(np.float64), names)
    K = d["K"][0].astype(np.float64)
    z = np.maximum(cam[..., 2], 1e-3)
    img = np.stack([K[0, 0] * cam[..., 0] / z + K[0, 2], K[1, 1] * cam[..., 1] / z + K[1, 2]], -1)
    mid = (cam[:, MP["lh"]] + cam[:, MP["rh"]]) / 2
    world = cam - mid[:, None, :]
    vis = np.ones((len(cam), 33))
    extra = {"apart": apart} if apart is not None else {}
    np.savez(cache_path, world=world, img=img, fps=30.0, w=float(K[0, 2] * 2), vis=vis, hq=False, **extra)
    return len(cam)
