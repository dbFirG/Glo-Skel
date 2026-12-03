import os
import sys

import cv2
import numpy as np

import models


def person_boxes(video):
    cache = video + ".pose.npz"
    if not os.path.exists(cache):
        return None
    img = np.load(cache)["img"]
    out = []
    for k in img:
        if np.isnan(k).any(axis=1).all():
            out.append(None)
            continue
        lo, hi = np.nanmin(k, 0), np.nanmax(k, 0)
        out.append(((lo + hi) / 2, max(hi[0] - lo[0], hi[1] - lo[1]) * 1.35 + 32))
    return out


def extract_plus(video, progress=None):
    import mediapipe as mp
    from mediapipe.tasks import python as mpp
    from mediapipe.tasks.python import vision

    opts = vision.HolisticLandmarkerOptions(
        base_options=mpp.BaseOptions(model_asset_buffer=open(models.require("holistic"), "rb").read()),
        running_mode=vision.RunningMode.IMAGE, output_face_blendshapes=True)
    boxes = person_boxes(video)
    cap = cv2.VideoCapture(video)
    if not cap.isOpened():
        sys.exit(f"Cannot open video: {video}")
    fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
    HL, HR, blend, names, i = [], [], [], None, 0
    nan_h, nan_b = np.full((21, 3), np.nan), np.full(52, np.nan)
    with vision.HolisticLandmarker.create_from_options(opts) as lm:
        while True:
            ok, frame = cap.read()
            if not ok:
                break
            box = boxes[i] if boxes and i < len(boxes) else None
            if box is not None:
                (cx, cy), side = box
                x0, y0 = int(max(0, cx - side / 2)), int(max(0, cy - side / 2))
                x1, y1 = int(min(frame.shape[1], cx + side / 2)), int(min(frame.shape[0], cy + side / 2))
                frame = frame[y0:y1, x0:x1]
                k = 720 / max(frame.shape[:2])
                frame = cv2.resize(frame, None, fx=k, fy=k, interpolation=cv2.INTER_CUBIC if k > 1 else cv2.INTER_AREA)
            elif frame.shape[1] > 1920:
                frame = cv2.resize(frame, (1920, int(frame.shape[0] * 1920 / frame.shape[1])))
            res = lm.detect(mp.Image(image_format=mp.ImageFormat.SRGB, data=cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)))
            hands = {}
            for tag in ("left", "right"):
                w = getattr(res, f"{tag}_hand_world_landmarks")
                im = getattr(res, f"{tag}_hand_landmarks")
                if w:
                    hands[tag] = (np.array([[p.x, p.y, p.z] for p in w]), np.array([im[0].x, im[0].y]))
            L, R = nan_h, nan_h
            if res.pose_landmarks and hands:
                wl = np.array([res.pose_landmarks[15].x, res.pose_landmarks[15].y])
                wr = np.array([res.pose_landmarks[16].x, res.pose_landmarks[16].y])
                for w3, w2 in hands.values():
                    if np.linalg.norm(w2 - wl) <= np.linalg.norm(w2 - wr):
                        L = w3
                    else:
                        R = w3
            HL.append(L)
            HR.append(R)
            if res.face_blendshapes:
                cats = res.face_blendshapes if not isinstance(res.face_blendshapes[0], list) else res.face_blendshapes[0]
                names = names or [c.category_name for c in cats]
                blend.append([c.score for c in cats])
            else:
                blend.append(nan_b)
            i += 1
            if progress and i % 20 == 0:
                progress(i)
    cap.release()
    return np.array(HL), np.array(HR), np.array(blend, float), names or [""] * 52, fps


def load_plus(video, hands="off", progress=None, precise=False):
    cache = video + ".plus.npz"
    if os.path.exists(cache) and os.path.getmtime(cache) >= os.path.getmtime(video):
        d = np.load(cache, allow_pickle=False)
        HL, HR, blend, names, fps = d["HL"], d["HR"], d["blend"], [str(x) for x in d["names"]], float(d["fps"])
    else:
        HL, HR, blend, names, fps = extract_plus(video, progress)
        np.savez(cache, HL=HL, HR=HR, blend=blend, names=np.array(names), fps=fps)
    if hands != "off":
        import hands_detect
        cL, cR = hands_detect.load_hands(video, hands, progress, precise)
        n = min(len(HL), len(cL))
        HL, HR, blend = HL[:n].copy(), HR[:n].copy(), blend[:n]
        for H, c in ((HL, cL[:n]), (HR, cR[:n])):
            found = np.isfinite(c).all(axis=(1, 2))
            H[found] = c[found]
    return HL, HR, blend, names, fps


def prepare(HL, HR, blend, sigma, s, e, min_seen=0.05):
    import video2bvh as v
    out = {}
    for key, a in (("HL", HL), ("HR", HR), ("blend", blend)):
        a = a[s:e].copy()
        ok = np.isfinite(a).all(axis=tuple(range(1, a.ndim)))
        if key != "blend":
            ok &= plausible_hand(a)
            a[~ok] = np.nan
            ok &= steady_palm(a, 1 if key == "HL" else -1)
            a[~ok] = np.nan
        if ok.mean() < min_seen:
            out[key] = None
        else:
            out[key] = v.smooth(v.fill_nan(a), sigma)
            if key != "blend":
                out["m" + key] = ok
    return out


def steady_palm(H, sg, radius=8):
    """A single frame whose palm faces the opposite way to all its neighbours is a mirrored / wrong-hand detection."""
    flip = np.array([1.0, -1, -1])
    ok = np.isfinite(H).all(axis=(1, 2))
    if ok.sum() < 3:
        return ok
    Hf = np.where(ok[:, None, None], H, 0.0) * flip
    fw = Hf[:, 9] - Hf[:, 0]
    fw /= np.linalg.norm(fw, axis=1, keepdims=True) + 1e-9
    ix = Hf[:, 5] - Hf[:, 17]
    ix /= np.linalg.norm(ix, axis=1, keepdims=True) + 1e-9
    up = np.cross(ix, fw) if sg == 1 else np.cross(fw, ix)
    up /= np.linalg.norm(up, axis=1, keepdims=True) + 1e-9
    good = ok.copy()
    idx = np.where(ok)[0]
    for i in idx:
        nb = idx[(np.abs(idx - i) <= radius) & (idx != i)]
        if len(nb) >= 2 and float(np.dot(up[i], np.median(up[nb], axis=0))) < -0.5:
            good[i] = False
    return good


def plausible_hand(H):
    """A real hand keeps its proportions: the wrist-to-knuckle lengths must stay near their median."""
    ok = np.isfinite(H).all(axis=(1, 2))
    if ok.sum() < 3:
        return ok
    ln = np.stack([np.linalg.norm(H[:, i] - H[:, 0], axis=1) for i in (5, 9, 13, 17)], 1)
    med = np.nanmedian(ln[ok], axis=0)
    with np.errstate(invalid="ignore"):
        good = (np.abs(ln / med - 1) < 0.3).all(axis=1)
    return ok & good
