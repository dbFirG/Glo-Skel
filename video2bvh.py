import argparse
import os
import sys

import cv2
import numpy as np

import models
import paths
import props
import visibility

LAST_REPORT = {"life": [], "absent": [], "partial": [], "foot_lock": None, "cloud": None, "people": 1}
LAST_FILL = {}

EAR_L, EAR_R = 7, 8
SH_L, SH_R, EL_L, EL_R, WR_L, WR_R = 11, 12, 13, 14, 15, 16
IDX_L, IDX_R = 19, 20
HIP_L, HIP_R, KN_L, KN_R, AN_L, AN_R = 23, 24, 25, 26, 27, 28
HEEL_L, HEEL_R, TOE_L, TOE_R = 29, 30, 31, 32


FLIP = list(range(33))
for _a, _b in [(1, 4), (2, 5), (3, 6), (7, 8), (9, 10), (11, 12), (13, 14), (15, 16), (17, 18), (19, 20), (21, 22),
               (23, 24), (25, 26), (27, 28), (29, 30), (31, 32)]:
    FLIP[_a], FLIP[_b] = _b, _a


LR_IDS = list(range(11, 33))
TORSO = [SH_L, SH_R, HIP_L, HIP_R]


def gap(a, b):
    s = np.linalg.norm(a[SH_L] - a[SH_R]) + np.linalg.norm(a[SH_L] - a[HIP_L]) + 1e-6
    d = np.linalg.norm(a - b, axis=1)
    return float(np.mean(d[LR_IDS]) + 3 * np.mean(d[TORSO])) / s


def swapped(a, b):
    return gap(a, b[FLIP]) < gap(a, b)


APART = 1.5
ALL_PEOPLE = -1


def turned(world, img, vis):
    """Seen from behind instead of from the front: left and right trade places and so do near and far."""
    return world[FLIP] * np.array([1.0, 1.0, -1.0]), img[FLIP], vis[FLIP]


def unflip(world, img, vis, prior=1e-3, jump=0.7):
    """The detector sometimes reads a person as seen from behind for a few frames: left and right trade places.
    The labelling that moves least from frame to frame wins; which way round it goes is what most frames of
    that stretch said. A missing frame or a jump that neither labelling explains (a fast spin) ends the stretch,
    since nothing then tells a real turn from a misread."""
    ok = np.where(np.isfinite(img).all(axis=(1, 2)) & np.isfinite(world).all(axis=(1, 2)))[0]
    if len(ok) < 3:
        return world, img, vis
    world, img0, vis = world.copy(), img, vis.copy()
    img = img.copy()
    runs, cur, steps = [], [ok[0]], []
    for i, j in zip(ok[:-1], ok[1:]):
        a, b = img0[i], img0[j]
        step = np.array([[gap(a, b), gap(a, b[FLIP])], [gap(a[FLIP], b), gap(a[FLIP], b[FLIP])]])
        if j - i > 1 or step.min() > jump:
            runs.append((cur, steps))
            cur, steps = [j], []
            continue
        steps.append(step)
        cur.append(j)
    runs.append((cur, steps))
    for frames, steps in runs:
        cost = np.array([0.0, prior])
        back = []
        for step in steps:
            tot = cost[:, None] + step
            back.append(tot.argmin(0))
            cost = tot.min(0) + np.array([0.0, prior])
        s = int(cost.argmin())
        state = [s]
        for bk in reversed(back):
            s = int(bk[s])
            state.append(s)
        state = np.array(state[::-1])
        if state.mean() > 0.5:
            state = 1 - state
        for f, s in zip(frames, state):
            if s:
                world[f], img[f], vis[f] = turned(world[f], img0[f], vis[f])
    return world, img, vis


def pose_of(res, w, h, mirrored=False):
    vis = res.pose_landmarks and min(res.pose_landmarks[0][k].visibility for k in (SH_L, SH_R))
    if not (res.pose_world_landmarks and vis > 0.5):
        return None
    world = np.array([[p.x, p.y, p.z] for p in res.pose_world_landmarks[0]])
    img = np.array([[p.x * w, p.y * h] for p in res.pose_landmarks[0]])
    seen = np.array([p.visibility for p in res.pose_landmarks[0]])
    if mirrored:
        world = world[FLIP] * np.array([-1.0, 1.0, 1.0])
        img = img[FLIP]
        img[:, 0] = w - img[:, 0]
        seen = seen[FLIP]
    return world, img, seen


IMAGE_EXTS = (".jpg", ".jpeg", ".png", ".webp", ".bmp")
PHOTO_FRAMES = 30


def is_photo(path):
    return os.path.splitext(path)[1].lower() in IMAGE_EXTS


def still(a):
    ok = np.isfinite(a).all(axis=tuple(range(1, a.ndim)))
    i = int(np.argmax(ok)) if ok.any() else 0
    return np.repeat(a[i:i + 1], len(a), 0)


def photo_clip(path):
    """A photo as a one-second still clip, so the whole pipeline can treat it like a video (a held pose)."""
    import people
    out = os.path.join(people.cache_dir(path), os.path.splitext(os.path.basename(path))[0] + ".photo.mp4")
    if os.path.exists(out) and os.path.getmtime(out) >= os.path.getmtime(path):
        return out
    img = cv2.imdecode(np.fromfile(path, np.uint8), cv2.IMREAD_COLOR)
    if img is None:
        sys.exit(f"Cannot open photo: {path}")
    h, w = img.shape[:2]
    k = min(1.0, 1920 / max(w, h))
    w, h = int(w * k) // 2 * 2, int(h * k) // 2 * 2
    img = cv2.resize(img, (w, h), interpolation=cv2.INTER_AREA)
    vw = cv2.VideoWriter(out, cv2.VideoWriter_fourcc(*"mp4v"), 30.0, (w, h))
    for _ in range(PHOTO_FRAMES):
        vw.write(img)
    vw.release()
    return out


