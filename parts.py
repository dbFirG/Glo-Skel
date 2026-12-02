import os

FINGERS = ("Thumb", "Index", "Middle", "Ring", "Pinky")

HUMAN = [("face", "Лицо и голова (челюсть, глаза)"), ("hair", "Волосы (кости под физику)"),
         ("torso", "Торс и таз"), ("armL", "Левая рука"), ("handL", "Левая кисть и пальцы"),
         ("armR", "Правая рука"), ("handR", "Правая кисть и пальцы"),
         ("legL", "Левая нога"), ("legR", "Правая нога")]
ANIMAL = [("head", "Голова и шея"), ("spine", "Спина и таз"), ("tail", "Хвост"),
          ("frontL", "Левая передняя лапа"), ("frontR", "Правая передняя лапа"),
          ("backL", "Левая задняя лапа"), ("backR", "Правая задняя лапа")]
PARTS = {"human": HUMAN, "animal": ANIMAL}


def part_of(kind, key, name):
    if kind == "human":
        side = key[-1] if key[-1] in "LR" and key[:-1] in ("arm", "hand", "leg") else None
        if key == "face":
            return name in ("Head", "Jaw", "EyeL", "EyeR")
        if key == "hair":
            return name.startswith("Hair")
        if key == "torso":
            return name in ("Hips", "Chest")
        if key.startswith("arm"):
            return name in (f"{side}Arm", f"{side}ArmRoll", f"{side}ForeArm", f"{side}Hand", f"{side}Prop")
        if key.startswith("hand"):
            return name in (f"{side}Hand", f"{side}Prop") or (name[0] == side and name[1:].rstrip("123") in FINGERS)
        if key.startswith("leg"):
            return name in (f"{side}UpLeg", f"{side}UpLegRoll", f"{side}Leg", f"{side}Foot")
    else:
        side = key[-1] if key[-1] in "LR" else None
        return {
            "head": name in ("Neck", "Head"), "spine": name in ("Hips", "Spine"),
            "tail": name in ("TailBase", "Tail"),
            "front": name in (f"{side}Shoulder", f"{side}Elbow", f"{side}FrontPaw"),
            "back": name in (f"{side}Hip", f"{side}Knee", f"{side}BackPaw"),
        }[key[:-1] if side else key]
    return False


def cut(joints, rot, kind, keys):
    keep = {j for j in joints if any(part_of(kind, k, j) for k in keys)}
    for j in list(keep):
        p = joints[j][0]
        while p is not None and p not in keep:
            keep.add(p)
            p = joints[p][0]
    out = {}
    for j in joints:
        if j not in keep:
            continue
        parent, off, end = joints[j]
        if end is None and not any(joints[c][0] == j and c in keep for c in joints):
            kids = [c for c in joints if joints[c][0] == j]
            end = joints[kids[0]][1] if kids else off * 0.3
        out[j] = (parent, off, end)
    return out, {j: rot[j] for j in out}


def files_for(out, kind, keys, split):
    if not keys:
        return [(out, None)]
    stem, ext = os.path.splitext(out)
    if split:
        return [(f"{stem}_{k}{ext}", [k]) for k in keys]
    return [(f"{stem}_parts{ext}", list(keys))]
