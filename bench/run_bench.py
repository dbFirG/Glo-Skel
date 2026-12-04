import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import formats
import video2bvh as v

OUT = os.path.join(HERE, "out")
CAMS = {"front": 0, "q45": 45, "side": 90, "high": 0, "static": 0}
BONES = {
    "head": ("Chest", "Head"),
    "L upper arm": ("LArm", "LForeArm"), "L forearm": ("LForeArm", "LHand"),
    "R upper arm": ("RArm", "RForeArm"), "R forearm": ("RForeArm", "RHand"),
    "L thigh": ("LUpLeg", "LLeg"), "L shin": ("LLeg", "LFoot"),
    "R thigh": ("RUpLeg", "RLeg"), "R shin": ("RLeg", "RFoot"),
}


def load(path):
    joints, data, dt = formats.parse_bvh(path)
    n, nj = len(data), len(joints)
    col, rot, root = 0, [], None
    for j in joints:
        ch = j["chan"]
        if any(c.endswith("position") for c in ch):
            root = data[:, col:col + 3]
            col += 3
        ang = data[:, col:col + 3]
        col += 3
        order = "".join(c[0] for c in ch if c.endswith("rotation"))
        rot.append(np.array([v.matrix_order(a, order) for a in ang]))
    names = [j["name"] for j in joints]
    pos = np.zeros((n, nj, 3))
    wr = np.zeros((n, nj, 3, 3))
    for f in range(n):
        for i, j in enumerate(joints):
            off = np.array(j["offset"])
            if j["parent"] < 0:
                wr[f, i] = rot[i][f]
                pos[f, i] = root[f] + off
            else:
                p = j["parent"]
                wr[f, i] = wr[f, p] @ rot[i][f]
                pos[f, i] = pos[f, p] + wr[f, p] @ off
    return {k: i for i, k in enumerate(names)}, pos, wr, dt


def unit(a):
    return a / (np.linalg.norm(a, axis=-1, keepdims=True) + 1e-9)


def angle(a, b):
    return np.degrees(np.arccos(np.clip((unit(a) * unit(b)).sum(-1), -1, 1)))


def facing(wr, idx):
    return wr[:, idx["Hips"]] @ np.array([0.0, 0, 1])


def evaluate(truth, res, cam_yaw):
    ti, tp, tw, _ = truth
    ri, rp, rw, _ = res
    n = min(len(tp), len(rp))
    out = {}
    for name, (a, b) in BONES.items():
        if a not in ri or b not in ri:
            continue
        tv = tp[:n, ti[b]] - tp[:n, ti[a]]
        rv = rp[:n, ri[b]] - rp[:n, ri[a]]
        tvl = np.einsum("nji,nj->ni", tw[:n, ti["Hips"]], tv)
        rvl = np.einsum("nji,nj->ni", rw[:n, ri["Hips"]], rv)
        out[name] = float(angle(tvl, rvl).mean())
    tf, rf = facing(tw[:n], ti), facing(rw[:n], ri)
    best = None
    for sgn in (1, -1):
        c, s = np.cos(np.radians(sgn * cam_yaw)), np.sin(np.radians(sgn * cam_yaw))
        R = np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]])
        e = float(angle(tf @ R.T, rf).mean())
        best = e if best is None else min(best, e)
    out["facing"] = best

    def flex(p, i, a, b, c):
        return angle(p[:n, i[a]] - p[:n, i[b]], p[:n, i[c]] - p[:n, i[b]])

    for s in "LR":
        for nm, (a, b, c) in (("elbow", (s + "Arm", s + "ForeArm", s + "Hand")), ("knee", (s + "UpLeg", s + "Leg", s + "Foot"))):
            if all(x in ri for x in (a, b, c)):
                out[f"{s} {nm} bend"] = float(np.abs(flex(tp, ti, a, b, c) - flex(rp, ri, a, b, c)).mean())
    return out


def main():
    truth = load(os.path.join(OUT, "truth.bvh"))
    table = {}
    for cam, yaw in CAMS.items():
        p = os.path.join(OUT, f"res_{cam}.bvh")
        if os.path.exists(p):
            table[cam] = evaluate(truth, load(p), yaw)
    keys = list(next(iter(table.values())).keys())
    print(f"{'error, degrees':<16}" + "".join(f"{c:>8}" for c in table))
    for k in keys:
        print(f"{k:<16}" + "".join(f"{table[c].get(k, float('nan')):8.1f}" for c in table))
    groups = {"arms": [k for k in keys if "arm" in k and "bend" not in k], "legs": [k for k in keys if ("thigh" in k or "shin" in k)],
              "head": ["head"]}
    print()
    for g, ks in groups.items():
        print(f"{g:<16}" + "".join(f"{np.mean([table[c][k] for k in ks if k in table[c]]):8.1f}" for c in table))
    json.dump(table, open(os.path.join(OUT, "bench_result.json"), "w"), indent=1)


if __name__ == "__main__":
    main()