def extract(video, precise=False):
    """precise: each frame is also read mirrored, the two readings are put on the same left/right and averaged.
    Readings further apart than APART (in torso sizes, see gap) are two different poses, not one pose seen twice,
    and their average is neither: then the plain reading is kept. This happens when the body is cut by the frame
    edge and the mirrored reading makes up the missing half."""
    import mediapipe as mp
    from mediapipe.tasks import python as mpp
    from mediapipe.tasks.python import vision

    blob = open(models.require("pose"), "rb").read()
    opts = vision.PoseLandmarkerOptions(base_options=mpp.BaseOptions(model_asset_buffer=blob),
                                        running_mode=vision.RunningMode.VIDEO)
    cap = cv2.VideoCapture(video)
    if not cap.isOpened():
        sys.exit(f"Cannot open video: {video}")
    fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
    w, h = cap.get(cv2.CAP_PROP_FRAME_WIDTH), cap.get(cv2.CAP_PROP_FRAME_HEIGHT)
    world, img, seen = [], [], []
    i = 0
    lm2 = vision.PoseLandmarker.create_from_options(opts) if precise else None
    with vision.PoseLandmarker.create_from_options(opts) as lm:
        while True:
            ok, frame = cap.read()
            if not ok:
                break
            ts = int(i * 1000 / fps)
            rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            res = lm.detect_for_video(mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb), ts)
            got = pose_of(res, w, h)
            if lm2 is not None:
                mirror = lm2.detect_for_video(
                    mp.Image(image_format=mp.ImageFormat.SRGB, data=np.ascontiguousarray(rgb[:, ::-1])), ts)
                other = pose_of(mirror, w, h, True)
                if got and other:
                    if swapped(got[1], other[1]):
                        other = turned(*other)
                    if gap(got[1], other[1]) < APART:
                        got = tuple((a + b) / 2 for a, b in zip(got, other))
                else:
                    got = got or other
            if got:
                world.append(got[0])
                img.append(got[1])
                seen.append(got[2])
            else:
                world.append(np.full((33, 3), np.nan))
                img.append(np.full((33, 2), np.nan))
                seen.append(np.zeros(33))
            i += 1
            if i % 50 == 0:
                print(f"  frame {i}", end="\r")
    cap.release()
    if lm2 is not None:
        lm2.close()
    world, img = np.array(world, float), np.array(img, float)
    if len(world) == 0 or np.isnan(world).all():
        sys.exit("No person detected in the video (at least both shoulders must be in the frame).")
    return world, img, fps, w, np.array(seen, float)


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


BODY_IDS = [0, 7, 8] + list(range(11, 33))


def fuse_xy(world, img, vis, depth=None):
    W, I = fill_nan(np.array(world, float)), fill_nan(np.array(img, float))
    wt = (vis[:, BODY_IDS] > 0.5).astype(float)
    few = wt.sum(1) < 6
    wt[few] = 1.0
    a, b = I[:, BODY_IDS], W[:, BODY_IDS, :2]
    sw = wt.sum(1, keepdims=True)
    a0 = a - (wt[..., None] * a).sum(1, keepdims=True) / sw[..., None]
    b0 = b - (wt[..., None] * b).sum(1, keepdims=True) / sw[..., None]
    s = (wt[..., None] * a0 * b0).sum((1, 2)) / ((wt[..., None] * a0 * a0).sum((1, 2)) + 1e-12)
    s[few | ~np.isfinite(s) | (s <= 0)] = np.nan
    if np.isnan(s).all():
        return W
    s = smooth(fill_nan(s[:, None]), 5)[:, 0]
    t = (wt[..., None] * (b - s[:, None, None] * a)).sum(1) / sw
    out = W.copy()
    out[..., :2] = s[:, None, None] * I + t[:, None, :]
    if depth is not None:
        import lift3d
        out = lift3d.place(out, s[:, None] * depth)
    return out


def adaptive_smooth(x, sigma, v0=0.15):
    if sigma <= 0 or len(x) < 3:
        return x
    heavy, light = smooth(x, sigma * 5 / 3), smooth(x, sigma * 2 / 3)
    torso = np.linalg.norm((x[:, 11] + x[:, 12]) / 2 - (x[:, 23] + x[:, 24]) / 2, axis=1)
    scale = smooth(np.maximum(torso, 1e-6)[:, None], 10)[:, 0]
    sp = np.zeros(x.shape[:2])
    sp[1:-1] = np.linalg.norm(heavy[2:] - heavy[:-2], axis=-1) / 2
    sp[0], sp[-1] = sp[1], sp[-2]
    a = smooth(np.clip(sp / (v0 * scale[:, None]), 0, 1), 2)[..., None]
    return a * light + (1 - a) * heavy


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


SWING_LIMIT = {"ForeArm": 150, "Leg": 150, "Hand": 110, "Foot": 100}


def cap_swing(a, b, limit):
    """swing(a, b), but never turning more than `limit` degrees: real elbows, knees and wrists do not fold flat,
    and near 180 degrees the axis of the rotation is undefined, which made the Euler angles flip."""
    a, b = norm(a), norm(b)
    ang = np.degrees(np.arccos(np.clip(np.dot(a, b), -1, 1)))
    if ang <= limit:
        return swing(a, b)
    ax = np.cross(a, b)
    if np.linalg.norm(ax) < 1e-6:
        ax = np.cross(a, [0, 1, 0] if abs(a[1]) < 0.9 else [1, 0, 0])
    ax = norm(ax)
    t = np.radians(limit)
    K = np.array([[0, -ax[2], ax[1]], [ax[2], 0, -ax[0]], [-ax[1], ax[0], 0]])
    return np.eye(3) + np.sin(t) * K + (1 - np.cos(t)) * (K @ K)


