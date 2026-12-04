import os

import cv2
import numpy as np

from paths import MODELS_DIR

ONNX = os.path.join(MODELS_DIR, "rtmpose", "end2end.onnx")
W_IN, H_IN = 192, 256
MEAN = np.array([123.675, 116.28, 103.53], np.float32)
STD = np.array([58.395, 57.12, 57.375], np.float32)


def boxes(img):
    out = []
    for k in img:
        ok = np.isfinite(k).all(1)
        if ok.sum() < 4:
            out.append(None)
            continue
        lo, hi = k[ok].min(0), k[ok].max(0)
        out.append(((lo + hi) / 2, hi - lo))
    return out


def detect(video, img):
    """Halpe-26 points (x, y, score) per frame with RTMPose-m, inside the box MediaPipe found."""
    import onnxruntime as ort
    sess = ort.InferenceSession(ONNX, providers=["CPUExecutionProvider"])
    bx = boxes(img)
    cap = cv2.VideoCapture(video)
    out = np.zeros((len(img), 26, 3))
    f = 0
    while f < len(img):
        ok, fr = cap.read()
        if not ok:
            break
        if bx[f] is not None:
            (cx, cy), (w, h) = bx[f]
            w, h = w * 1.25, h * 1.25
            if w > h * W_IN / H_IN:
                h = w * H_IN / W_IN
            else:
                w = h * W_IN / H_IN
            k = W_IN / w
            M = np.array([[k, 0, W_IN / 2 - k * cx], [0, k, H_IN / 2 - k * cy]], np.float32)
            crop = cv2.warpAffine(fr, M, (W_IN, H_IN), flags=cv2.INTER_LINEAR)
            x = (cv2.cvtColor(crop, cv2.COLOR_BGR2RGB).astype(np.float32) - MEAN) / STD
            sx, sy = sess.run(None, {"input": x.transpose(2, 0, 1)[None]})
            u, vv = sx[0].argmax(1) / 2.0, sy[0].argmax(1) / 2.0
            score = 0.5 * (sx[0].max(1) + sy[0].max(1))
            out[f, :, 0] = (u - W_IN / 2) / k + cx
            out[f, :, 1] = (vv - H_IN / 2) / k + cy
            out[f, :, 2] = score
        f += 1
    cap.release()
    return out


LIMBS = {13: 7, 14: 8, 15: 9, 16: 10}
FOLLOW = {17: 15, 19: 15, 21: 15, 18: 16, 20: 16, 22: 16}


def refine(video, img, min_score=0.3):
    """MediaPipe image points with elbows and wrists taken from RTMPose where it is confident (it finds them
    about twice as precisely); the hand points move with their wrist. Legs stay with MediaPipe, which was as good there."""
    kp = load(video, img)
    out = img.copy()
    for m, r in LIMBS.items():
        ok = (kp[:, r, 2] > min_score) & np.isfinite(img[:, m]).all(1)
        out[ok, m] = kp[ok, r, :2]
    for m, a in FOLLOW.items():
        out[:, m] = img[:, m] + out[:, a] - img[:, a]
    return out


def load(video, img):
    cache = video + ".rtm.npz"
    if os.path.exists(cache) and os.path.getmtime(cache) >= os.path.getmtime(video):
        return np.load(cache)["kp"]
    kp = detect(video, img)
    np.savez(cache, kp=kp)
    return kp
