import json
import os

import cv2
import numpy as np

import models

MAX_SIDE = 960
MAX_POSES = 4
GAP = 20
KEEP_PRESENCE = 0.2
KEEP_AREA = 0.2
LAST_CROP = None


def cache_dir(video):
    d = os.path.join(os.path.dirname(os.path.abspath(video)), "people_cache")
    os.makedirs(d, exist_ok=True)
    return d


def iou(a, b):
    ix = max(0.0, min(a[2], b[2]) - max(a[0], b[0]))
    iy = max(0.0, min(a[3], b[3]) - max(a[1], b[1]))
    inter = ix * iy
    ua = (a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - inter
    return inter / ua if ua > 0 else 0.0


def centre(b):
    return (b[0] + b[2]) / 2, (b[1] + b[3]) / 2


def size(b):
    return max(b[2] - b[0], b[3] - b[1], 1.0)


def detect(video, progress=None):
    import mediapipe as mp
    from mediapipe.tasks import python as mpp
    from mediapipe.tasks.python import vision
    opts = vision.PoseLandmarkerOptions(
        base_options=mpp.BaseOptions(model_asset_buffer=open(models.require("pose"), "rb").read()),
        running_mode=vision.RunningMode.VIDEO, num_poses=MAX_POSES)
    cap = cv2.VideoCapture(video)
    fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
    total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT)) or 0
    W, H = cap.get(cv2.CAP_PROP_FRAME_WIDTH), cap.get(cv2.CAP_PROP_FRAME_HEIGHT)
    k = min(1.0, MAX_SIDE / max(W, H))
    found, i = [], 0
    with vision.PoseLandmarker.create_from_options(opts) as lm:
        while True:
            ok, fr = cap.read()
            if not ok:
                break
            if k < 1.0:
                fr = cv2.resize(fr, (int(W * k), int(H * k)), interpolation=cv2.INTER_AREA)
            res = lm.detect_for_video(mp.Image(image_format=mp.ImageFormat.SRGB, data=cv2.cvtColor(fr, cv2.COLOR_BGR2RGB)),
                                      int(i * 1000 / fps))
            boxes = []
            for pts in res.pose_landmarks or []:
                good = [(p.x * W, p.y * H) for p in pts if p.visibility > 0.3]
                if len(good) < 6:
                    continue
                a = np.array(good)
                lo, hi = a.min(0), a.max(0)
                pad = 0.05 * (hi - lo)
                boxes.append((float(max(0, lo[0] - pad[0])), float(max(0, lo[1] - pad[1])),
                              float(min(W, hi[0] + pad[0])), float(min(H, hi[1] + pad[1]))))
            found.append(boxes)
            i += 1
            if progress and total and i % 10 == 0:
                progress(i, total)
    cap.release()
    return found, fps, W, H


def track(found):
    tracks = []
    for f, boxes in enumerate(found):
        used = set()
        for b in sorted(boxes, key=lambda b: -(b[2] - b[0]) * (b[3] - b[1])):
            best, score = None, 0.0
            for ti, t in enumerate(tracks):
                if ti in used or f - t["last"] > GAP:
                    continue
                last = t["boxes"][t["last"]]
                s = iou(b, last)
                (cx, cy), (lx, ly) = centre(b), centre(last)
                if s < 0.05 and np.hypot(cx - lx, cy - ly) < 0.5 * size(last):
                    s = 0.05
                if s > score:
                    best, score = ti, s
            if best is None:
                tracks.append({"boxes": {f: b}, "last": f})
                used.add(len(tracks) - 1)
            else:
                tracks[best]["boxes"][f] = b
                tracks[best]["last"] = f
                used.add(best)
    return merge(tracks)