AXIS = {"X": 0, "Y": 1, "Z": 2}
CHANNEL_ORDER = {"ForeArm": "YZX", "Leg": "XZY", "ArmRoll": "XZY", "UpLegRoll": "YZX"}


def axis_matrix(axis, deg):
    c, sn = np.cos(np.radians(deg)), np.sin(np.radians(deg))
    if axis == "X":
        return np.array([[1, 0, 0], [0, c, -sn], [0, sn, c]])
    if axis == "Y":
        return np.array([[c, 0, sn], [0, 1, 0], [-sn, 0, c]])
    return np.array([[c, -sn, 0], [sn, c, 0], [0, 0, 1]])


def matrix_order(angles, order):
    """Rotation matrix for angles (deg) given in the channel order, first channel = leftmost factor."""
    return axis_matrix(order[0], angles[0]) @ axis_matrix(order[1], angles[1]) @ axis_matrix(order[2], angles[2])


def euler_order(R, order):
    """Inverse of matrix_order: three angles (deg) in the channel order, e.g. 'YZX'."""
    i, j, k = (AXIS[c] for c in order)
    par = 1 if (j - i) % 3 == 1 else -1
    b = np.arcsin(np.clip(par * R[i, k], -1, 1))
    a = np.arctan2(-par * R[j, k], R[k, k])
    g = np.arctan2(-par * R[i, j], R[i, i])
    return np.degrees([a, b, g])


def reorder(rot_zxy, order):
    """(n, 3) angles stored as Z, X, Y -> the same rotations as angles in another channel order."""
    return np.array([euler_order(euler_matrix(e), order) for e in rot_zxy])


def euler_matrix(e):
    return matrix_order([e[0], e[1], e[2]], "ZXY")


def rot_about(axis, angle):
    ax = norm(axis)
    K = np.array([[0, -ax[2], ax[1]], [ax[2], 0, -ax[0]], [-ax[1], ax[0], 0]])
    return np.eye(3) + np.sin(angle) * K + (1 - np.cos(angle)) * (K @ K)


def hinge_angle(loc, d_loc, h_loc, local_axis, weight, prev):
    """Roll (radians) of a bone about its own direction that makes the next joint (elbow / knee) bend about
    `local_axis`. The roll lives in its own joint (ArmRoll / UpLegRoll), so the shoulder and hip keep plain
    swing angles and the elbow / knee turn about one axis only: small, steady Euler angles."""
    v = loc @ local_axis
    d = norm(d_loc)
    rho = np.arctan2(np.dot(np.cross(v, h_loc), d), np.dot(v, h_loc))
    step = (rho - prev + np.pi) % (2 * np.pi) - np.pi
    return prev + weight * step


def euler_zxy(R):
    x = np.arcsin(np.clip(R[2, 1], -1, 1))
    z = np.arctan2(-R[0, 1], R[1, 1])
    y = np.arctan2(-R[2, 0], R[2, 2])
    return np.degrees([z, x, y])


def foot_lock_motion(rel, fy, hy, tolf=0.1, vtolf=None, sharp=1.0, fps=30.0, cover=False):
    ground = fy.min(1)
    g_rel = ground - hy
    lo = np.percentile(g_rel, 5)
    air = np.clip((g_rel - lo) / (0.25 * abs(lo) + 1e-6), 0, 1)
    tol = tolf * abs(lo) + 1e-6
    w = np.exp(-(((fy - ground[:, None]) / tol) ** 2)) * (1 - air)[:, None]
    if vtolf:
        w = w * np.exp(-((np.abs(np.gradient(fy, axis=0)) * fps / (vtolf * abs(lo) + 1e-6)) ** 2))
    w = w ** sharp
    vel = np.gradient(rel, axis=0)
    den = w.sum(1)
    v = -(w[..., None] * vel).sum(1) / np.maximum(den, 1e-6)[:, None]
    v[den < 0.2] = np.nan
    seen = float(np.isfinite(v[:, 0]).mean())
    if not np.isfinite(v).any():
        v = np.zeros_like(v)
    v = smooth(fill_nan(v), 1.5)
    pos = np.cumsum(v, axis=0)
    pos = pos - pos[0]
    return (pos, seen) if cover else pos


def lock_travel(rel, fy, hy, depth_xz, fps, min_cover=0.35):
    """Travel in x and z from the planted feet. Sideways it follows the feet; forward / back the feet only give
    the step-sized motion (their depth scale is weak), the slow trend comes from the apparent body size.
    Returns (pos, used): used is False when too few planted frames were found and the plain estimate is kept."""
    pos, seen = foot_lock_motion(rel, fy, hy, 0.05, 0.3, 1.5, fps, True)
    if seen < min_cover:
        return depth_xz, False
    sig = max(3.0, 0.8 * fps)
    out = pos.copy()
    out[:, 1] = smooth(depth_xz[:, 1:2], sig)[:, 0] + pos[:, 1] - smooth(pos[:, 1:2], sig)[:, 0]
    return out, True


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


def matrix_zxy(e):
    z, x, y = np.radians(e)
    cz, sz, cx, sx, cy, sy = np.cos(z), np.sin(z), np.cos(x), np.sin(x), np.cos(y), np.sin(y)
    Rz = np.array([[cz, -sz, 0], [sz, cz, 0], [0, 0, 1]])
    Rx = np.array([[1, 0, 0], [0, cx, -sx], [0, sx, cx]])
    Ry = np.array([[cy, 0, sy], [0, 1, 0], [-sy, 0, cy]])
    return Rz @ Rx @ Ry


def finger_limits(fname, j, sg):
    """Range of a finger joint in (z, x, y) Euler degrees. The three axes all carry part of the curl, so the limits
    only stop impossible values and never cut a real fist."""
    if fname == "Thumb":
        return np.array([-85., -85, -85]), np.array([85., 85, 85])
    return np.array([-140., -120, -120]), np.array([140., 120, 120])


