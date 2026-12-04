import os

import numpy as np

from paths import MODELS_DIR

WEIGHTS = os.path.join(MODELS_DIR, "motionbert", "motionbert_lite.npz")
CLIP = 243
H36M_L, H36M_R = [4, 5, 6, 11, 12, 13], [1, 2, 3, 14, 15, 16]
_P = None


def ready():
    import rtm2d
    return os.path.isfile(WEIGHTS) and os.path.isfile(rtm2d.ONNX)


def weights():
    global _P
    if _P is None:
        _P = {k: v.astype(np.float32) for k, v in np.load(WEIGHTS).items()}
    return _P


def halpe_h36m(x):
    y = np.zeros((len(x), 17, 3))
    y[:, 0], y[:, 1], y[:, 2], y[:, 3] = x[:, 19], x[:, 12], x[:, 14], x[:, 16]
    y[:, 4], y[:, 5], y[:, 6] = x[:, 11], x[:, 13], x[:, 15]
    y[:, 8] = x[:, 18]
    y[:, 7] = (y[:, 0] + y[:, 8]) / 2
    y[:, 9], y[:, 10] = x[:, 0], x[:, 17]
    y[:, 11], y[:, 12], y[:, 13] = x[:, 5], x[:, 7], x[:, 9]
    y[:, 14], y[:, 15], y[:, 16] = x[:, 6], x[:, 8], x[:, 10]
    return y


def flip(x):
    x = x.copy()
    x[..., 0] *= -1
    x[..., H36M_L + H36M_R, :] = x[..., H36M_R + H36M_L, :]
    return x


def lift(k):
    """MotionBERT on H36M 2D points (x, y, score) in pixels: 3D points in pixels, pelvis at zero, z away from the camera.
    Each 243-frame stretch is scaled into its own box, as the model was trained; the mirrored input is averaged in."""
    import mbnp
    out = np.zeros((len(k), 17, 3))
    for s in range(0, len(k), CLIP):
        c = k[s:s + CLIP].copy()
        xy = c[..., :2][c[..., 2] > 0]
        if len(xy) < 4:
            continue
        lo, hi = xy.min(0), xy.max(0)
        scale = max(hi[0] - lo[0], hi[1] - lo[1], 1e-6)
        c[..., :2] = np.clip(((c[..., :2] - (lo + hi - scale) / 2) / scale - 0.5) * 2, -1, 1)
        c = c[None].astype(np.float32)
        p = (mbnp.forward(weights(), c)[0] + flip(mbnp.forward(weights(), flip(c))[0])) / 2
        out[s:s + CLIP] = (p - p[:, :1]) * scale / 2
    return out


def depth(video, img):
    """Depth in pixels for the MediaPipe points MotionBERT is trusted with (nose, shoulders, elbows, wrists)."""
    import rtm2d
    p = lift(halpe_h36m(rtm2d.load(video, img)))
    z = np.full(img.shape[:2], np.nan)
    for j, h in {0: 9, 11: 11, 12: 14, 13: 12, 14: 15, 15: 13, 16: 16}.items():
        z[:, j] = p[:, h, 2]
    return z


def place(W, zw):
    """MotionBERT knows which way a forearm and the head point along the view much better than MediaPipe,
    but it leans the whole body and swings the upper arms back. So only those steps are taken from it:
    wrist from elbow, nose from the shoulders; hands and face move with their wrist and nose."""
    out = W.copy()
    for j, a in ((15, 13), (16, 14)):
        out[:, j, 2] = W[:, a, 2] + zw[:, j] - zw[:, a]
    out[:, 0, 2] = (W[:, 11, 2] + W[:, 12, 2]) / 2 + zw[:, 0] - (zw[:, 11] + zw[:, 12]) / 2
    for j, a in {**{j: 0 for j in range(1, 11)}, 17: 15, 19: 15, 21: 15, 18: 16, 20: 16, 22: 16}.items():
        out[:, j, 2] = out[:, a, 2] + W[:, j, 2] - W[:, a, 2]
    return out