def merge(tracks):
    tracks = sorted(tracks, key=lambda t: min(t["boxes"]))
    out = []
    for t in tracks:
        start = min(t["boxes"])
        home = None
        for o in out:
            if o["last"] < start <= o["last"] + 90:
                (cx, cy), (lx, ly) = centre(t["boxes"][start]), centre(o["boxes"][o["last"]])
                if np.hypot(cx - lx, cy - ly) < size(o["boxes"][o["last"]]):
                    home = o
                    break
        if home:
            home["boxes"].update(t["boxes"])
            home["last"] = t["last"]
        else:
            out.append(t)
    return out


def area(b):
    return (b[2] - b[0]) * (b[3] - b[1])


def scan(video, progress=None):
    """People in the clip, left to right: [{"boxes": {frame: box}, "frames": n, "area": mean}], fps, size."""
    cache = os.path.join(cache_dir(video), os.path.basename(video) + ".people.json")
    if os.path.exists(cache) and os.path.getmtime(cache) >= os.path.getmtime(video):
        d = json.load(open(cache, encoding="utf8"))
        people = [{"boxes": {int(f): tuple(b) for f, b in p.items()}} for p in d["people"]]
        return enrich(people, d["n"]), d["fps"], d["W"], d["H"]
    found, fps, W, H = detect(video, progress)
    people = track(found)
    json.dump({"people": [{str(f): b for f, b in p["boxes"].items()} for p in people], "n": len(found),
               "fps": fps, "W": W, "H": H}, open(cache, "w", encoding="utf8"))
    return enrich(people, len(found)), fps, W, H


def inside(a, b):
    w = max(0.0, min(a[2], b[2]) - max(a[0], b[0]))
    h = max(0.0, min(a[3], b[3]) - max(a[1], b[1]))
    return w * h / max(min(area(a), area(b)), 1e-9)


def dedupe(people, share=0.7):
    """A part of one body found as its own track (the upper half, a crouch) is the same person, not a second one."""
    people = sorted(people, key=lambda p: -np.mean([area(b) for b in p["boxes"].values()]))
    out = []
    for p in people:
        home = None
        for o in out:
            common = [f for f in p["boxes"] if f in o["boxes"]]
            if len(common) >= max(5, 0.3 * min(len(p["boxes"]), len(o["boxes"]))) and np.mean([inside(p["boxes"][f], o["boxes"][f]) for f in common]) > share:
                home = o
                break
        if home:
            for f, b in p["boxes"].items():
                home["boxes"].setdefault(f, b)
        else:
            out.append(p)
    return out


def enrich(people, n):
    people = dedupe(people)
    for p in people:
        p["frames"] = len(p["boxes"])
        p["area"] = float(np.mean([area(b) for b in p["boxes"].values()]))
        p["x"] = float(np.mean([centre(b)[0] for b in p["boxes"].values()]))
    if not people:
        return []
    top = max(p["area"] * p["frames"] for p in people)
    big = max(p["area"] for p in people)
    keep = [p for p in people if p["frames"] >= max(5, KEEP_PRESENCE * n) and p["area"] >= KEEP_AREA * big
            or p["area"] * p["frames"] == top]
    return sorted(keep, key=lambda p: p["x"])


def choose(people, person):
    """Person 0 is automatic: whoever is biggest and longest in the frame. 1..N counts left to right."""
    if not people:
        return None
    if person and person <= len(people):
        return people[person - 1]
    return max(people, key=lambda p: p["area"] * p["frames"])


def near(p, f, reach=8):
    if f in p["boxes"]:
        return p["boxes"][f]
    best = min(p["boxes"], key=lambda k: abs(k - f))
    return p["boxes"][best] if abs(best - f) <= reach else None


def grow(b, k, W, H):
    w, h = b[2] - b[0], b[3] - b[1]
    return (max(0, b[0] - k * w), max(0, b[1] - k * h), min(W, b[2] + k * w), min(H, b[3] + k * h))