IDLE_BEND = {"Index": (35., 45, 30), "Middle": (40., 50, 32), "Ring": (45., 55, 35), "Pinky": (50., 58, 38)}
WRIST_LO, WRIST_HI = np.array([-75., -85, -40]), np.array([75., 85, 40])




def add_plus(joints, plus, names, k, hair):
    fns = []
    posts = []
    X, Y, Z = np.array([1., 0, 0]), np.array([0., 1, 0]), np.array([0., 0, 1])
    flip = np.array([1., -1, -1])
    fingers = {"Thumb": (1, 2, 3, 4), "Index": (5, 6, 7, 8), "Middle": (9, 10, 11, 12),
               "Ring": (13, 14, 15, 16), "Pinky": (17, 18, 19, 20)}
    for s, sg, key in (("L", 1, "HL"), ("R", -1, "HR")):
        if plus.get(key) is None:
            continue
        H = plus[key] * flip
        mask = plus.get("m" + key)
        mask = np.ones(len(H), bool) if mask is None else mask
        fw = H[:, 9] - H[:, 0]
        fw /= np.linalg.norm(fw, axis=1, keepdims=True) + 1e-9
        ix = H[:, 5] - H[:, 17]
        ix /= np.linalg.norm(ix, axis=1, keepdims=True) + 1e-9
        up = np.cross(ix, fw) if sg == 1 else np.cross(fw, ix)
        up -= (up * fw).sum(1, keepdims=True) * fw
        up /= np.linalg.norm(up, axis=1, keepdims=True) + 1e-9
        B = np.stack([fw, up, np.cross(fw, up)], axis=2)
        Brest = np.diag([sg, 1., sg])
        Lm = np.median(np.einsum("nji,nkj->nki", B, H - H[:, :1])[mask], axis=0)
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
                chains.append((name, prev, a, b, Brest @ norm(Lm[b] - Lm[a]), finger_limits(fname, j, sg)))
                prev, pi = name, a

        def fn(fr, G, rot, s=s, H=H, Gh=Ghand, chains=chains):
            e = np.clip(euler_zxy(G[f"{s}ForeArm"].T @ Gh[fr]), WRIST_LO, WRIST_HI)
            G[f"{s}Hand"] = G[f"{s}ForeArm"] @ matrix_zxy(e)
            rot[f"{s}Hand"][fr] = e
            for name, parent, a, b, rest, (lo, hi) in chains:
                loc = swing(rest, G[parent].T @ (H[fr, b] - H[fr, a]))
                e = np.clip(euler_zxy(loc), lo, hi)
                G[name] = G[parent] @ matrix_zxy(e)
                rot[name][fr] = e
        fns.append(fn)

        def post(rot, s=s, sg=sg, mask=mask, chains=chains):
            for j in [f"{s}Hand"] + [c[0] for c in chains]:
                rest = np.zeros(3)
                body = j[1:-1]
                if body in IDLE_BEND:
                    rest[0] = -sg * IDLE_BEND[body][int(j[-1]) - 1]
                filled, kinds = visibility.fill_gaps(rot[j] - rest, mask, plus.get("fps", 30.0))
                if body in IDLE_BEND:
                    for a, b in visibility.runs(~mask):
                        if 0 < a and b < len(mask) and b - a >= 4:
                            f = np.arange(a, b)
                            w = np.clip(np.minimum(f - a + 1, b - f) / 3.0, 0, 1)
                            filled[a:b] = filled[a:b] * (1 - w)[:, None]
                rot[j] = filled + rest
                if j == f"{s}Hand" and not mask.all():
                    LAST_FILL[f"hand{s}"] = kinds
        posts.append(post)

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
    return fns, posts


NOSE = 0


def plant_feet(P, fps=30.0, near=0.03, still=0.35):
    sides = ((HEEL_L, TOE_L), (HEEL_R, TOE_R))
    low = np.stack([np.minimum(P[:, h, 1], P[:, t, 1]) for h, t in sides], 1)
    floor = low.min(1, keepdims=True)
    vy = np.abs(np.gradient(low, axis=0)) * fps
    P = P.copy()
    for k, (h, t) in enumerate(sides):
        on = ((low[:, k] - floor[:, 0]) < near) & (vy[:, k] < still)
        wgt = smooth(on.astype(float)[:, None], 1.5)[:, 0]
        P[:, t, 1] = (1 - wgt) * P[:, t, 1] + wgt * P[:, h, 1]
    return P


def upright(P, vis=None):
    up = (P[:, SH_L] + P[:, SH_R]) / 2 - (P[:, HIP_L] + P[:, HIP_R]) / 2
    ok = np.isfinite(up).all(1)
    if vis is not None:
        ok &= (vis[:, [SH_L, SH_R, HIP_L, HIP_R]] > 0.5).all(1)
    if ok.sum() < 3:
        LAST_REPORT["camera_pitch"] = 0.0
        return P
    lean = float(np.clip(np.median(np.arctan2(up[ok, 2], up[ok, 1])), -np.radians(45), np.radians(45)))
    LAST_REPORT["camera_pitch"] = float(np.degrees(lean))
    c, s = np.cos(lean), np.sin(lean)
    R = np.array([[1, 0, 0], [0, c, s], [0, -s, c]])
    return P @ R.T


