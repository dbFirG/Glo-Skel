import sys

import cv2
import numpy as np

import models

OUT = 384
SIDES = (("L", 15, 13), ("R", 16, 14))
BLUR_LIMIT = 60.0
FAST_LIMIT = 0.20


def crop_at(frame, cx, cy, s):
    M = np.array([[OUT / s, 0, OUT / 2 - cx * OUT / s], [0, OUT / s, OUT / 2 - cy * OUT / s]], np.float32)
    return cv2.warpAffine(frame, M, (OUT, OUT), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)


def sharpen(img):
    return cv2.addWeighted(img, 1.9, cv2.GaussianBlur(img, (0, 0), 3), -0.9, 0)


def enhance(img):
    lab = cv2.cvtColor(img, cv2.COLOR_BGR2LAB)
    lab[..., 0] = cv2.createCLAHE(clipLimit=3.0, tileGridSize=(4, 4)).apply(lab[..., 0])
    return cv2.cvtColor(lab, cv2.COLOR_LAB2BGR)


VARIANTS = (
    ("plain", 1.0, None),
    ("sharp", 1.0, sharpen),
    ("wide", 1.5, None),
    ("tight", 0.75, None),
    ("contrast", 1.0, enhance),
    ("wide-sharp", 1.5, sharpen),
)


def sharpness(img):
    return float(cv2.Laplacian(cv2.cvtColor(img, cv2.COLOR_BGR2GRAY), cv2.CV_64F).var())


def make_detector():
    import mediapipe as mp
    from mediapipe.tasks import python as mpp
    from mediapipe.tasks.python import vision
    opts = vision.HandLandmarkerOptions(
        base_options=mpp.BaseOptions(model_asset_buffer=open(models.require("hand"), "rb").read()),
        running_mode=vision.RunningMode.IMAGE, num_hands=2,
        min_hand_detection_confidence=0.03, min_hand_presence_confidence=0.03, min_tracking_confidence=0.03)
    return vision.HandLandmarker.create_from_options(opts), mp


def detect(det, mp, image, want_xy):
    """Best hand in the crop: the one whose wrist is closest to where the wrist should be. -> (world 21x3, score, label)"""
    res = det.detect(mp.Image(image_format=mp.ImageFormat.SRGB, data=cv2.cvtColor(image, cv2.COLOR_BGR2RGB)))
    best = None
    for lm, world, hand in zip(res.hand_landmarks, res.hand_world_landmarks, res.handedness):
        d = np.hypot(lm[0].x * OUT - want_xy[0], lm[0].y * OUT - want_xy[1])
        if d < 0.28 * OUT and (best is None or d < best[0]):
            best = (d, np.array([[p.x, p.y, p.z] for p in world]), hand[0].score, hand[0].category_name)
    return None if best is None else best[1:]


def plausible(H, ref):
    ln = np.array([np.linalg.norm(H[i] - H[0]) for i in (5, 9, 13, 17)])
    return bool(np.all(np.abs(ln / ref - 1) < 0.3))


REF_LENGTHS = np.array([0.095, 0.095, 0.090, 0.080])


PALM = [0, 5, 9, 13, 17]


def kabsch(A, B):
    U, _, Vt = np.linalg.svd(B.T @ A)
    D = np.diag([1.0, 1.0, np.sign(np.linalg.det(U @ Vt))])
    return U @ D @ Vt


def polar(M):
    U, _, Vt = np.linalg.svd(M)
    return U @ np.diag([1.0, 1.0, np.sign(np.linalg.det(U @ Vt))]) @ Vt


def combine(cands, max_turn=60.0):
    if len(cands) == 1:
        return cands[0]
    base = cands[0] - cands[0][0]
    shapes, turns = [base], [np.eye(3)]
    for H in cands[1:]:
        rel = H - H[0]
        R = kabsch(rel[PALM], base[PALM])
        if np.degrees(np.arccos(np.clip((np.trace(R) - 1) / 2, -1, 1))) > max_turn:
            continue
        shapes.append(rel @ R.T)
        turns.append(R.T)
    if len(shapes) == 1:
        return cands[0]
    Rm = polar(np.mean(turns, axis=0))
    return np.mean(shapes, axis=0) @ Rm.T + np.mean([c[0] for c in cands], axis=0)


