import json
import os

PRESETS = {
    "cup": ("cylinder", [8, 8, 10], "up"),
    "bottle": ("cylinder", [7, 7, 24], "up"),
    "phone": ("box", [7, 15, 1], "up"),
    "book": ("box", [15, 21, 3], "up"),
    "stick": ("cylinder", [3, 3, 90], "along"),
    "sword": ("box", [4, 1, 100], "along"),
    "ball": ("sphere", [22, 22, 22], "up"),
    "box": ("box", [10, 10, 10], "up"),
}
MODEL_EXT = (".obj", ".stl", ".fbx", ".glb", ".gltf", ".dae", ".ply")


def normalize(spec):
    out = {
        "shape": spec.get("shape", "box"),
        "size_cm": [float(x) for x in spec.get("size_cm", [10, 10, 10])],
        "hand": str(spec.get("hand", "R")).upper()[:1],
        "grip_cm": [float(x) for x in spec.get("grip_cm", [5, 0, 0])],
        "rotation_deg": [float(x) for x in spec.get("rotation_deg", [0, 0, 0])],
        "axis": spec.get("axis", "along"),
        "model": spec.get("model"),
        "fit_cm": spec.get("fit_cm"),
        "held": spec.get("held"),
    }
    if out["axis"] not in ("along", "up", "across"):
        raise ValueError("axis must be along (long side along the fingers), up (palm normal) or across (across the hand)")
    if out["hand"] not in ("L", "R"):
        out["hand"] = "R"
    if len(out["size_cm"]) == 1:
        out["size_cm"] = out["size_cm"] * 3
    if len(out["size_cm"]) != 3 or len(out["grip_cm"]) != 3 or len(out["rotation_deg"]) != 3:
        raise ValueError("size_cm, grip_cm and rotation_deg need three numbers each")
    if out["shape"] not in ("box", "cylinder", "sphere", "model"):
        raise ValueError("shape must be box, cylinder, sphere or model")
    if out["held"] is not None:
        out["held"] = [float(out["held"][0]), float(out["held"][1])]
    return out


def load_spec(arg, hand=None, size=None):
    """arg: a preset name (cup, phone, sword...), a .json file with parameters, or a 3D model file."""
    if arg is None or str(arg).lower() in ("", "none", "off"):
        return None
    low = str(arg).lower()
    if low in PRESETS:
        shape, dims, axis = PRESETS[low]
        spec = {"shape": shape, "size_cm": dims, "axis": axis}
    elif low.endswith(".json"):
        with open(arg, encoding="utf8") as fh:
            spec = json.load(fh)
    elif low.endswith(MODEL_EXT):
        spec = {"shape": "model", "model": os.path.abspath(arg), "fit_cm": max(size) if size else None}
    else:
        raise ValueError(f"unknown prop: {arg} (use {', '.join(PRESETS)}, a .json file or a 3D model {MODEL_EXT})")
    if hand:
        spec["hand"] = hand
    if size and spec.get("shape") != "model":
        spec["size_cm"] = size
    return normalize(spec)


def write_spec(path, spec, fps):
    with open(path, "w", encoding="utf8", newline="\n") as fh:
        json.dump(dict(spec, fps=fps), fh, ensure_ascii=False, indent=2)