def head_direction(P, vis):
    n = len(P)
    ear = (P[:, EAR_L] + P[:, EAR_R]) / 2
    xe = P[:, EAR_L] - P[:, EAR_R]
    xe = xe / (np.linalg.norm(xe, axis=1, keepdims=True) + 1e-9)
    flat = lambda a: a - (a * xe).sum(1, keepdims=True) * xe
    unit = lambda a: a / (np.linalg.norm(a, axis=1, keepdims=True) + 1e-9)
    up0 = unit(flat(ear - (P[:, SH_L] + P[:, SH_R]) / 2))
    nv = np.ones(n) if vis is None else vis[:, NOSE]
    wn = smooth(np.clip((nv - 0.3) / 0.4, 0, 1)[:, None], 3)[:, 0]
    if (wn > 0.5).sum() < 5:
        return up0
    up1 = unit(flat(np.cross(P[:, NOSE] - ear, xe)))
    ang = np.arctan2((np.cross(up0, up1) * xe).sum(1), (up0 * up1).sum(1))
    off = float(np.median(ang[wn > 0.5]))
    c, s = np.cos(-off), np.sin(-off)
    up1 = up1 * c + np.cross(xe, up1) * s + xe * (xe * up1).sum(1, keepdims=True) * (1 - c)
    return unit(wn[:, None] * up1 + (1 - wn[:, None]) * up0)


def build(world, img, width, foot_lock=False, plus=None, names=None, hair=False, vis=None, fps=30.0, scene=None):
    n = len(world)
    P = world.copy()
    P[..., 1] *= -1
    P[..., 2] *= -1
    P = plant_feet(upright(P, vis), fps)
    mid = lambda f, a, b: (P[f, a] + P[f, b]) / 2

    def seen(*ids):
        if vis is None:
            return np.ones(n, bool)
        return (vis[:, list(ids)] >= visibility.THRESHOLD).all(axis=1)

    def med(fn, ok=None):
        idx = range(n) if ok is None or not ok.any() else np.where(ok)[0]
        return float(np.median([fn(f) for f in idx]))

    def both(a, b, ids_a, ids_b):
        """Average of the left and right length, using only the sides that are really in the picture."""
        ok_a, ok_b = seen(*ids_a), seen(*ids_b)
        vals = [med(a, ok_a), med(b, ok_b)]
        used = [v for v, ok in zip(vals, (ok_a.any(), ok_b.any())) if ok]
        return float(np.mean(used if used else vals))
    L = lambda a, b: (lambda f: np.linalg.norm(P[f, a] - P[f, b]))
    ln = {
        "sw": med(L(SH_L, SH_R), seen(SH_L, SH_R)), "hw": med(L(HIP_L, HIP_R), seen(HIP_L, HIP_R)),
        "torso": med(lambda f: np.linalg.norm(mid(f, SH_L, SH_R) - mid(f, HIP_L, HIP_R)), seen(SH_L, SH_R, HIP_L, HIP_R)),
        "neck": med(lambda f: np.linalg.norm(mid(f, EAR_L, EAR_R) - mid(f, SH_L, SH_R)), seen(EAR_L, EAR_R, SH_L, SH_R)),
        "uarm": both(L(SH_L, EL_L), L(SH_R, EL_R), (SH_L, EL_L), (SH_R, EL_R)),
        "farm": both(L(EL_L, WR_L), L(EL_R, WR_R), (EL_L, WR_L), (EL_R, WR_R)),
        "hand": both(L(WR_L, IDX_L), L(WR_R, IDX_R), (WR_L, IDX_L), (WR_R, IDX_R)),
        "thigh": both(L(HIP_L, KN_L), L(HIP_R, KN_R), (HIP_L, KN_L), (HIP_R, KN_R)),
        "shin": both(L(KN_L, AN_L), L(KN_R, AN_R), (KN_L, AN_L), (KN_R, AN_R)),
        "foot": both(L(AN_L, TOE_L), L(AN_R, TOE_R), (AN_L, TOE_L), (AN_R, TOE_R)),
    }
    ln["head"] = ln["neck"] * 1.2

    X, Y, Z = np.array([1., 0, 0]), np.array([0., 1, 0]), np.array([0., 0, 1])
    joints = {"Hips": (None, 0 * X, None),
              "Chest": ("Hips", Y * ln["torso"], None),
              "Head": ("Chest", Y * ln["neck"], Y * ln["head"])}
    for s, sg in (("L", 1), ("R", -1)):
        joints.update({
            f"{s}Arm": ("Chest", X * sg * ln["sw"] / 2, None),
            f"{s}ArmRoll": (f"{s}Arm", X * sg * ln["uarm"] * 0.25, None),
            f"{s}ForeArm": (f"{s}ArmRoll", X * sg * ln["uarm"] * 0.75, None),
            f"{s}Hand": (f"{s}ForeArm", X * sg * ln["farm"], X * sg * ln["hand"]),
            f"{s}UpLeg": ("Hips", X * sg * ln["hw"] / 2, None),
            f"{s}UpLegRoll": (f"{s}UpLeg", -Y * ln["thigh"] * 0.25, None),
            f"{s}Leg": (f"{s}UpLegRoll", -Y * ln["thigh"] * 0.75, None),
            f"{s}Foot": (f"{s}Leg", -Y * ln["shin"], Z * ln["foot"]),
        })

    extra, posts = add_plus(joints, plus, names, med(L(EAR_L, EAR_R)) / 0.15, hair) if plus is not None else ([], [])

    rot = {j: np.zeros((n, 3)) for j in joints}
    rolls = {}
    head_up = head_direction(P, vis)
    for f in range(n):
        hip_c, sh_c, ear_c = mid(f, HIP_L, HIP_R), mid(f, SH_L, SH_R), mid(f, EAR_L, EAR_R)
        G = {}
        G["Hips"] = basis(P[f, HIP_L] - P[f, HIP_R], sh_c - hip_c)
        G["Chest"] = basis(P[f, SH_L] - P[f, SH_R], ear_c - hip_c)
        G["Head"] = basis(P[f, EAR_L] - P[f, EAR_R], head_up[f])
        rot["Hips"][f] = euler_zxy(G["Hips"])
        rot["Chest"][f] = euler_zxy(G["Hips"].T @ G["Chest"])
        rot["Head"][f] = euler_zxy(G["Chest"].T @ G["Head"])
        for s, sg, sh, el, wr, ix, hp, kn, an, to, he in (
                ("L", 1, SH_L, EL_L, WR_L, IDX_L, HIP_L, KN_L, AN_L, TOE_L, HEEL_L),
                ("R", -1, SH_R, EL_R, WR_R, IDX_R, HIP_R, KN_R, AN_R, TOE_R, HEEL_R)):
            for name, parent, a, b, rest in (
                    (f"{s}Arm", "Chest", sh, el, X * sg), (f"{s}ForeArm", f"{s}ArmRoll", el, wr, X * sg),
                    (f"{s}Hand", f"{s}ForeArm", wr, ix, X * sg),
                    (f"{s}UpLeg", "Hips", hp, kn, -Y), (f"{s}Leg", f"{s}UpLegRoll", kn, an, -Y),
                    (f"{s}Foot", f"{s}Leg", he, to, Z)):
                d_local = G[parent].T @ (P[f, b] - P[f, a])
                loc = cap_swing(rest, d_local, SWING_LIMIT.get(name[1:], 180))
                G[name] = G[parent] @ loc
                rot[name][f] = euler_zxy(loc)
                if name[1:] in ("Arm", "UpLeg"):
                    arm = name[1:] == "Arm"
                    u = P[f, el if arm else kn] - P[f, sh if arm else hp]
                    w2 = P[f, wr if arm else an] - P[f, el if arm else kn]
                    h = (sg if arm else 1) * (np.cross(w2, u) if arm else np.cross(u, w2))
                    sin = np.linalg.norm(h) / (np.linalg.norm(u) * np.linalg.norm(w2) + 1e-9)
                    if np.isfinite(sin) and sin > 1e-3:
                        rolls[name] = hinge_angle(loc, d_local, G[parent].T @ norm(h), Y if arm else X,
                                                  float(np.clip(sin / 0.25, 0, 1)), rolls.get(name, 0.0))
                    roll = rot_about(rest, rolls.get(name, 0.0))
                    G[name + "Roll"] = G[name] @ roll
                    rot[name + "Roll"][f] = euler_zxy(roll)
        for fn in extra:
            fn(f, G, rot)

    for post in posts:
        post(rot)

    himg = (img[:, HIP_L] + img[:, HIP_R]) / 2
    simg = (img[:, SH_L] + img[:, SH_R]) / 2
    torso_px = smooth(np.maximum(np.linalg.norm(simg - himg, axis=1), 1e-3), 5)
    full_w, crop_x = (width, 0.0) if scene is None else (scene["crop"][2], scene["crop"][0])
    focal = 0.87 * full_w
    depth = focal * ln["torso"] / torso_px
    pos = np.zeros((n, 3))
    pos[:, 0] = (himg[:, 0] + crop_x - full_w / 2) * depth / focal
    start_x, start_z = pos[0, 0], -depth[0]
    pos[:, 0] -= pos[0, 0]
    pos[:, 2] = depth[0] - depth
    bob = -(himg[:, 1] - smooth(himg[:, 1], 15)) * depth / focal
    pos[:, 1] = ln["thigh"] + ln["shin"] + bob
    if foot_lock:
        hc = (P[:, HIP_L] + P[:, HIP_R]) / 2
        feet = [[AN_L, HEEL_L, TOE_L], [AN_R, HEEL_R, TOE_R]]
        rel = np.stack([P[:, f[0]][:, [0, 2]] - hc[:, [0, 2]] for f in feet], 1)
        fy = np.stack([P[:, f, 1].min(1) for f in feet], 1)
        pos[:, [0, 2]], LAST_REPORT["foot_lock"] = lock_travel(rel, fy, hc[:, 1], pos[:, [0, 2]], fps)
    if scene is not None:
        if scene["origin"] is None:
            scene["origin"] = (start_x, start_z)
        pos[:, 0] += start_x - scene["origin"][0]
        pos[:, 2] += start_z - scene["origin"][1]
    for j in joints:
        if j[0] in "LR" and any(t in j for t in ("Hand", "Thumb", "Index", "Middle", "Ring", "Pinky")):
            rot[j] = despike(rot[j], 7, 2.0)
    return joints, rot, pos