def extract_hands(video, img, fps, mode, progress=None, precise=False):
    """Hand landmarks from crops around both wrists. mode 'smart': extra attempts only on fast / blurry frames,
    'max': every attempt on every frame. img = body pose image landmarks (n, 33, 2) in pixels.
    Returns HL, HR (n, 21, 3) world landmarks (NaN = not found) and a stats dict."""
    det, mp = make_detector()
    cap = cv2.VideoCapture(video)
    n = len(img)
    out = {"L": np.full((n, 21, 3), np.nan), "R": np.full((n, 21, 3), np.nan)}
    stats = {"tries": 0, "extra": 0, "labels": {"L": {}, "R": {}}, "variant": {}}
    prev = {}
    for i in range(n):
        ok, frame = cap.read()
        if not ok:
            break
        for side, wi, ei in SIDES:
            w, e = img[i, wi], img[i, ei]
            if not (np.isfinite(w).all() and np.isfinite(e).all()):
                continue
            fore = max(float(np.linalg.norm(w - e)), 30.0)
            s = float(np.clip(fore * 2.4, 140, 900))
            c = w + 0.35 * (w - e)
            speed = float(np.linalg.norm(w - prev[side]) / s) if side in prev else 0.0
            prev[side] = w
            want = ((w[0] - c[0]) * OUT / s + OUT / 2, (w[1] - c[1]) * OUT / s + OUT / 2)
            base = crop_at(frame, c[0], c[1], s)
            hard = mode == "max" or speed > FAST_LIMIT or sharpness(base) < BLUR_LIMIT
            best = None
            for vi, (name, scale, fx) in enumerate(VARIANTS):
                if vi > 0 and best is not None and mode != "max":
                    break
                if vi > 0 and not (hard or best is None):
                    break
                s2 = s * scale
                im = crop_at(frame, c[0], c[1], s2)
                if fx:
                    im = fx(im)
                want2 = ((w[0] - c[0]) * OUT / s2 + OUT / 2, (w[1] - c[1]) * OUT / s2 + OUT / 2)
                stats["tries"] += 1
                stats["extra"] += vi > 0
                r = detect(det, mp, im, want2)
                if r is None or not plausible(r[0], REF_LENGTHS):
                    continue
                if best is None or r[1] > best[1]:
                    best = (r[0], r[1], r[2], name, im, want2, s2)
            if best is not None and precise:
                cands = [best[0]]
                im, want2 = best[4], best[5]
                r = detect(det, mp, np.ascontiguousarray(im[:, ::-1]), (OUT - want2[0], want2[1]))
                if r is not None and plausible(r[0], REF_LENGTHS):
                    cands.append(r[0] * np.array([-1.0, 1.0, 1.0]))
                s3 = best[6] * 1.2
                r = detect(det, mp, crop_at(frame, c[0], c[1], s3), ((w[0] - c[0]) * OUT / s3 + OUT / 2, (w[1] - c[1]) * OUT / s3 + OUT / 2))
                if r is not None and plausible(r[0], REF_LENGTHS):
                    cands.append(r[0])
                stats["tries"] += 2
                best = (combine(cands),) + best[1:]
            if best is not None:
                out[side][i] = best[0]
                lab = stats["labels"][side]
                lab[best[2]] = lab.get(best[2], 0) + 1
                stats["variant"][best[3]] = stats["variant"].get(best[3], 0) + 1
        if progress and i % 20 == 0:
            progress(i)
    cap.release()
    return out["L"], out["R"], stats


def load_hands(video, mode, progress=None, precise=False):
    """Crop-based detections, cached next to the video as <video>.hands_<mode>.npz."""
    import os
    cache = f"{video}.hands2_{mode}{'_hq' if precise else ''}.npz"
    if os.path.exists(cache) and os.path.getmtime(cache) >= os.path.getmtime(video):
        d = np.load(cache)
        return d["L"], d["R"]
    import video2bvh
    pose = np.load(video + ".pose.npz")
    img = video2bvh.unflip(pose["world"], pose["img"], pose["vis"])[1]
    L, R, _ = extract_hands(video, img, float(pose["fps"]), mode, progress, precise)
    np.savez(cache, L=L, R=R)
    return L, R


if __name__ == "__main__":
    import time
    vid, mode = sys.argv[1], sys.argv[2]
    t = time.time()
    L, R = load_hands(vid, mode, precise=len(sys.argv) > 3)
    okL = np.isfinite(L).all(axis=(1, 2))
    okR = np.isfinite(R).all(axis=(1, 2))
    print(f"mode {mode}: L {okL.sum()}/{len(okL)}  R {okR.sum()}/{len(okR)}  time {time.time() - t:.0f}s")
