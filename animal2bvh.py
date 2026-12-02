import argparse
import os
import sys

import cv2
import numpy as np

import models
import video2bvh as v

ANIMALS = ["bird", "cat", "dog", "horse", "sheep", "cow", "elephant", "bear", "zebra", "giraffe"]
SIZE = 256

EYE_L, EYE_R, NOSE, NECK, TAIL = 0, 1, 2, 3, 4
SH_L, EL_L, FP_L, SH_R, EL_R, FP_R = 5, 6, 7, 8, 9, 10
HP_L, KN_L, BP_L, HP_R, KN_R, BP_R = 11, 12, 13, 14, 15, 16
PAWS = [FP_L, FP_R, BP_L, BP_R]


def _iou(a, b):
    x1, y1, x2, y2 = max(a[0], b[0]), max(a[1], b[1]), min(a[2], b[2]), min(a[3], b[3])
    inter = max(0, x2 - x1) * max(0, y2 - y1)
    return inter / ((a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - inter + 1e-9)


def extract(video, progress=None):
    import mediapipe as mp
    import onnxruntime as ort
    from mediapipe.tasks import python as mpp
    from mediapipe.tasks.python import vision

    det = vision.ObjectDetector.create_from_options(vision.ObjectDetectorOptions(
        base_options=mpp.BaseOptions(model_asset_buffer=open(models.require("detector"), "rb").read()),
        running_mode=vision.RunningMode.IMAGE, score_threshold=0.15, max_results=10, category_allowlist=ANIMALS))
    sess = ort.InferenceSession(models.require("animal"), providers=["CPUExecutionProvider"])
    inp = sess.get_inputs()[0].name
    mean = np.array([123.675, 116.28, 103.53], np.float32)
    std = np.array([58.395, 57.12, 57.375], np.float32)

    cap = cv2.VideoCapture(video)
    if not cap.isOpened():
        sys.exit(f"Cannot open video: {video}")
    fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
    W = cap.get(cv2.CAP_PROP_FRAME_WIDTH)
    kps, scores, prev, i = [], [], None, 0
    while True:
        ok, frame = cap.read()
        if not ok:
            break
        sc = min(1.0, 960 / frame.shape[1])
        small = cv2.resize(frame, None, fx=sc, fy=sc) if sc < 1 else frame
        boxes = []
        found = det.detect(mp.Image(image_format=mp.ImageFormat.SRGB, data=cv2.cvtColor(small, cv2.COLOR_BGR2RGB)))
        for d in found.detections:
            bb = d.bounding_box
            boxes.append(([bb.origin_x / sc, bb.origin_y / sc, (bb.origin_x + bb.width) / sc,
                           (bb.origin_y + bb.height) / sc], d.categories[0].score))
        box = None
        if boxes:
            if prev is None:
                box = max(boxes, key=lambda t: (t[0][2] - t[0][0]) * (t[0][3] - t[0][1]) * t[1])[0]
            else:
                box = max(boxes, key=lambda t: _iou(t[0], prev))[0]
                if _iou(box, prev) < 0.05:
                    box = prev
        else:
            box = prev
        if box is None:
            kps.append(np.full((17, 2), np.nan))
            scores.append(np.zeros(17))
        else:
            prev = box
            cx, cy = (box[0] + box[2]) / 2, (box[1] + box[3]) / 2
            s = max(box[2] - box[0], box[3] - box[1]) * 1.25
            M = np.array([[SIZE / s, 0, SIZE / 2 - cx * SIZE / s],
                          [0, SIZE / s, SIZE / 2 - cy * SIZE / s]], np.float32)
            crop = cv2.warpAffine(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB), M, (SIZE, SIZE))
            x = ((crop.astype(np.float32) - mean) / std).transpose(2, 0, 1)[None]
            ox, oy = sess.run(None, {inp: x})
            ix, iy = ox[0].argmax(1), oy[0].argmax(1)
            conf = np.minimum(ox[0].max(1), oy[0].max(1))
            k = np.stack([ix, iy], 1) / 2.0
            kps.append(k / SIZE * s + np.array([cx - s / 2, cy - s / 2]))
            scores.append(conf)
        i += 1
        if progress and i % 20 == 0:
            progress(i)
    cap.release()
    if not kps or all(np.isnan(k).all() for k in kps):
        sys.exit("No animal found in the video.")
    return np.array(kps), np.array(scores), fps, W


