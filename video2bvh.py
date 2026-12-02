import argparse
import os
import sys

import cv2
import numpy as np

import models

EAR_L, EAR_R = 7, 8
SH_L, SH_R, EL_L, EL_R, WR_L, WR_R = 11, 12, 13, 14, 15, 16
IDX_L, IDX_R = 19, 20
HIP_L, HIP_R, KN_L, KN_R, AN_L, AN_R = 23, 24, 25, 26, 27, 28
HEEL_L, HEEL_R, TOE_L, TOE_R = 29, 30, 31, 32


def extract(video):
    import mediapipe as mp
    from mediapipe.tasks import python as mpp
    from mediapipe.tasks.python import vision

    opts = vision.PoseLandmarkerOptions(
        base_options=mpp.BaseOptions(model_asset_buffer=open(models.require("pose"), "rb").read()),
        running_mode=vision.RunningMode.VIDEO)
    cap = cv2.VideoCapture(video)
    if not cap.isOpened():
        sys.exit(f"Cannot open video: {video}")
    fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
    w, h = cap.get(cv2.CAP_PROP_FRAME_WIDTH), cap.get(cv2.CAP_PROP_FRAME_HEIGHT)
    world, img = [], []
    i = 0
    with vision.PoseLandmarker.create_from_options(opts) as lm:
        while True:
            ok, frame = cap.read()
            if not ok:
                break
            rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            res = lm.detect_for_video(mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb),
                                      int(i * 1000 / fps))
            vis = res.pose_landmarks and min(res.pose_landmarks[0][k].visibility
                                             for k in (SH_L, SH_R, HIP_L, HIP_R, KN_L, KN_R, AN_L, AN_R))
            if res.pose_world_landmarks and vis > 0.5:
                world.append([[p.x, p.y, p.z] for p in res.pose_world_landmarks[0]])
                img.append([[p.x * w, p.y * h] for p in res.pose_landmarks[0]])
            else:
                world.append(np.full((33, 3), np.nan))
                img.append(np.full((33, 2), np.nan))
            i += 1
            if i % 50 == 0:
                print(f"  frame {i}", end="\r")
    cap.release()
    world, img = np.array(world, float), np.array(img, float)
    if len(world) == 0 or np.isnan(world).all():
        sys.exit("No person detected in the video.")
    return world, img, fps, w


def fill_nan(a):
    flat = a.reshape(len(a), -1)
    t = np.arange(len(a))
    for c in range(flat.shape[1]):
        bad = np.isnan(flat[:, c])
        if bad.any():
            flat[bad, c] = np.interp(t[bad], t[~bad], flat[~bad, c])
    return flat.reshape(a.shape)


def smooth(a, sigma):
    if sigma <= 0 or len(a) < 3:
        return a
    r = int(sigma * 3) + 1
    k = np.exp(-0.5 * (np.arange(-r, r + 1) / sigma) ** 2)
    k /= k.sum()
    flat = a.reshape(len(a), -1)
    pad = np.pad(flat, ((r, r), (0, 0)), mode="edge")
    out = np.stack([np.convolve(pad[:, c], k, mode="valid") for c in range(flat.shape[1])], 1)
    return out.reshape(a.shape)


def norm(v):
    return v / (np.linalg.norm(v) + 1e-9)


def basis(x, y):
    x = norm(x)
    z = norm(np.cross(x, y))
    return np.stack([x, np.cross(z, x), z], 1)


def swing(a, b):
    a, b = norm(a), norm(b)
    v, c = np.cross(a, b), float(np.dot(a, b))
    if c < -0.99999:
        p = norm(np.cross(a, [1, 0, 0]) if abs(a[0]) < 0.9 else np.cross(a, [0, 1, 0]))
        return 2 * np.outer(p, p) - np.eye(3)
    vx = np.array([[0, -v[2], v[1]], [v[2], 0, -v[0]], [-v[1], v[0], 0]])
    return np.eye(3) + vx + vx @ vx / (1 + c)


