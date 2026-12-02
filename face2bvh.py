import argparse
import os
import sys

import cv2
import numpy as np

import models
import video2bvh as v


def extract_face(video, progress=None):
    import mediapipe as mp
    from mediapipe.tasks import python as mpp
    from mediapipe.tasks.python import vision

    opts = vision.FaceLandmarkerOptions(
        base_options=mpp.BaseOptions(model_asset_buffer=open(models.require("face"), "rb").read()),
        running_mode=vision.RunningMode.VIDEO, num_faces=1, output_face_blendshapes=True,
        output_facial_transformation_matrixes=True,
        min_face_detection_confidence=0.3, min_face_presence_confidence=0.3, min_tracking_confidence=0.3)
    cap = cv2.VideoCapture(video)
    if not cap.isOpened():
        sys.exit(f"Cannot open video: {video}")
    fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
    mats, blend, names, i = [], [], None, 0
    nan_m, nan_b = np.full((4, 4), np.nan), np.full(52, np.nan)
    with vision.FaceLandmarker.create_from_options(opts) as lm:
        while True:
            ok, frame = cap.read()
            if not ok:
                break
            if frame.shape[1] > 1280:
                frame = cv2.resize(frame, (1280, int(frame.shape[0] * 1280 / frame.shape[1])))
            res = lm.detect_for_video(mp.Image(image_format=mp.ImageFormat.SRGB, data=cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)),
                                      int(i * 1000 / fps))
            if res.face_blendshapes and res.facial_transformation_matrixes:
                cats = res.face_blendshapes[0]
                names = names or [c.category_name for c in cats]
                mats.append(np.array(res.facial_transformation_matrixes[0], float).reshape(4, 4))
                blend.append([c.score for c in cats])
            else:
                mats.append(nan_m)
                blend.append(nan_b)
            i += 1
            if progress and i % 20 == 0:
                progress(i)
    cap.release()
    mats, blend = np.array(mats), np.array(blend, float)
    if not np.isfinite(mats).all(axis=(1, 2)).any():
        sys.exit("No face found in the video.")
    return mats, blend, names or [""] * 52, fps


def load_face(video, progress=None):
    cache = video + ".face.npz"
    if os.path.exists(cache) and os.path.getmtime(cache) >= os.path.getmtime(video):
        d = np.load(cache)
        return d["mats"], d["blend"], [str(x) for x in d["names"]], float(d["fps"])
    mats, blend, names, fps = extract_face(video, progress)
    np.savez(cache, mats=mats, blend=blend, names=np.array(names), fps=fps)
    return mats, blend, names, fps


def pure_rotation(M):
    """The rotation part of a facial transformation matrix (scale and shear removed)."""
    U, _, Vt = np.linalg.svd(M[:3, :3])
    R = U @ Vt
    if np.linalg.det(R) < 0:
        U[:, -1] *= -1
        R = U @ Vt
    return R


def convert_face(video, out=None, sigma=1.5, start=0.0, end=0.0, out_fps=0.0, progress=None):
    """A close-up of a face (no shoulders needed): head turn and tilt, jaw, eyes and the face shape values."""
    import visibility
    out = out or os.path.splitext(video)[0] + ".bvh"
    mats, blend, names, fps = load_face(video, progress)
    s, e = int(start * fps), (int(end * fps) if end > 0 else len(mats))
    mats, blend = mats[s:e], blend[s:e]
    if len(mats) < 3:
        sys.exit("Empty range: check the start and the end.")
    n = len(mats)
    seen = np.isfinite(mats).all(axis=(1, 2))
    eul = np.zeros((n, 3))
    for i in range(n):
        if seen[i]:
            eul[i] = v.euler_zxy(pure_rotation(mats[i]))
    idx = np.where(seen)[0]
    for i in idx:
        near = idx[(np.abs(idx - i) <= 4) & (idx != i)]
        if len(near) >= 3 and np.abs(eul[i] - np.median(eul[near], axis=0)).max() > 45:
            seen[i] = False
    seen = visibility.steady(seen, 3)
    head, kinds = visibility.fill_gaps(eul, seen, fps)
    bl = np.nan_to_num(visibility.fill_gaps(np.where(np.isfinite(blend), blend, 0.0), seen & np.isfinite(blend).all(axis=1), fps)[0])
    head, bl = v.smooth(head, sigma), np.clip(v.smooth(bl, sigma), 0.0, 1.0)
    col = {nm: i for i, nm in enumerate(names)}
    g = lambda nm: bl[:, col[nm]] if nm in col else np.zeros(n)
    X, Y, Z = np.array([1., 0, 0]), np.array([0., 1, 0]), np.array([0., 0, 1])
    joints = {"Hips": (None, 0 * X, None), "Chest": ("Hips", Y * 0.5, None),
              "Head": ("Chest", Y * 0.12, Y * 0.18),
              "Jaw": ("Head", -Y * .01, np.array([0, -.09, .08])),
              "EyeL": ("Head", np.array([.032, .03, .085]), Z * .03), "EyeR": ("Head", np.array([-.032, .03, .085]), Z * .03)}
    rot = {j: np.zeros((n, 3)) for j in joints}
    rot["Head"] = head
    rot["Jaw"][:, 1] = 28 * g("jawOpen")
    for side, sg, nm in (("L", 1, "Left"), ("R", -1, "Right")):
        rot[f"Eye{side}"][:, 2] = sg * 30 * (g(f"eyeLookOut{nm}") - g(f"eyeLookIn{nm}"))
        rot[f"Eye{side}"][:, 1] = 25 * (g(f"eyeLookDown{nm}") - g(f"eyeLookUp{nm}"))
    pos = np.zeros((n, 3))
    pos[:, 1] = 1.5
    if out_fps and abs(out_fps - fps) > 1e-6:
        t_old = np.arange(n) / fps
        t_new = np.arange(0, t_old[-1] + 1e-9, 1 / out_fps)
        rs = lambda a: np.stack([np.interp(t_new, t_old, a[:, c]) for c in range(a.shape[1])], 1)
        rot = {j: rs(np.degrees(np.unwrap(np.radians(r), axis=0))) for j, r in rot.items()}
        bl, pos, fps = rs(bl), rs(pos), float(out_fps)
    files = v.export(out, joints, rot, pos, fps, "human", None, False, bl, names)
    v.LAST_REPORT["face_seen"] = float(seen.mean())
    return files[0], len(pos), fps, files


def main():
    ap = argparse.ArgumentParser(description="Face close-up video -> BVH (head, jaw, eyes) + face shape values")
    ap.add_argument("video")
    ap.add_argument("output", nargs="?")
    ap.add_argument("--smooth", type=float, default=1.5)
    ap.add_argument("--start", type=float, default=0.0)
    ap.add_argument("--end", type=float, default=0.0)
    ap.add_argument("--fps", type=float, default=0.0)
    a = ap.parse_args()
    out, n, fps, files = convert_face(a.video, a.output, a.smooth, a.start, a.end, a.fps,
                                      lambda i: print(f"  frame {i}", end="\r"))
    print(f"\nSaved {', '.join(files)}: {n} frames @ {fps:.1f} fps; face seen in {v.LAST_REPORT['face_seen'] * 100:.0f}% of the frames")


if __name__ == "__main__":
    main()