def build(kp, W, body_len, foot_lock=False):
    n = len(kp)
    P = kp.copy()
    facing = np.sign(np.nanmedian(P[:, NOSE, 0] - P[:, TAIL, 0])) or 1
    if facing < 0:
        P[..., 0] = W - P[..., 0]
    P[..., 1] *= -1
    hip = (P[:, HP_L] + P[:, HP_R]) / 2
    sho = (P[:, SH_L] + P[:, SH_R]) / 2
    scale = body_len / max(np.median(np.linalg.norm(sho - hip, axis=1)), 1e-3)
    P, hip, sho = P * scale, hip * scale, sho * scale
    med = lambda a: float(np.median(a))
    d = lambda a, b: np.linalg.norm(a - b, axis=1)
    ln = {
        "spine": med(d(sho, hip)), "neck": med(d(P[:, NECK], sho)), "head": med(d(P[:, NOSE], P[:, NECK])),
        "tail": med(d(P[:, TAIL], hip)),
        "uf": (med(d(P[:, SH_L], P[:, EL_L])) + med(d(P[:, SH_R], P[:, EL_R]))) / 2,
        "lf": (med(d(P[:, EL_L], P[:, FP_L])) + med(d(P[:, EL_R], P[:, FP_R]))) / 2,
        "uh": (med(d(P[:, HP_L], P[:, KN_L])) + med(d(P[:, HP_R], P[:, KN_R]))) / 2,
        "lh": (med(d(P[:, KN_L], P[:, BP_L])) + med(d(P[:, KN_R], P[:, BP_R]))) / 2,
    }
    X, Y = np.array([1., 0, 0]), np.array([0., 1, 0])
    nd, hd, td = v.norm(np.array([.7, .7, 0])), v.norm(np.array([1., .1, 0])), v.norm(np.array([-1., .4, 0]))
    w = ln["spine"] * 0.35
    J = {"Hips": (None, 0 * X, None),
         "Spine": ("Hips", X * ln["spine"], None),
         "Neck": ("Spine", nd * ln["neck"], None),
         "Head": ("Neck", hd * ln["head"], hd * ln["head"] * .4),
         "TailBase": ("Hips", 0 * X, None),
         "Tail": ("TailBase", td * ln["tail"], td * ln["tail"])}
    z = np.array([0., 0, 1])
    for s, sg in (("L", 1), ("R", -1)):
        J.update({
            f"{s}Shoulder": ("Spine", z * sg * w / 2, None), f"{s}Elbow": (f"{s}Shoulder", -Y * ln["uf"], None),
            f"{s}FrontPaw": (f"{s}Elbow", -Y * ln["lf"], -Y * ln["lf"] * .2),
            f"{s}Hip": ("Hips", z * sg * w / 2, None), f"{s}Knee": (f"{s}Hip", -Y * ln["uh"], None),
            f"{s}BackPaw": (f"{s}Knee", -Y * ln["lh"], -Y * ln["lh"] * .2)})
    rot = {j: np.zeros((n, 3)) for j in J}
    p3 = lambda f, a: np.array([a[f, 0], a[f, 1], 0.0])
    for f in range(n):
        H, S = p3(f, hip), p3(f, sho)
        G = {"Hips": v.swing(X, S - H)}
        rot["Hips"][f] = v.euler_zxy(G["Hips"])
        chain = [("Spine", "Hips", S, p3(f, P[:, NECK]), nd), ("Neck", "Spine", p3(f, P[:, NECK]), p3(f, P[:, NOSE]), hd),
                 ("TailBase", "Hips", H, p3(f, P[:, TAIL]), td)]
        for s, ids in (("L", (SH_L, EL_L, FP_L, HP_L, KN_L, BP_L)), ("R", (SH_R, EL_R, FP_R, HP_R, KN_R, BP_R))):
            sh, el, fp, hp, kn, bp = (p3(f, P[:, k]) for k in ids)
            chain += [(f"{s}Shoulder", "Spine", sh, el, -Y), (f"{s}Elbow", f"{s}Shoulder", el, fp, -Y),
                      (f"{s}Hip", "Hips", hp, kn, -Y), (f"{s}Knee", f"{s}Hip", kn, bp, -Y)]
        for name, parent, a, b, rest in chain:
            loc = v.swing(rest, G[parent].T @ (b - a))
            G[name] = G[parent] @ loc
            rot[name][f] = v.euler_zxy(loc)
    pos = np.zeros((n, 3))
    pos[:, 0] = hip[:, 0] - hip[0, 0]
    pos[:, 1] = hip[:, 1] - P[:, PAWS, 1].min(1)
    if foot_lock:
        pos[:, 0] = v.foot_lock_motion((P[:, PAWS, 0] - hip[:, :1])[..., None], P[:, PAWS, 1], hip[:, 1])[:, 0]
    return J, rot, pos


