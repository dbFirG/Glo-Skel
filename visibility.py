import numpy as np

THRESHOLD = 0.5
MIN_FRACTION = 0.25
FINGERS = ("Thumb", "Index", "Middle", "Ring", "Pinky")

LANDMARKS = {
    "legL": (25, 27), "legR": (26, 28),
    "armL": (13, 15), "armR": (14, 16),
}
HEAD_LANDMARKS = (0, 7, 8)


def part_joints(part):
    """Bones that belong to a body part."""
    if part == "head":
        return ["Head", "Jaw", "EyeL", "EyeR"] + [f"Hair{n}{i}" for n in ("Front", "Left", "Right", "Back") for i in (1, 2, 3)]
    s = part[-1]
    if part.startswith("leg"):
        return [f"{s}UpLeg", f"{s}UpLegRoll", f"{s}Leg", f"{s}Foot"]
    return [f"{s}Arm", f"{s}ArmRoll", f"{s}ForeArm", f"{s}Hand", f"{s}Prop"] + [f"{s}{f}{i}" for f in FINGERS for i in (1, 2, 3)]


def masks(vis, thr=THRESHOLD):
    """Per frame: is each part really seen (not out of frame, not hidden)?"""
    out = {k: (vis[:, list(ids)] >= thr).all(axis=1) for k, ids in LANDMARKS.items()}
    out["head"] = (vis[:, list(HEAD_LANDMARKS)] >= thr).any(axis=1)
    return out


def steady(mask, min_gap=3):
    """A part counts as hidden only where it is gone for min_gap frames or longer; short flickers of the
    detector's confidence are ignored."""
    out = mask.copy()
    n, i = len(mask), 0
    while i < n:
        if not mask[i]:
            j = i
            while j < n and not mask[j]:
                j += 1
            if j - i < min_gap and i > 0 and j < n:
                out[i:j] = True
            i = j
        else:
            i += 1
    return out


def absent(m, min_fraction=MIN_FRACTION):
    return [k for k, v in m.items() if v.mean() < min_fraction]


def drop(joints, rot, parts):
    """Remove the bones of the parts that are not in the picture, together with everything hanging on them."""
    gone = {j for p in parts for j in part_joints(p)}
    changed = True
    while changed:
        changed = False
        for j, (parent, _, _) in joints.items():
            if j not in gone and parent in gone:
                gone.add(j)
                changed = True
    for j in gone:
        joints.pop(j, None)
        rot.pop(j, None)
    parents = {p for p, _, _ in joints.values()}
    for j, (parent, off, end) in list(joints.items()):
        if end is None and j not in parents:
            joints[j] = (parent, off, np.array([0.0, 0.1, 0.0]))
    return sorted(gone)


OBSERVED, BRIDGED, EASED, STEPPED = 0, 1, 2, 3


def runs(mask):
    """Runs where mask is True: list of (start, end_exclusive)."""
    out, i, n = [], 0, len(mask)
    while i < n:
        if mask[i]:
            j = i
            while j < n and mask[j]:
                j += 1
            out.append((i, j))
            i = j
        else:
            i += 1
    return out


