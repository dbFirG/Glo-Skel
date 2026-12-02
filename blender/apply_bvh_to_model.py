import json
import math
import os
import re
import sys
import unicodedata

import bpy
from bpy_extras.io_utils import ImportHelper
from mathutils import Matrix, Quaternion, Vector

BVH_PATH = r""
TARGET_ARMATURE = ""
KEEP_SOURCE = False
SET_SCENE_FPS = True

JP = {
    "下半身": "hips", "上半身2": "chest", "上半身": "spine", "首": "neck", "頭": "head",
    "肩": "clavicle", "腕": "upperarm", "ひじ": "forearm", "手首": "hand", "足首": "foot", "ひざ": "calf",
    "足": "thigh", "つま先": "toes", "親指": "thumb", "人指": "index", "人差指": "index", "中指": "middle",
    "薬指": "ring", "小指": "pinky", "左": " left ", "右": " right ",
}
GROUP = {"hips": "body", "spine": "body", "clavicle": "body", "upperarm": "body", "forearm": "body", "hand": "body",
         "thigh": "body", "calf": "body", "foot": "body", "toes": "body", "finger": "hands",
         "neck": "face", "head": "face", "jaw": "face", "eye": "face"}
ALL_GROUPS = ("body", "hands", "face")
FINGERS = ("thumb", "index", "middle", "ring", "pinky")
FINGER_WORDS = {"little": "pinky", "pinkie": "pinky"}
PHALANX = {"metacarpal": 0, "proximal": 1, "intermediate": 2, "distal": 3}


def tokens(name):
    n = re.sub(r"^.*[:|]", "", unicodedata.normalize("NFKC", name))
    for jp, en in sorted(JP.items(), key=lambda kv: -len(kv[0])):
        n = n.replace(jp, " " + en + " ")
    n = re.sub(r"(?<=[a-z])(?=[A-Z])", " ", n)
    return [t for t in re.findall(r"[a-z]+|[0-9]+", n.lower())]


def classify(name):
    t = tokens(name)
    s = set(t)
    side = "L" if s & {"left", "l"} else "R" if s & {"right", "r"} else None
    body = [x for x in t if x not in ("left", "right", "l", "r", "bip", "j", "c", "def", "mch", "org", "tgt")]
    b = set(body)
    digits = [int(x) for x in body if x.isdigit()]
    num = digits[0] if digits else None
    if b & {"end", "top", "tip", "nub", "twist", "roll", "ik", "pole", "helper"}:
        return None
    for f in FINGERS + tuple(FINGER_WORDS):
        if f in b:
            f = FINGER_WORDS.get(f, f)
            ph = next((PHALANX[x] for x in body if x in PHALANX), None)
            idx = ph if ph is not None else (num if num is not None else 1)
            if f == "thumb" and ph is None and num is not None:
                idx = num
            return ("finger", side, f, idx) if side and 1 <= idx <= 3 else None
    if b & {"hips", "pelvis"}:
        return ("hips", None)
    if b & {"spine", "chest", "torso"}:
        return ("spine", None)
    if "jaw" in b:
        return ("jaw", None)
    if b & {"eye", "eyes", "eyeball"}:
        return ("eye", side)
    if "neck" in b:
        return ("neck", None)
    if "head" in b:
        return ("head", None)
    if b & {"shoulder", "clavicle", "collar", "clavicle"}:
        return ("clavicle", side)
    if "forearm" in b or ("fore" in b and "arm" in b) or ("lower" in b and "arm" in b):
        return ("forearm", side)
    if ("upper" in b and "arm" in b) or "upperarm" in b or b == {"arm"} or ("arm" in b and not (b & {"fore", "lower"})):
        return ("upperarm", side)
    if "hand" in b or "wrist" in b:
        return ("hand", side)
    if b & {"thigh", "upleg", "upperleg"} or ("upper" in b and "leg" in b) or ("up" in b and "leg" in b):
        return ("thigh", side)
    if b & {"calf", "shin", "lowerleg", "knee"} or ("lower" in b and "leg" in b) or b == {"leg"}:
        return ("calf", side)
    if b & {"foot", "ankle"}:
        return ("foot", side)
    if "toe" in b or "toes" in b or "toebase" in b:
        return ("toes", side)
    return None