def ground_pin(joints, rot, pos):
    feet = [s for s in "LR" if all(f"{s}{k}" in joints for k in ("UpLeg", "UpLegRoll", "Leg", "Foot"))]
    if not feet or len(pos) < 3:
        return pos
    mats = lambda j: np.array([matrix_zxy(e) for e in rot[j]])
    lows = []
    for s in feet:
        G = mats("Hips")
        p = np.zeros((len(pos), 3))
        for j in (f"{s}UpLeg", f"{s}UpLegRoll", f"{s}Leg", f"{s}Foot"):
            p = p + G @ joints[j][1]
            G = G @ mats(j)
        end = joints[f"{s}Foot"][2]
        if end is None:
            end = np.array([0.0, 0.0, 0.15])
        toe = p + G @ end
        lows.append(np.minimum(p[:, 1] - 0.5 * np.linalg.norm(end), toe[:, 1]))
    pin = smooth(-np.min(np.stack(lows, 1), 1)[:, None], 1.5)[:, 0]
    hp = lambda a: a - smooth(a[:, None], 15)[:, 0]
    lift = smooth(np.maximum(0.0, hp(pos[:, 1]) - hp(pin))[:, None], 1.0)[:, 0]
    out = pos.copy()
    out[:, 1] = pin + lift
    return out


def write_bvh(path, joints, rot, pos, fps):
    rotw = {}
    for j, r in rot.items():
        order = CHANNEL_ORDER.get(j[1:], "ZXY") if j[0] in "LR" else "ZXY"
        if order != "ZXY":
            r = reorder(r, order)
        rotw[j] = np.degrees(np.unwrap(np.radians(r), axis=0))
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
        order = CHANNEL_ORDER.get(j[1:], "ZXY") if j[0] in "LR" and depth else "ZXY"
        out.append(f"{ind}  CHANNELS {6 if depth == 0 else 3} {ch}{order[0]}rotation {order[1]}rotation {order[2]}rotation")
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
            vals += list(rotw[j][f])
        out.append(" ".join(f"{v:.4f}" for v in vals))
    with open(path, "w", newline="\n") as fh:
        fh.write("\n".join(out) + "\n")