def find_cycle(seg, fps):
    """Period (in frames) of a repeating motion in seg, or None when it is not clearly periodic."""
    m = len(seg)
    lo, hi = int(0.3 * fps), min(int(1.6 * fps), m // 2)
    if hi <= lo:
        return None
    x = seg - seg.mean(0)
    den = (x * x).sum()
    if den < 1e-6:
        return None
    best, lag = 0.0, None
    for k in range(lo, hi + 1):
        c = (x[k:] * x[:-k]).sum() / den * m / (m - k)
        if c > best:
            best, lag = c, k
    return lag if best > 0.5 else None


def fill_gaps(arr, valid, fps, max_short=0.5, hold=6, fade=12, cycle=False):
    """Frames where a part is not seen. Nothing is invented from nowhere:
    - a short gap (up to max_short seconds) is bridged by a smooth curve that leaves the last seen frame with its
      own speed and arrives at the next one with its speed (cubic Hermite) for gaps up to about 0.27 s, and by a
      straight line between the two for gaps of 0.4 s and more (speed guesses go wrong over longer gaps, and
      the test on real motion shows the line is better there); it never leaves the range of angles
      this joint really had in the visible frames (plus a small margin), so no impossible pose appears;
    - a long gap holds the last pose briefly, then eases to the rest pose, and eases back before the part returns;
    - the very start / end of the clip is handled the same way.
    Returns the new (n, 3) angles and a per-frame label: 0 seen, 1 bridged, 2 eased to rest."""
    n = len(arr)
    kinds = np.zeros(n, int)
    if valid.all():
        return arr, kinds
    if not valid.any():
        kinds[:] = EASED
        return np.zeros_like(arr, dtype=float), kinds
    out = np.array(arr, float)
    unw = np.full((n, arr.shape[1]), np.nan)
    unw[valid] = np.degrees(np.unwrap(np.radians(out[valid]), axis=0))
    lo, hi = np.nanmin(unw, 0), np.nanmax(unw, 0)
    margin = 0.15 * (hi - lo) + 2.0
    limit = int(round(max_short * fps))
    fade_w = lambda dist: np.clip(1 - (dist - hold) / fade, 0, 1)
    for a, b in runs(~valid):
        f = np.arange(a, b)
        if cycle and a > 0 and b - a > limit:
            c = a
            while c > 0 and valid[c - 1]:
                c -= 1
            per = find_cycle(unw[c:a], fps) if a - c >= int(0.8 * fps) else None
            if per:
                src = a - per + (f - a) % per
                val = unw[src] + (unw[a - 1] - unw[a - 1 - per]) * np.clip(1 - (f - a) / 6.0, 0, 1)[:, None]
                if b < n:
                    t = np.clip((f - (b - 8)) / 8.0, 0, 1)[:, None]
                    val = val * (1 - t) + unw[b] * t
                out[a:b] = np.clip(val, lo - margin, hi + margin)
                kinds[a:b] = STEPPED
                continue
        if a == 0 or b == n:
            edge = b if a == 0 else a - 1
            dist = np.abs(f - edge)
            out[a:b] = unw[edge] * fade_w(dist)[:, None]
            kinds[a:b] = EASED
            continue
        i0, i1 = a - 1, b
        p0, p1 = unw[i0], unw[i1]
        if b - a <= limit:
            k0 = 0
            while k0 < 3 and i0 - k0 - 1 >= 0 and valid[i0 - k0 - 1]:
                k0 += 1
            k1 = 0
            while k1 < 3 and i1 + k1 + 1 < n and valid[i1 + k1 + 1]:
                k1 += 1
            m0 = (p0 - unw[i0 - k0]) / k0 if k0 else np.zeros(arr.shape[1])
            m1 = (unw[i1 + k1] - p1) / k1 if k1 else np.zeros(arr.shape[1])
            d = i1 - i0
            s = ((f - i0) / d)[:, None]
            val = ((2 * s ** 3 - 3 * s ** 2 + 1) * p0 + (s ** 3 - 2 * s ** 2 + s) * d * m0
                   + (-2 * s ** 3 + 3 * s ** 2) * p1 + (s ** 3 - s ** 2) * d * m1)
            lin = p0 + (p1 - p0) * s
            w = float(np.clip((12 - (b - a) * 30.0 / fps) / 4, 0, 1))
            out[a:b] = np.clip(w * val + (1 - w) * lin, lo - margin, hi + margin)
            kinds[a:b] = BRIDGED
        else:
            s = ((f - i0) / (i1 - i0))[:, None]
            lin = p0 + (p1 - p0) * s
            out[a:b] = lin * fade_w(np.minimum(f - i0, i1 - f))[:, None]
            kinds[a:b] = EASED
    return out, kinds


def write_fill(path, fill, absent_parts, fps, shift=0.0, duration=None):
    """.fill.json: for every part, which stretches (in seconds) come from the video and which were filled in."""
    import json
    parts = {}
    for name, kinds in fill.items():
        entry = {"seen_percent": round(float((kinds == OBSERVED).mean()) * 100, 1)}
        for label, code in (("bridged", BRIDGED), ("eased_to_rest", EASED), ("step_continued", STEPPED)):
            rr = []
            for a, b in runs(kinds == code):
                s, e = a / fps - shift, b / fps - shift
                if duration is not None:
                    s, e = max(s, 0.0), min(e, duration)
                if e > s:
                    rr.append([round(s, 3), round(e, 3)])
            entry[label] = rr
        parts[name] = entry
    if not parts and not absent_parts:
        return False
    with open(path, "w", encoding="utf8", newline="\n") as fh:
        json.dump({"parts": parts, "not_in_frame": absent_parts,
                   "legend": {"bridged": "short gap filled by a smooth curve between the last and the next seen frame",
                              "step_continued": "long gap of a leg: the last seen walking or running cycle is repeated",
                              "eased_to_rest": "long gap: the pose eases to the rest pose (a guess, not the video)"}},
                  fh, ensure_ascii=False, indent=2)
    return True


def fill_partial(rot, m, parts, fps, kinds_out):
    """A part seen only part of the time: outside those frames ease it back to the rest pose."""
    for p in parts:
        if m[p].all():
            continue
        kinds = None
        for j in part_joints(p):
            if j in rot:
                rot[j], kinds = fill_gaps(rot[j], m[p], fps, cycle=p.startswith('leg'))
        if kinds is not None:
            kinds_out[p] = kinds