def depth(bone):
    d = 0
    while bone.parent:
        bone, d = bone.parent, d + 1
    return d


def map_target(arm):
    keys = {}
    spines = []
    calves = {}
    for bone in arm.data.bones:
        k = classify(bone.name)
        if not k:
            continue
        if k[0] == "spine":
            spines.append(bone)
        elif k[0] == "calf":
            calves.setdefault(k[1], []).append(bone)
        elif k not in keys:
            keys[k] = bone
    for side, bones in calves.items():
        bones.sort(key=depth)
        if len(bones) > 1 and ("thigh", side) not in keys:
            keys[("thigh", side)] = bones[0]
            keys[("calf", side)] = bones[-1]
        else:
            keys[("calf", side)] = bones[-1]
    spines.sort(key=depth)
    for i, bone in enumerate(spines):
        keys[("spine", i, len(spines))] = bone
    return keys


def world_rot(obj, bone_matrix):
    return (obj.matrix_world @ bone_matrix).to_3x3()


def aim(u, d):
    return u.rotation_difference(d).to_matrix()


def slerp(q0, q1, t):
    return q0.slerp(q1, t)


def source_bone(k):
    """The bone of the Glo.Skel skeleton that drives the target bone with this key."""
    kind, side = k[0], (k[1] if len(k) > 1 else None)
    return {"hips": "Hips", "spine": "Chest", "neck": "Chest", "head": "Head", "jaw": "Jaw", "eye": f"Eye{side}",
            "upperarm": f"{side}Arm", "forearm": f"{side}ForeArm", "hand": f"{side}Hand", "thigh": f"{side}UpLeg",
            "calf": f"{side}Leg", "foot": f"{side}Foot",
            "finger": f"{side}{k[2].capitalize()}{k[3]}" if kind == "finger" else None}.get(kind)