def convert_everyone(args):
    """One skeleton file per person found in the clip (left to right): the same settings for each of them."""
    video = args["video"]
    count = 1
    if not is_photo(video):
        import people
        count = max(1, len(people.scan(video)[0]))
    results = []
    place = {"origin": None} if count > 1 else None
    for i in range(1, count + 1) if count > 1 else [0]:
        one = dict(args, person=i, scene=place)
        if args["out"]:
            one["out"] = os.path.splitext(args["out"])[0] + (f"_person{i}" if i else "") + os.path.splitext(args["out"])[1]
        results.append(convert(**one))
    LAST_REPORT["people"] = count
    return results[0][0], min(r[1] for r in results), results[0][2], [f for r in results for f in r[3]]


def convert(video, out=None, sigma=1.5, lock_x=False, lock_z=False, lock_bob=False,
            start=0.0, end=0.0, out_fps=0.0, loop=False, foot_lock=False, plus=False, hair=False,
            parts=None, split=False, hands="off", prop=None, keep_all=False, cloud=False, person=0, precise=False, anims=None, anim_k=1.0, scene=None):
    args = dict(locals())
    if person == ALL_PEOPLE:
        return convert_everyone(args)
    out = out or os.path.splitext(video)[0] + (f"_person{person}" if person else "") + ".bvh"
    LAST_REPORT["people"] = 1
    photo = is_photo(video)
    if photo:
        video, start, end, loop, cloud = photo_clip(video), 0.0, 0.0, False, False
    try:
        import people
        video, LAST_REPORT["people"] = people.isolate(video, person)
        if scene is not None:
            scene["crop"] = people.LAST_CROP
    except Exception as e:
        print(f"Could not separate people, using the whole frame: {e}")
    cache = video + ".pose.npz"
    if os.path.exists(cache) and os.path.getmtime(cache) >= os.path.getmtime(video):
        d = np.load(cache)
    else:
        d = None
    cached_hq = bool(d["hq"]) if d is not None and "hq" in d.files else False
    if d is None or "vis" not in d.files or cached_hq != bool(precise) or precise and "apart" not in d.files:
        world, img, fps, w, vis = extract(video, precise)
        np.savez(cache, world=world, img=img, fps=fps, w=w, vis=vis, hq=bool(precise), apart=APART)
    else:
        world, img, fps, w, vis = d["world"], d["img"], float(d["fps"]), float(d["w"]), d["vis"]
    world, img, vis = unflip(world, img, vis)
    if photo:
        world, img, vis = still(world), still(img), still(vis)
    lifted = None
    if precise and not photo:
        import lift3d
        if lift3d.ready():
            import rtm2d
            img = rtm2d.refine(video, img)
            lifted = lift3d.depth(video, img)
    world = adaptive_smooth(fuse_xy(world, img, vis, lifted), sigma)
    img = smooth(fill_nan(np.array(img, float)), sigma)
    s, e = int(start * fps), int(end * fps) if end > 0 else len(world)
    img_all = img
    world, img, vis = world[s:e], img[s:e], vis[s:e]
    if len(world) < 3:
        sys.exit("Пустой отрезок: проверьте начало/конец.")
    extra, names = None, None
    if plus:
        import human_plus
        HL, HR, blend, names, _ = human_plus.load_plus(video, hands, precise=precise)
        if photo:
            HL, HR, blend = still(HL), still(HR), still(blend)
        extra = human_plus.prepare(HL, HR, blend, sigma, s, e)
        extra["fps"] = fps
    LAST_FILL.clear()
    LAST_REPORT["foot_lock"] = None
    fps0 = fps
    pm = visibility.masks(vis)
    gone = [] if keep_all else visibility.absent(pm)
    if "legL" in gone and "legR" in gone:
        foot_lock = False
    joints, rot, pos = build(world, img, w, foot_lock, extra, names, hair, vis, fps, scene if scene is not None and "crop" in scene else None)
    LAST_REPORT["cloud"] = None
    if cloud:
        try:
            import nvidia_pose
            path = nvidia_pose.travel(nvidia_pose.load(video, img_all, fps, w))[s:e]
            pos[:, [0, 2]] = smooth(path - path[0], sigma)
            LAST_REPORT["cloud"] = "ok"
        except Exception as ex:
            LAST_REPORT["cloud"] = str(ex)
    if gone:
        visibility.drop(joints, rot, gone)
    soft = {k: visibility.steady(v) for k, v in visibility.masks(vis, 0.4).items()}
    partial = [] if keep_all else [k for k in soft if k not in gone and not soft[k].all()]
    visibility.fill_partial(rot, soft, partial, fps, LAST_FILL)
    pos = ground_pin(joints, rot, pos)
    LAST_REPORT["absent"], LAST_REPORT["partial"] = list(gone), partial
    if prop and f"{prop['hand']}Hand" in joints:
        add_prop(joints, rot, prop, len(pos))
    else:
        prop = None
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
    if anims:
        import animations
        LAST_REPORT["life"] = animations.apply(rot, pos, blend, names, fps, anims, anim_k, animations.folder_of(paths.APP_DIR))
    shift, duration = 0.0, None
    if loop:
        pos[:, [0, 2]] = 0
        rot, pos, ls, le = make_loop(rot, pos, fps)
        blend = blend[ls:le] if blend is not None else None
        shift, duration = ls / fps, (le - ls) / fps
    files = export(out, joints, rot, pos, fps, "human", parts, split, blend, names, prop)
    LAST_REPORT["fill_file"] = None
    if not keep_all and visibility.write_fill(files[0] + ".fill.json", LAST_FILL, list(gone), fps0, shift, duration):
        LAST_REPORT["fill_file"] = files[0] + ".fill.json"
    return files[0], len(pos), fps, files