def convert_animal(video, out=None, sigma=1.5, lock_x=False, lock_bob=False, start=0.0, end=0.0,
                   out_fps=0.0, body_len=0.8, progress=None, loop=False, foot_lock=False,
                   parts=None, split=False):
    out = out or os.path.splitext(video)[0] + ".bvh"
    cache = video + ".animal.npz"
    if os.path.exists(cache) and os.path.getmtime(cache) >= os.path.getmtime(video):
        d = np.load(cache)
        kp, score, fps, W = d["kp"], d["score"], float(d["fps"]), float(d["W"])
    else:
        kp, score, fps, W = extract(video, progress)
        np.savez(cache, kp=kp, score=score, fps=fps, W=W)
    kp = v.smooth(v.fill_nan(kp), sigma)
    s, e = int(start * fps), (int(end * fps) if end > 0 else len(kp))
    kp = kp[s:e]
    if len(kp) < 3:
        sys.exit("Пустой отрезок: проверьте начало/конец.")
    joints, rot, pos = build(kp, W, body_len, foot_lock)
    pos[:, 1] = v.smooth(pos[:, 1], max(sigma, 2.0))
    if out_fps and abs(out_fps - fps) > 1e-6:
        t_old = np.arange(len(pos)) / fps
        t_new = np.arange(0, t_old[-1] + 1e-9, 1 / out_fps)
        rs = lambda a: np.stack([np.interp(t_new, t_old, a[:, c]) for c in range(3)], 1)
        rot = {j: rs(np.degrees(np.unwrap(np.radians(r), axis=0))) for j, r in rot.items()}
        pos, fps = rs(pos), float(out_fps)
    if lock_x:
        pos[:, 0] = 0
    if lock_bob:
        pos[:, 1] = pos[:, 1].mean()
    if loop:
        pos[:, 0] = 0
        rot, pos, _, _ = v.make_loop(rot, pos, fps)
    files = v.export(out, joints, rot, pos, fps, "animal", parts, split)
    return files[0], len(pos), fps, files


def main():
    ap = argparse.ArgumentParser(description="Animal video -> BVH")
    ap.add_argument("video")
    ap.add_argument("output", nargs="?")
    ap.add_argument("--smooth", type=float, default=1.5)
    ap.add_argument("--lock-x", action="store_true", help="на месте (беговая дорожка)")
    ap.add_argument("--lock-bob", action="store_true")
    ap.add_argument("--start", type=float, default=0.0)
    ap.add_argument("--end", type=float, default=0.0)
    ap.add_argument("--fps", type=float, default=0.0)
    ap.add_argument("--size", type=float, default=0.8, help="длина корпуса (таз-плечи) в метрах")
    ap.add_argument("--loop", action="store_true", help="сделать бесшовный цикл (играет на месте)")
    ap.add_argument("--foot-lock", action="store_true", help="ход от опорных лап: без скольжения")
    ap.add_argument("--parts", default="", help="через запятую: head,spine,tail,frontL,frontR,backL,backR")
    ap.add_argument("--split", action="store_true", help="с --parts: отдельный файл на каждую часть")
    a = ap.parse_args()
    out, n, fps, files = convert_animal(
        a.video, a.output, a.smooth, a.lock_x, a.lock_bob, a.start, a.end, a.fps, a.size,
        lambda i: print(f"  frame {i}", end="\r"), a.loop, a.foot_lock,
        [p for p in a.parts.split(",") if p], a.split)
    print(f"\nSaved {', '.join(files)}: {n} frames @ {fps:.1f} fps")


if __name__ == "__main__":
    main()