def retarget(src, tgt, groups=ALL_GROUPS):
    scene = bpy.context.scene
    spb = src.pose.bones
    keys = map_target(tgt)
    if ("hips", None) not in keys:
        raise RuntimeError("No hips bone found in the target armature.")
    Ta = tgt.matrix_world.to_3x3()
    Tai = Ta.inverted()
    rest_s = {b.name: world_rot(src, b.matrix_local) for b in src.data.bones}
    rest_s_inv = {n: m.inverted() for n, m in rest_s.items()}
    rest_t = {b.name: b.matrix_local.to_3x3() for b in tgt.data.bones}
    rdir = rest_directions(tgt, keys)

    plan = {}
    for k, bone in keys.items():
        plan[bone.name] = k
    driven = {}
    for name, k in plan.items():
        need = source_bone(k)
        driven[name] = GROUP.get(k[0]) in groups and (need is None or need in spb)
    order = []

    def walk(b):
        order.append(b)
        for c in b.children:
            walk(c)

    for b in tgt.data.bones:
        if b.parent is None:
            walk(b)

    f0, f1 = scene.frame_start, scene.frame_end
    track = []
    for frame in range(f0, f1 + 1):
        scene.frame_set(frame)
        bpy.context.view_layer.update()
        track.append(src.matrix_world @ spb["Hips"].head)
    zs = sorted(p.z for p in track)
    ref = Vector((track[0].x, track[0].y, zs[len(zs) // 2]))
    tgt_h0 = tgt.matrix_world @ keys[("hips", None)].head_local
    scale = tgt_h0.z / ref.z if ref.z > 1e-6 else 1.0

    for pb in tgt.pose.bones:
        pb.rotation_mode = "QUATERNION"
    if tgt.animation_data is None:
        tgt.animation_data_create()
    act = tgt.animation_data.action
    merge = act is not None and act.name.startswith("GloSkel")
    if not merge:
        tgt.animation_data.action = bpy.data.actions.new("GloSkel")

    def head(n):
        return src.matrix_world @ spb[n].head

    def tail(n):
        return src.matrix_world @ spb[n].tail

    def delta(n):
        return (world_rot(src, spb[n].matrix) @ rest_s_inv[n]).to_quaternion()

    for frame in range(f0, f1 + 1):
        scene.frame_set(frame)
        bpy.context.view_layer.update()
        dh, dc, dhead = (delta(n) if n in spb else Quaternion() for n in ("Hips", "Chest", "Head"))
        pose_arm = {}
        for bone in order:
            name = bone.name
            Rb = rest_t[name]
            if bone.parent:
                pd = pose_arm[bone.parent.name] @ rest_t[bone.parent.name].inverted()
            else:
                pd = Matrix.Identity(3)
            base = pd @ Rb
            k = plan.get(name)
            if (k is not None and not driven[name]) or (k is None and merge):
                pose_arm[name] = tgt.pose.bones[name].matrix.to_3x3().to_quaternion().to_matrix()
                continue
            P = base
            loc = None
            if k:
                kind = k[0]
                if kind == "hips":
                    P = (Tai @ dh.to_matrix() @ Ta) @ Rb
                    off = (head("Hips") - ref) * scale
                    loc = base.inverted() @ (Tai @ off)
                elif kind == "spine":
                    t = 0.5 * (k[1] + 1) / k[2]
                    P = (Tai @ slerp(dh, dc, t).to_matrix() @ Ta) @ Rb
                elif kind == "neck":
                    P = (Tai @ dc.to_matrix() @ Ta) @ Rb
                elif kind == "head":
                    P = (Tai @ dhead.to_matrix() @ Ta) @ Rb
                elif kind in ("jaw", "eye"):
                    P = (Tai @ delta(source_bone(k)).to_matrix() @ Ta) @ Rb
                else:
                    d = None
                    side = k[1]
                    if kind == "upperarm":
                        d = head(side + "ForeArm") - head(side + "Arm")
                    elif kind == "forearm":
                        d = head(side + "Hand") - head(side + "ForeArm")
                    elif kind == "hand":
                        bases = [head(side + n + "1") for n in ("Index", "Middle", "Ring", "Pinky") if (side + n + "1") in spb]
                        d = (sum(bases, Vector()) / len(bases) if bases else tail(side + "Hand")) - head(side + "Hand")
                    elif kind == "thigh":
                        d = head(side + "Leg") - head(side + "UpLeg")
                    elif kind == "calf":
                        d = head(side + "Foot") - head(side + "Leg")
                    elif kind == "foot":
                        d = tail(side + "Foot") - head(side + "Foot")
                    elif kind == "finger":
                        n = side + k[2].capitalize() + str(k[3])
                        if n in spb:
                            d = tail(n) - head(n)
                    if d is not None and d.length > 1e-6:
                        u = pd @ rdir[name]
                        S = aim(u.normalized(), (Tai @ d).normalized())
                        P = S @ base
            pose_arm[name] = P
            B = base.inverted() @ P
            pb = tgt.pose.bones[name]
            pb.rotation_quaternion = B.to_quaternion()
            pb.keyframe_insert("rotation_quaternion", frame=frame)
            if loc is not None:
                pb.location = loc
                pb.keyframe_insert("location", frame=frame)
    return keys


def rest_directions(tgt, keys):
    """Rest direction of every aimed bone, taken towards the head of the next bone in the chain
    (bone tails in many downloaded rigs point sideways, so they cannot be trusted)."""
    out = {}
    own = {b.name: b for b in tgt.data.bones}

    def toward(bone, other):
        v = other.head_local - bone.head_local if other is not None else None
        if v is None or v.length < 1e-9:
            v = bone.tail_local - bone.head_local
        return v.normalized()

    for k, bone in keys.items():
        kind = k[0]
        side = k[1] if len(k) > 1 else None
        nxt = None
        if kind == "upperarm":
            nxt = keys.get(("forearm", side))
        elif kind == "forearm":
            nxt = keys.get(("hand", side))
        elif kind == "hand":
            bases = [keys.get(("finger", side, f, 1)) for f in ("index", "middle", "ring", "pinky")]
            bases = [b for b in bases if b is not None]
            if bases:
                mean = sum((b.head_local for b in bases), Vector()) / len(bases)
                v = mean - bone.head_local
                out[bone.name] = v.normalized() if v.length > 1e-9 else toward(bone, None)
                continue
        elif kind == "thigh":
            nxt = keys.get(("calf", side))
        elif kind == "calf":
            nxt = keys.get(("foot", side))
        elif kind == "foot":
            nxt = keys.get(("toes", side))
        elif kind == "finger":
            if k[3] < 3:
                nxt = keys.get(("finger", side, k[2], k[3] + 1))
            else:
                prev = keys.get(("finger", side, k[2], k[3] - 1))
                if prev is not None:
                    v = bone.head_local - prev.head_local
                    out[bone.name] = v.normalized() if v.length > 1e-9 else toward(bone, None)
                    continue
        if kind in ("upperarm", "forearm", "hand", "thigh", "calf", "foot", "finger"):
            out[bone.name] = toward(bone, nxt)
    return out


def import_model(path):
    """Import a 3D file and return the new objects."""
    before = set(bpy.data.objects.keys())
    ext = os.path.splitext(path)[1].lower()
    if ext == ".obj":
        bpy.ops.wm.obj_import(filepath=path)
    elif ext == ".stl":
        bpy.ops.wm.stl_import(filepath=path)
    elif ext == ".ply":
        bpy.ops.wm.ply_import(filepath=path)
    elif ext == ".fbx":
        bpy.ops.import_scene.fbx(filepath=path)
    elif ext in (".glb", ".gltf"):
        bpy.ops.import_scene.gltf(filepath=path)
    elif ext == ".dae":
        bpy.ops.wm.collada_import(filepath=path)
    else:
        raise RuntimeError("Unsupported model file: " + path)
    return [o for o in bpy.data.objects if o.name not in before]


def make_prop(spec, name):
    size = [c / 100 for c in spec["size_cm"]]
    if spec["shape"] == "model":
        objs = import_model(spec["model"])
        root = bpy.data.objects.new(name, None)
        bpy.context.scene.collection.objects.link(root)
        for o in objs:
            if o.parent is None:
                o.parent = root
        meshes = [o for o in objs if o.type == "MESH"]
        if spec.get("fit_cm") and meshes:
            pts = [o.matrix_world @ Vector(c) for o in meshes for c in o.bound_box]
            dims = [max(p[i] for p in pts) - min(p[i] for p in pts) for i in range(3)]
            if max(dims) > 1e-9:
                root.scale = (spec["fit_cm"] / 100 / max(dims),) * 3
        return root
    if spec["shape"] == "box":
        bpy.ops.mesh.primitive_cube_add(size=1)
    elif spec["shape"] == "cylinder":
        bpy.ops.mesh.primitive_cylinder_add(radius=0.5, depth=1, vertices=24)
    else:
        bpy.ops.mesh.primitive_uv_sphere_add(radius=0.5)
    obj = bpy.context.active_object
    obj.name = name
    obj.scale = size
    return obj


def hand_frame(tgt, keys, side):
    """Basis (f, n, s) in the hand bone's local axes: f along the fingers, n the palm normal, s across the hand."""
    hb = keys[("hand", side)]
    rb = hb.matrix_local.to_3x3()
    rdir = rest_directions(tgt, keys)[hb.name]
    f = (rb.inverted() @ rdir).normalized()
    ix, pk = keys.get(("finger", side, "index", 1)), keys.get(("finger", side, "pinky", 1))
    across = (pk.head_local - ix.head_local) if ix and pk else Vector((1, 0, 0))
    across = rb.inverted() @ across
    n = f.cross(across).normalized()
    if n.length < 1e-6:
        n = f.orthogonal().normalized()
    s = f.cross(n).normalized()
    return f, n, s


def attach_prop(tgt, keys, spec):
    from mathutils import Euler
    side = spec["hand"]
    if ("hand", side) not in keys:
        print("Glo.Skel: no hand bone for the prop on side", side)
        return None
    name = f"GloSkel_Prop_{side}"
    prop = make_prop(spec, name)
    hb = keys[("hand", side)]
    holder = bpy.data.objects.new(name + "_grip", None)
    holder.empty_display_type = "ARROWS"
    holder.empty_display_size = 0.05
    bpy.context.scene.collection.objects.link(holder)
    for kind in ("COPY_LOCATION", "COPY_ROTATION"):
        c = holder.constraints.new(kind)
        c.target, c.subtarget = tgt, hb.name
    f, n, s = hand_frame(tgt, keys, side)
    axis = spec.get("axis", "along")
    cols = {"along": (n, s, f), "up": (s, f, n), "across": (f, n, s)}[axis]
    basis = Matrix((cols[0], cols[1], cols[2])).transposed()
    g = spec["grip_cm"]
    gv = (f * g[0] + n * g[1] + s * g[2]) / 100
    rot = Euler([math.radians(a) for a in spec["rotation_deg"]]).to_matrix()
    prop.parent = holder
    prop.matrix_parent_inverse = Matrix.Identity(4)
    m = (basis @ rot).to_4x4()
    m.translation = gv
    scale = prop.scale.copy()
    prop.matrix_basis = m
    prop.scale = scale
    held = spec.get("held")
    if held:
        fps = bpy.context.scene.render.fps / bpy.context.scene.render.fps_base
        a, b = int(round(held[0] * fps)) + 1, int(round(held[1] * fps)) + 1
        for prop_obj in [prop] + [o for o in prop.children_recursive]:
            for frame, hidden in ((bpy.context.scene.frame_start, True), (a, False), (b + 1, True)):
                prop_obj.hide_viewport = hidden
                prop_obj.hide_render = hidden
                prop_obj.keyframe_insert("hide_viewport", frame=frame)
                prop_obj.keyframe_insert("hide_render", frame=frame)
    return prop


def is_glo_source(obj):
    names = {b.name for b in obj.data.bones}
    return {"Hips", "Chest", "LUpLeg", "RUpLeg"} <= names


def find_target(name=""):
    if name:
        if name not in bpy.data.objects or bpy.data.objects[name].type != "ARMATURE":
            raise RuntimeError(f"There is no armature named '{name}' in this file.")
        return bpy.data.objects[name]
    view = bpy.context.view_layer
    act = view.objects.active
    if act:
        if act.type == "ARMATURE" and not is_glo_source(act):
            return act
        for m in act.modifiers:
            if m.type == "ARMATURE" and m.object:
                return m.object
        if act.parent and act.parent.type == "ARMATURE":
            return act.parent
    for o in view.objects:
        if o.type == "ARMATURE" and o.select_get() and not is_glo_source(o):
            return o
    arms = [o for o in bpy.data.objects if o.type == "ARMATURE" and not is_glo_source(o)]
    if len(arms) == 1:
        return arms[0]
    if not arms:
        raise RuntimeError("There is no character armature in this scene. Import or open your model first "
                           "(.fbx / .vrm / .pmx / .blend), then run the script again.")
    raise RuntimeError("Several armatures found (" + ", ".join(o.name for o in arms) + "). "
                       "Click the one you want (or its mesh) and run the script again.")


ARKIT_TO_VRM = {
    "blink": [("eyeBlinkLeft", .5), ("eyeBlinkRight", .5)], "blinkl": [("eyeBlinkLeft", 1)], "blinkr": [("eyeBlinkRight", 1)],
    "a": [("jawOpen", 1)], "aa": [("jawOpen", 1)],
    "i": [("mouthSmileLeft", .5), ("mouthSmileRight", .5)], "ih": [("mouthSmileLeft", .5), ("mouthSmileRight", .5)],
    "u": [("mouthPucker", 1)], "ou": [("mouthPucker", 1)],
    "e": [("mouthStretchLeft", .5), ("mouthStretchRight", .5)], "ee": [("mouthStretchLeft", .5), ("mouthStretchRight", .5)],
    "o": [("mouthFunnel", 1)], "oh": [("mouthFunnel", 1)],
    "joy": [("mouthSmileLeft", .5), ("mouthSmileRight", .5)],
    "angry": [("browDownLeft", .5), ("browDownRight", .5)], "sorrow": [("browInnerUp", 1)],
    "surprised": [("browInnerUp", .5), ("eyeWideLeft", .25), ("eyeWideRight", .25)],
}


def norm_name(n):
    return re.sub(r"[^a-z0-9]", "", re.sub(r"^(blendshape\d*|vrc|v|mouth|key)[._ ]", "", n.lower()))


def apply_blendshapes(tgt, path, face_map=None):
    """Key the model's shape keys from the face file (ARKit names; VRM presets by approximation)."""
    with open(path, encoding="utf8") as fh:
        data = json.load(fh)
    names = data["names"]
    col = {norm_name(n): i for i, n in enumerate(names)}
    col_exact = {n.lower(): i for i, n in enumerate(names)}
    frames = data["frames"]
    start = bpy.context.scene.frame_start
    matched, unmatched = [], []
    meshes = [o for o in bpy.data.objects if o.type == "MESH" and o.data.shape_keys
              and (o.parent == tgt or any(m.type == "ARMATURE" and m.object == tgt for m in o.modifiers))]
    for o in meshes or [o for o in bpy.data.objects if o.type == "MESH" and o.data.shape_keys]:
        for kb in o.data.shape_keys.key_blocks:
            if kb == o.data.shape_keys.reference_key:
                continue
            recipe = None
            if face_map and kb.name in face_map:
                recipe = list(face_map[kb.name].items())
            elif kb.name.lower() in col_exact:
                recipe = [(names[col_exact[kb.name.lower()]], 1.0)]
            elif norm_name(kb.name) in col:
                recipe = [(names[col[norm_name(kb.name)]], 1.0)]
            elif norm_name(kb.name) in ARKIT_TO_VRM:
                recipe = ARKIT_TO_VRM[norm_name(kb.name)]
            if not recipe:
                unmatched.append(kb.name)
                continue
            idx = [(names.index(n), w) for n, w in recipe if n in names]
            if not idx:
                unmatched.append(kb.name)
                continue
            for i, row in enumerate(frames):
                kb.value = max(0.0, min(1.0, sum(row[j] * w for j, w in idx)))
                kb.keyframe_insert("value", frame=start + i)
            matched.append(kb.name)
    print(f"Glo.Skel: face shape keys keyed: {len(matched)}; without a match: {len(unmatched)}"
          + (f" (e.g. {', '.join(unmatched[:8])})" if unmatched else ""))
    return matched, unmatched


def run(bvh_path, target_name="", keep_source=False, set_fps=True, parts=ALL_GROUPS, face_map=None):
    tgt = find_target(target_name)
    sc = bpy.context.scene
    had_animation = tgt.animation_data is not None and tgt.animation_data.action is not None
    prev_end = sc.frame_end
    before = set(bpy.data.objects.keys())
    bpy.ops.import_anim.bvh(filepath=bvh_path, axis_forward="-Z", axis_up="Y", global_scale=1.0,
                            frame_start=1, use_fps_scale=False, update_scene_fps=set_fps and not had_animation,
                            update_scene_duration=True)
    src = [o for o in bpy.data.objects if o.name not in before and o.type == "ARMATURE"][0]
    try:
        bpy.context.view_layer.objects.active = tgt
        for o in bpy.context.view_layer.objects:
            o.select_set(False)
        tgt.select_set(True)
        keys = retarget(src, tgt, tuple(parts))
    except Exception:
        bpy.data.objects.remove(src, do_unlink=True)
        raise
    if not keep_source:
        bpy.data.objects.remove(src, do_unlink=True)
    if had_animation:
        sc.frame_end = max(prev_end, sc.frame_end)
    spec_path = bvh_path + ".prop.json"
    if os.path.exists(spec_path) and "body" in parts:
        try:
            with open(spec_path, encoding="utf8") as fh:
                attach_prop(tgt, keys, json.load(fh))
        except Exception as e:
            print("Glo.Skel: could not attach the prop:", e)
    face_path = bvh_path + ".blendshapes.json"
    if "face" in parts and os.path.exists(face_path):
        try:
            apply_blendshapes(tgt, face_path, face_map)
        except Exception as e:
            print("Glo.Skel: could not apply the face shape keys:", e)
    return tgt, keys


PART_CHOICES = {"all": ALL_GROUPS, "body": ("body",), "hands": ("hands",), "face": ("face",),
                "body+hands": ("body", "hands")}
FACE_MAP_PATH = r""


def load_face_map(path):
    if not path:
        return None
    with open(path, encoding="utf8") as fh:
        return json.load(fh)


class GLOSKEL_OT_apply_bvh(bpy.types.Operator, ImportHelper):
    bl_idname = "glo_skel.apply_bvh"
    bl_label = "Apply Glo.Skel BVH to the active armature"
    filename_ext = ".bvh"
    filter_glob: bpy.props.StringProperty(default="*.bvh", options={"HIDDEN"})
    parts: bpy.props.EnumProperty(
        name="What to take from this file",
        items=[("all", "Everything", "body, hands and face"), ("body", "Body only", "hips, spine, arms, legs"),
               ("body+hands", "Body and fingers", ""), ("hands", "Fingers only", ""),
               ("face", "Face only", "head, jaw, eyes and the face shape keys")],
        default="all")

    def execute(self, context):
        try:
            tgt, keys = run(self.filepath, TARGET_ARMATURE, KEEP_SOURCE, SET_SCENE_FPS, PART_CHOICES[self.parts],
                            load_face_map(FACE_MAP_PATH))
        except Exception as e:
            self.report({"ERROR"}, str(e))
            return {"CANCELLED"}
        self.report({"INFO"}, f"Glo.Skel: {self.parts} applied to '{tgt.name}', {len(keys)} bones matched")
        return {"FINISHED"}


def parse_args(args):
    """-- file.bvh [Armature]   or   -- --src body.bvh:body,hands --src face.bvh:face [--armature Name] [--face-map map.json]   or   -- --project character.glo.json"""
    sources, target, face_map, i, positional = [], TARGET_ARMATURE, FACE_MAP_PATH, 0, []
    while i < len(args):
        a = args[i]
        if a == "--src":
            path, _, part = args[i + 1].rpartition(":") if ":" in args[i + 1][2:] else (args[i + 1], "", "all")
            groups = tuple(g for p_ in (part or "all").split(",") for g in PART_CHOICES.get(p_, ()))
            sources.append((path, groups or ALL_GROUPS))
            i += 2
        elif a == "--project":
            base = os.path.dirname(os.path.abspath(args[i + 1]))
            with open(args[i + 1], encoding="utf8") as fh:
                proj = json.load(fh)
            for sec in proj.get("sections", []):
                groups = tuple(g for p_ in sec.get("parts", "all").split(",") for g in PART_CHOICES.get(p_, ()))
                sources.append((os.path.join(base, sec["bvh"]), groups or ALL_GROUPS))
            target = proj.get("armature") or target
            i += 2
        elif a == "--armature":
            target = args[i + 1]
            i += 2
        elif a == "--face-map":
            face_map = args[i + 1]
            i += 2
        else:
            positional.append(a)
            i += 1
    sources.sort(key=lambda s: s[1] == ("face",))
    if positional and not sources:
        sources.append((positional[0], ALL_GROUPS))
        if len(positional) > 1:
            target = positional[1]
    return sources, target, load_face_map(face_map)


def main():
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    sources, target, face_map = parse_args(args)
    if not sources and BVH_PATH:
        sources = [(BVH_PATH, ALL_GROUPS)]
    if not sources:
        try:
            bpy.utils.unregister_class(GLOSKEL_OT_apply_bvh)
        except RuntimeError:
            pass
        bpy.utils.register_class(GLOSKEL_OT_apply_bvh)
        bpy.ops.glo_skel.apply_bvh("INVOKE_DEFAULT")
        return
    for path, groups in sources:
        if not os.path.exists(path):
            raise RuntimeError("File not found: " + path)
        tgt, keys = run(path, target, KEEP_SOURCE, SET_SCENE_FPS, groups, face_map)
        print(f"Glo.Skel: {', '.join(groups)} from {os.path.basename(path)} applied to '{tgt.name}', {len(keys)} bones matched")


if __name__ == "__main__":
    main()