def euler_zxy(R):
    x = np.arcsin(np.clip(R[2, 1], -1, 1))
    z = np.arctan2(-R[0, 1], R[1, 1])
    y = np.arctan2(-R[2, 0], R[2, 2])
    return np.degrees([z, x, y])


def foot_lock_motion(rel, fy, hy):
    ground = fy.min(1)
    g_rel = ground - hy
    lo = np.percentile(g_rel, 5)
    air = np.clip((g_rel - lo) / (0.25 * abs(lo) + 1e-6), 0, 1)
    tol = 0.1 * abs(lo) + 1e-6
    w = np.exp(-(((fy - ground[:, None]) / tol) ** 2)) * (1 - air)[:, None]
    vel = np.gradient(rel, axis=0)
    den = w.sum(1)
    v = -(w[..., None] * vel).sum(1) / np.maximum(den, 1e-6)[:, None]
    v[den < 0.2] = np.nan
    v = smooth(fill_nan(v), 1.5)
    pos = np.cumsum(v, axis=0)
    return pos - pos[0]


def make_loop(rot, pos, fps, min_sec=1.0):
    R = {j: np.degrees(np.unwrap(np.radians(r), axis=0)) for j, r in rot.items()}
    n = len(pos)
    feat = np.concatenate([R[j] for j in R] + [pos[:, 1:2] * 100], 1)
    feat = np.concatenate([feat, 3 * np.gradient(feat, axis=0)], 1)
    sq = (feat ** 2).sum(1)
    D = sq[:, None] + sq[None, :] - 2 * feat @ feat.T
    min_len = max(4, min(int(min_sec * fps), n // 2))
    D[np.tril_indices(n, min_len - 1)] = np.inf
    speed = np.linalg.norm(np.gradient(feat[:, : feat.shape[1] // 2], axis=0), axis=1)
    cs = np.concatenate([[0], np.cumsum(speed)])
    mean_speed = (cs[None, 1:] - cs[:-1, None]) / np.maximum(np.arange(n)[None, :] - np.arange(n)[:, None], 1)
    D[mean_speed < 0.5 * np.percentile(speed, 75)] = np.inf
    s, e = np.unravel_index(np.argmin(D), D.shape)
    k = min(max(3, (e - s) // 8), e - s - 1)
    wrap = lambda d: (d + 180) % 360 - 180
    out = {}
    for j, r in R.items():
        r = r[: e + 1].copy()
        delta = wrap(r[s] - r[e])
        r[e - k + 1: e + 1] += delta * (np.arange(1, k + 1) / k)[:, None]
        out[j] = r[s:e]
    p = pos[: e + 1].copy()
    p[e - k + 1: e + 1, 1] += (p[s, 1] - p[e, 1]) * np.arange(1, k + 1) / k
    return out, p[s:e], int(s), int(e)


def despike(r, w=5, sigma=1.0):
    r = np.degrees(np.unwrap(np.radians(r), axis=0))
    p = np.pad(r, ((w // 2, w // 2), (0, 0)), mode="edge")
    return smooth(np.median(np.stack([p[i:i + len(r)] for i in range(w)]), axis=0), sigma)


def add_plus(joints, plus, names, k, hair):
    fns = []
    X, Y, Z = np.array([1., 0, 0]), np.array([0., 1, 0]), np.array([0., 0, 1])
    flip = np.array([1., -1, -1])
    fingers = {"Thumb": (1, 2, 3, 4), "Index": (5, 6, 7, 8), "Middle": (9, 10, 11, 12),
               "Ring": (13, 14, 15, 16), "Pinky": (17, 18, 19, 20)}
    for s, sg, key in (("L", 1, "HL"), ("R", -1, "HR")):
        if plus.get(key) is None:
            continue
        H = plus[key] * flip
        fw = H[:, 9] - H[:, 0]
        fw /= np.linalg.norm(fw, axis=1, keepdims=True) + 1e-9
        ix = H[:, 5] - H[:, 17]
        ix /= np.linalg.norm(ix, axis=1, keepdims=True) + 1e-9
        up = np.cross(ix, fw) if sg == 1 else np.cross(fw, ix)
        up -= (up * fw).sum(1, keepdims=True) * fw
        up /= np.linalg.norm(up, axis=1, keepdims=True) + 1e-9
        B = np.stack([fw, up, np.cross(fw, up)], axis=2)
        Brest = np.diag([sg, 1., sg])
        Lm = np.median(np.einsum("nji,nkj->nki", B, H - H[:, :1]), axis=0)
        Ghand = B @ Brest.T
        wrist = f"{s}Hand"
        joints[wrist] = (joints[wrist][0], joints[wrist][1], None)
        chains = []
        for fname, idx in fingers.items():
            prev, pi = wrist, 0
            for j in range(3):
                name, a, b = f"{s}{fname}{j + 1}", idx[j], idx[j + 1]
                end = Brest @ (Lm[b] - Lm[a]) if j == 2 else None
                joints[name] = (prev, Brest @ (Lm[a] - Lm[pi]), end)
                chains.append((name, prev, a, b, Brest @ norm(Lm[b] - Lm[a])))
                prev, pi = name, a

        def fn(fr, G, rot, s=s, H=H, Gh=Ghand, chains=chains):
            G[f"{s}Hand"] = Gh[fr]
            rot[f"{s}Hand"][fr] = euler_zxy(G[f"{s}ForeArm"].T @ Gh[fr])
            for name, parent, a, b, rest in chains:
                loc = swing(rest, G[parent].T @ (H[fr, b] - H[fr, a]))
                G[name] = G[parent] @ loc
                rot[name][fr] = euler_zxy(loc)
        fns.append(fn)

    if plus.get("blend") is not None:
        bl = plus["blend"]
        col = {nm: i for i, nm in enumerate(names)}
        g = lambda fr, nm: bl[fr, col[nm]] if nm in col else 0.0
        joints["Jaw"] = ("Head", -Y * .01 * k, np.array([0, -.09, .08]) * k)
        for s, sg in (("L", 1), ("R", -1)):
            joints[f"Eye{s}"] = ("Head", np.array([sg * .032, .03, .085]) * k, Z * .03 * k)

        def face(fr, G, rot):
            rot["Jaw"][fr] = [0, 28 * g(fr, "jawOpen"), 0]
            for s, sg, n_ in (("L", 1, "Left"), ("R", -1, "Right")):
                yaw = sg * 30 * (g(fr, f"eyeLookOut{n_}") - g(fr, f"eyeLookIn{n_}"))
                pitch = 25 * (g(fr, f"eyeLookDown{n_}") - g(fr, f"eyeLookUp{n_}"))
                rot[f"Eye{s}"][fr] = [0, pitch, yaw]
        fns.append(face)

    if hair:
        for nm, base in (("Front", (0, .12, .09)), ("Left", (.08, .08, 0)), ("Right", (-.08, .08, 0)),
                         ("Back", (0, .1, -.09))):
            prev = "Head"
            for j in range(3):
                name = f"Hair{nm}{j + 1}"
                joints[name] = (prev, np.array(base if j == 0 else (0, -.06, 0)) * k,
                                -Y * .06 * k if j == 2 else None)
                prev = name
    return fns


def build(world, img, width, foot_lock=False, plus=None, names=None, hair=False):
    n = len(world)
    P = world.copy()
    P[..., 1] *= -1
    P[..., 2] *= -1
    mid = lambda f, a, b: (P[f, a] + P[f, b]) / 2

    def med(fn):
        return float(np.median([fn(f) for f in range(n)]))
    L = lambda a, b: (lambda f: np.linalg.norm(P[f, a] - P[f, b]))
    ln = {
        "sw": med(L(SH_L, SH_R)), "hw": med(L(HIP_L, HIP_R)),
        "torso": med(lambda f: np.linalg.norm(mid(f, SH_L, SH_R) - mid(f, HIP_L, HIP_R))),
        "neck": med(lambda f: np.linalg.norm(mid(f, EAR_L, EAR_R) - mid(f, SH_L, SH_R))),
        "uarm": (med(L(SH_L, EL_L)) + med(L(SH_R, EL_R))) / 2,
        "farm": (med(L(EL_L, WR_L)) + med(L(EL_R, WR_R))) / 2,
        "hand": (med(L(WR_L, IDX_L)) + med(L(WR_R, IDX_R))) / 2,
        "thigh": (med(L(HIP_L, KN_L)) + med(L(HIP_R, KN_R))) / 2,
        "shin": (med(L(KN_L, AN_L)) + med(L(KN_R, AN_R))) / 2,
        "foot": (med(L(AN_L, TOE_L)) + med(L(AN_R, TOE_R))) / 2,
    }
    ln["head"] = ln["neck"] * 1.2

    X, Y, Z = np.array([1., 0, 0]), np.array([0., 1, 0]), np.array([0., 0, 1])
    joints = {"Hips": (None, 0 * X, None),
              "Chest": ("Hips", Y * ln["torso"], None),
              "Head": ("Chest", Y * ln["neck"], Y * ln["head"])}
    for s, sg in (("L", 1), ("R", -1)):
        joints.update({
            f"{s}Arm": ("Chest", X * sg * ln["sw"] / 2, None),
            f"{s}ForeArm": (f"{s}Arm", X * sg * ln["uarm"], None),
            f"{s}Hand": (f"{s}ForeArm", X * sg * ln["farm"], X * sg * ln["hand"]),
            f"{s}UpLeg": ("Hips", X * sg * ln["hw"] / 2, None),
            f"{s}Leg": (f"{s}UpLeg", -Y * ln["thigh"], None),
            f"{s}Foot": (f"{s}Leg", -Y * ln["shin"], Z * ln["foot"]),
        })

    extra = add_plus(joints, plus, names, med(L(EAR_L, EAR_R)) / 0.15, hair) if plus is not None else []

    rot = {j: np.zeros((n, 3)) for j in joints}
    for f in range(n):
        hip_c, sh_c, ear_c = mid(f, HIP_L, HIP_R), mid(f, SH_L, SH_R), mid(f, EAR_L, EAR_R)
        G = {}
        G["Hips"] = basis(P[f, HIP_L] - P[f, HIP_R], sh_c - hip_c)
        G["Chest"] = basis(P[f, SH_L] - P[f, SH_R], ear_c - hip_c)
        G["Head"] = basis(P[f, EAR_L] - P[f, EAR_R], ear_c - sh_c)
        rot["Hips"][f] = euler_zxy(G["Hips"])
        rot["Chest"][f] = euler_zxy(G["Hips"].T @ G["Chest"])
        rot["Head"][f] = euler_zxy(G["Chest"].T @ G["Head"])
        for s, sg, sh, el, wr, ix, hp, kn, an, to in (
                ("L", 1, SH_L, EL_L, WR_L, IDX_L, HIP_L, KN_L, AN_L, TOE_L),
                ("R", -1, SH_R, EL_R, WR_R, IDX_R, HIP_R, KN_R, AN_R, TOE_R)):
            for name, parent, a, b, rest in (
                    (f"{s}Arm", "Chest", sh, el, X * sg), (f"{s}ForeArm", f"{s}Arm", el, wr, X * sg),
                    (f"{s}Hand", f"{s}ForeArm", wr, ix, X * sg),
                    (f"{s}UpLeg", "Hips", hp, kn, -Y), (f"{s}Leg", f"{s}UpLeg", kn, an, -Y),
                    (f"{s}Foot", f"{s}Leg", an, to, Z)):
                d_local = G[parent].T @ (P[f, b] - P[f, a])
                loc = swing(rest, d_local)
                G[name] = G[parent] @ loc
                rot[name][f] = euler_zxy(loc)
        for fn in extra:
            fn(f, G, rot)

    himg = (img[:, HIP_L] + img[:, HIP_R]) / 2
    simg = (img[:, SH_L] + img[:, SH_R]) / 2
    torso_px = smooth(np.maximum(np.linalg.norm(simg - himg, axis=1), 1e-3), 5)
    focal = 0.87 * width
    depth = focal * ln["torso"] / torso_px
    pos = np.zeros((n, 3))
    pos[:, 0] = (himg[:, 0] - width / 2) * depth / focal
    pos[:, 0] -= pos[0, 0]
    pos[:, 2] = depth[0] - depth
    bob = -(himg[:, 1] - smooth(himg[:, 1], 15)) * depth / focal
    pos[:, 1] = ln["thigh"] + ln["shin"] + bob
    if foot_lock:
        hc = (P[:, HIP_L] + P[:, HIP_R]) / 2
        feet = [[AN_L, HEEL_L, TOE_L], [AN_R, HEEL_R, TOE_R]]
        rel = np.stack([P[:, f[0]][:, [0, 2]] - hc[:, [0, 2]] for f in feet], 1)
        fy = np.stack([P[:, f, 1].min(1) for f in feet], 1)
        pos[:, [0, 2]] = foot_lock_motion(rel, fy, hc[:, 1])
    for j in joints:
        if j[0] in "LR" and any(t in j for t in ("Hand", "Thumb", "Index", "Middle", "Ring", "Pinky")):
            rot[j] = despike(rot[j])
    return joints, rot, pos


def write_bvh(path, joints, rot, pos, fps):
    for j, r in rot.items():
        rot[j] = np.degrees(np.unwrap(np.radians(r), axis=0))
    children = {}
    for j, (p, _, _) in joints.items():
        children.setdefault(p, []).append(j)
    out = ["HIERARCHY"]

    def emit(j, depth):
        ind = "  " * depth
        _, off, end = joints[j]
        out.append(f"{ind}{'ROOT' if depth == 0 else 'JOINT'} {j}")
        out.append(ind + "{")
        out.append(f"{ind}  OFFSET {off[0]:.5f} {off[1]:.5f} {off[2]:.5f}")
        ch = "Xposition Yposition Zposition " if depth == 0 else ""
        out.append(f"{ind}  CHANNELS {6 if depth == 0 else 3} {ch}Zrotation Xrotation Yrotation")
        for c in children.get(j, []):
            emit(c, depth + 1)
        if end is not None:
            out.extend([f"{ind}  End Site", f"{ind}  {{",
                        f"{ind}    OFFSET {end[0]:.5f} {end[1]:.5f} {end[2]:.5f}", f"{ind}  }}"])
        out.append(ind + "}")

    emit("Hips", 0)
    order = []

    def walk(j):
        order.append(j)
        for c in children.get(j, []):
            walk(c)
    walk("Hips")
    n = len(pos)
    out += ["MOTION", f"Frames: {n}", f"Frame Time: {1 / fps:.6f}"]
    for f in range(n):
        vals = list(pos[f])
        for j in order:
            vals += list(rot[j][f])
        out.append(" ".join(f"{v:.4f}" for v in vals))
    with open(path, "w", newline="\n") as fh:
        fh.write("\n".join(out) + "\n")


def convert(video, out=None, sigma=1.5, lock_x=False, lock_z=False, lock_bob=False,
            start=0.0, end=0.0, out_fps=0.0, loop=False, foot_lock=False, plus=False, hair=False,
            parts=None, split=False):
    out = out or os.path.splitext(video)[0] + ".bvh"
    cache = video + ".pose.npz"
    if os.path.exists(cache) and os.path.getmtime(cache) >= os.path.getmtime(video):
        d = np.load(cache)
        world, img, fps, w = d["world"], d["img"], float(d["fps"]), float(d["w"])
    else:
        world, img, fps, w = extract(video)
        np.savez(cache, world=world, img=img, fps=fps, w=w)
    world, img = smooth(fill_nan(world), sigma), smooth(fill_nan(img), sigma)
    s, e = int(start * fps), int(end * fps) if end > 0 else len(world)
    world, img = world[s:e], img[s:e]
    if len(world) < 3:
        sys.exit("Пустой отрезок: проверьте начало/конец.")
    extra, names = None, None
    if plus:
        import human_plus
        HL, HR, blend, names, _ = human_plus.load_plus(video)
        extra = human_plus.prepare(HL, HR, blend, sigma, s, e)
    joints, rot, pos = build(world, img, w, foot_lock, extra, names, hair)
    blend = extra["blend"] if extra else None
    if out_fps and abs(out_fps - fps) > 1e-6:
        t_old = np.arange(len(pos)) / fps
        t_new = np.arange(0, t_old[-1] + 1e-9, 1 / out_fps)
        rs = lambda a: np.stack([np.interp(t_new, t_old, a[:, c]) for c in range(a.shape[1])], 1)
        rot = {j: rs(np.degrees(np.unwrap(np.radians(r), axis=0))) for j, r in rot.items()}
        blend = rs(blend) if blend is not None else None
        pos, fps = rs(pos), float(out_fps)
    if lock_x:
        pos[:, 0] = 0
    if lock_z:
        pos[:, 2] = 0
    if lock_bob:
        pos[:, 1] = pos[:, 1].mean()
    if loop:
        pos[:, [0, 2]] = 0
        rot, pos, ls, le = make_loop(rot, pos, fps)
        blend = blend[ls:le] if blend is not None else None
    files = export(out, joints, rot, pos, fps, "human", parts, split, blend, names)
    return files[0], len(pos), fps, files


def export(out, joints, rot, pos, fps, kind, keys, split, blend=None, names=None):
    import json
    import parts as P
    files = []
    for path, ks in P.files_for(out, kind, keys, split):
        j, r = (joints, rot) if ks is None else P.cut(joints, rot, kind, ks)
        write_bvh(path, j, r, pos, fps)
        files.append(path)
        if blend is not None and (ks is None or "face" in ks):
            with open(path + ".blendshapes.json", "w", encoding="utf8") as fh:
                json.dump({"fps": fps, "names": names, "frames": np.round(blend, 3).tolist()}, fh)
    return files


def main():
    ap = argparse.ArgumentParser(description="Video -> BVH skeleton for Blender (run tui.py for a menu)")
    ap.add_argument("video")
    ap.add_argument("output", nargs="?")
    ap.add_argument("--smooth", type=float, default=1.5, help="Gaussian smoothing sigma in frames (0 = off)")
    ap.add_argument("--in-place", action="store_true", help="lock sideways and forward movement (treadmill run)")
    ap.add_argument("--lock-x", action="store_true")
    ap.add_argument("--lock-z", action="store_true")
    ap.add_argument("--lock-bob", action="store_true", help="remove vertical bounce of the root")
    ap.add_argument("--start", type=float, default=0.0, help="trim: start, seconds")
    ap.add_argument("--end", type=float, default=0.0, help="trim: end, seconds (0 = to the end)")
    ap.add_argument("--fps", type=float, default=0.0, help="output frame rate (0 = same as video)")
    ap.add_argument("--loop", action="store_true", help="make a seamless loop (plays in place)")
    ap.add_argument("--foot-lock", action="store_true", help="derive travel from planted feet: no foot sliding")
    ap.add_argument("--plus", action="store_true", help="enhanced skeleton: fingers, jaw, eyes (+ blendshapes json)")
    ap.add_argument("--hair", action="store_true", help="with --plus: add empty hair bone chains")
    ap.add_argument("--parts", default="", help="comma list: face,hair,torso,armL,handL,armR,handR,legL,legR")
    ap.add_argument("--split", action="store_true", help="with --parts: a separate file for each part")
    a = ap.parse_args()
    out, n, fps, files = convert(a.video, a.output, a.smooth, a.lock_x or a.in_place, a.lock_z or a.in_place,
                                 a.lock_bob, a.start, a.end, a.fps, a.loop, a.foot_lock, a.plus, a.hair,
                                 [p for p in a.parts.split(",") if p], a.split)
    print(f"\nSaved {', '.join(files)}: {n} frames @ {fps:.1f} fps")


if __name__ == "__main__":
    main()