def clean_skeleton(out, seconds=10.0, fps=30.0, anims=None, anim_k=1.0, parts=None, split=False):
    """No video: a clean T-pose skeleton (fingers, jaw, eyes) that only plays the chosen light animations."""
    import animations
    import cleanskel
    fps = float(fps) if fps else 30.0
    joints, rot, pos, blend, names = cleanskel.make(seconds or 10.0, fps)
    LAST_REPORT["life"] = animations.apply(rot, pos, blend, names, fps, anims or [], anim_k, animations.folder_of(paths.APP_DIR), joints, True)
    files = export(out, joints, rot, pos, fps, "human", parts, split, blend, names, None)
    LAST_REPORT["absent"], LAST_REPORT["partial"], LAST_REPORT["cloud"], LAST_REPORT["people"] = [], [], None, 1
    return files[0], len(pos), fps, files


def add_prop(joints, rot, prop, n):
    """A held object as a bone under the hand (a rigid marker: grip point, length along the fingers)."""
    s = prop["hand"]
    sg = 1 if s == "L" else -1
    hand = f"{s}Hand"
    joints[hand] = (joints[hand][0], joints[hand][1], None)
    gx, gy, gz = (c / 100 for c in prop["grip_cm"])
    length = max(prop["size_cm"]) / 100
    joints[f"{s}Prop"] = (hand, np.array([sg * gx, gy, gz]), np.array([sg * length * 0.5, 0.0, 0.0]))
    rot[f"{s}Prop"] = np.zeros((n, 3))


def export(out, joints, rot, pos, fps, kind, keys, split, blend=None, names=None, prop=None):
    import json
    import parts as P
    files = []
    if prop:
        import props
        props.write_spec(P.files_for(out, kind, keys, split)[0][0] + ".prop.json", prop, fps)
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
    ap.add_argument("video", nargs="?", default=None)
    ap.add_argument("--clean", action="store_true", help="no video: a clean skeleton that only plays the animations from --anim")
    ap.add_argument("--seconds", type=float, default=10.0, help="with --clean: length in seconds")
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
    ap.add_argument("--hands", choices=["off", "smart", "max"], default="off",
                    help="with --plus: find hands with a separate model on crops around the wrists")
    ap.add_argument("--keep-all", action="store_true", help="make bones for every part even if it is not in the frame")
    ap.add_argument("--prop", default=None, help="held object: cup, bottle, phone, book, stick, sword, ball, box, "
                                                  "a .json with parameters, or a 3D model file (.obj .stl .fbx .glb)")
    ap.add_argument("--prop-hand", choices=["L", "R"], default=None)
    ap.add_argument("--prop-size", default=None, help="size in cm: one number or W,H,D")
    ap.add_argument("--cloud", action="store_true", help="hip travel from the NVIDIA 3D Body Pose cloud API (NVIDIA_API_KEY, NVIDIA_FUNCTION_ID)")
    ap.add_argument("--format", choices=["bvh", "glb", "bvh+glb"], default="bvh", help="output file format")
    ap.add_argument("--person", type=int, default=0, help="who to follow when several people are in the frame: 1, 2... from left to right (0 = the biggest)")
    ap.add_argument("--all-people", action="store_true", help="a separate skeleton file for every person in the frame (person1, person2... left to right)")
    ap.add_argument("--precise", action="store_true", help="two passes (the frame and its mirror image) averaged: steadier, truer limbs, about twice as slow")
    ap.add_argument("--anim", default="", help="comma list of light animations to add (breath,blink,talk,nod,... or file:name.json from the animations folder)")
    ap.add_argument("--anim-strength", type=float, default=1.0, help="strength of the added animations (0.3 - 2)")
    ap.add_argument("--parts", default="", help="comma list: face,hair,torso,armL,handL,armR,handR,legL,legR")
    ap.add_argument("--split", action="store_true", help="with --parts: a separate file for each part")
    a = ap.parse_args()
    if a.all_people:
        a.person = ALL_PEOPLE
    anims = [x for x in a.anim.split(",") if x]
    if a.clean:
        out, n, fps, files = clean_skeleton(a.output or a.video or "clean_skeleton.bvh", a.seconds, a.fps, anims, a.anim_strength,
                                            [p for p in a.parts.split(",") if p], a.split)
    else:
        if not a.video:
            ap.error("give a video or photo, or use --clean")
        out, n, fps, files = convert(a.video, a.output, a.smooth, a.lock_x or a.in_place, a.lock_z or a.in_place,
                                     a.lock_bob, a.start, a.end, a.fps, a.loop, a.foot_lock, a.plus, a.hair,
                                     [p for p in a.parts.split(",") if p], a.split, a.hands,
                                     props.load_spec(a.prop, a.prop_hand, [float(x) for x in a.prop_size.split(",")] if a.prop_size else None), a.keep_all,
                                     a.cloud, a.person, a.precise, anims, a.anim_strength)
    if a.format != "bvh":
        import formats
        files = formats.apply_format(files, a.format)
    if a.cloud:
        print("Cloud travel:", "used" if LAST_REPORT["cloud"] == "ok" else "not used, offline estimate kept: " + str(LAST_REPORT["cloud"]))
    if LAST_REPORT["absent"]:
        print("Not in the frame, no bones made:", ", ".join(LAST_REPORT["absent"]))
    if LAST_REPORT["partial"]:
        print("Seen only part of the time (gaps filled smoothly, see the .fill.json):", ", ".join(LAST_REPORT["partial"]))
    print(f"\nSaved {', '.join(files)}: {n} frames @ {fps:.1f} fps")


if __name__ == "__main__":
    main()