def isolate(video, person=0, progress=None):
    """Path of a clip that holds only the chosen person (others painted grey, frame cropped to them).
    The original path is returned when there is nobody else worth separating."""
    global LAST_CROP
    people, fps, W, H = scan(video, progress)
    LAST_CROP = (0, 0, W, H)
    if len(people) < 2:
        return video, 1
    pick = choose(people, person)
    idx = people.index(pick) + 1
    out = os.path.join(cache_dir(video), f"{os.path.splitext(os.path.basename(video))[0]}.person{idx}.mp4")
    meta = os.path.join(cache_dir(video), os.path.basename(video) + ".people.json")
    allb = np.array(list(pick["boxes"].values()))
    box = grow((allb[:, 0].min(), allb[:, 1].min(), allb[:, 2].max(), allb[:, 3].max()), 0.12, W, H)
    x0, y0 = int(box[0]) // 2 * 2, int(box[1]) // 2 * 2
    x1, y1 = max(x0 + 64, int(box[2]) // 2 * 2), max(y0 + 64, int(box[3]) // 2 * 2)
    x1, y1 = min(x1, int(W) // 2 * 2), min(y1, int(H) // 2 * 2)
    LAST_CROP = (x0, y0, W, H)
    if os.path.exists(out) and os.path.getsize(out) > 4096 and os.path.getmtime(out) >= os.path.getmtime(meta):
        return out, len(people)
    cap = cv2.VideoCapture(video)
    vw = cv2.VideoWriter(out, cv2.VideoWriter_fourcc(*"mp4v"), fps, (x1 - x0, y1 - y0))
    others = [p for p in people if p is not pick]
    f = 0
    while True:
        ok, fr = cap.read()
        if not ok:
            break
        src = fr
        fr = fr.copy()
        for o in others:
            b = near(o, f)
            if b:
                g = grow(b, 0.08, W, H)
                fr[int(g[1]):int(g[3]), int(g[0]):int(g[2])] = 127
        b = near(pick, f)
        if b:
            g = grow(b, 0.1, W, H)
            sl = (slice(int(g[1]), int(g[3])), slice(int(g[0]), int(g[2])))
            fr[sl] = src[sl]
        vw.write(np.ascontiguousarray(fr[y0:y1, x0:x1]))
        f += 1
        if progress and f % 10 == 0:
            progress(f, f)
    cap.release()
    vw.release()
    return out, len(people)


def preview(video, person=0):
    """Saves a frame with numbered boxes; returns (path, number of people)."""
    people, fps, W, H = scan(video)
    cap = cv2.VideoCapture(video)
    n = int(cap.get(cv2.CAP_PROP_FRAME_COUNT)) or 1
    best, score = 0, -1
    for f in range(0, n, max(1, n // 60)):
        s = sum(1 for p in people if f in p["boxes"] or near(p, f, 3))
        if s > score:
            best, score = f, s
    cap.set(cv2.CAP_PROP_POS_FRAMES, best)
    ok, fr = cap.read()
    cap.release()
    if not ok:
        return None, len(people)
    pick = choose(people, person)
    th = max(2, int(H / 300))
    for i, p in enumerate(people, 1):
        b = near(p, best, 20)
        if not b:
            continue
        color = (60, 220, 90) if p is pick else (200, 200, 200)
        cv2.rectangle(fr, (int(b[0]), int(b[1])), (int(b[2]), int(b[3])), color, th)
        cv2.putText(fr, str(i), (int(b[0]) + 8, int(b[1]) + int(H / 12)), cv2.FONT_HERSHEY_SIMPLEX,
                    H / 400, color, th + 1, cv2.LINE_AA)
    k = min(1.0, 1280 / max(W, H))
    if k < 1.0:
        fr = cv2.resize(fr, (int(W * k), int(H * k)), interpolation=cv2.INTER_AREA)
    out = os.path.join(cache_dir(video), "people_preview.jpg")
    cv2.imwrite(out, fr, [cv2.IMWRITE_JPEG_QUALITY, 90])
    return out, len(people)
