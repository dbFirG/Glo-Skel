import math

import bpy
from mathutils import Matrix, Quaternion, Vector

ARMATURE = ""
CAMERA_NAME = "FP_Camera"
BOB = 0.6
TURN = 0.5
HORIZON = 0.85
SMOOTH = 7
EYE_FORWARD = 0.09
EYE_UP = 0.07
FOV = 85.0
ARMS_ONLY = True
CLIP_START = 0.02

ARM_WORDS = ("Arm", "ForeArm", "Hand", "Thumb", "Index", "Middle", "Ring", "Pinky", "Prop")


def find_armature():
    if ARMATURE:
        return bpy.data.objects[ARMATURE]
    o = bpy.context.active_object
    if o is not None and o.type == "ARMATURE":
        return o
    for o in bpy.context.selected_objects:
        if o.type == "ARMATURE":
            return o
    raise RuntimeError("Select the armature that holds the Glo.Skel animation, or set ARMATURE.")


def frame_span(arm):
    ad = arm.animation_data
    if ad and ad.action:
        a, b = ad.action.frame_range
        return int(a), int(b)
    return bpy.context.scene.frame_start, bpy.context.scene.frame_end


def smooth_vectors(vs, n):
    out = []
    for i in range(len(vs)):
        lo, hi = max(0, i - n), min(len(vs), i + n + 1)
        acc = Vector((0, 0, 0))
        for v in vs[lo:hi]:
            acc += v
        out.append(acc / (hi - lo))
    return out


def smooth_quats(qs, n):
    fixed = [qs[0].copy()]
    for q in qs[1:]:
        q = q.copy()
        if fixed[-1].dot(q) < 0:
            q.negate()
        fixed.append(q)
    out = []
    for i in range(len(fixed)):
        lo, hi = max(0, i - n), min(len(fixed), i + n + 1)
        acc = Quaternion((0, 0, 0, 0))
        for q in fixed[lo:hi]:
            acc = Quaternion((acc.w + q.w, acc.x + q.x, acc.y + q.y, acc.z + q.z))
        acc.normalize()
        out.append(acc)
    return out


def sample(arm, a, b):
    sc = bpy.context.scene
    pb = arm.pose.bones
    need = ("Head", "LArm", "RArm")
    for n in need:
        if n not in pb:
            raise RuntimeError(f"No bone {n}: the first-person camera needs a Glo.Skel armature with head and arms.")
    pos, rot = [], []
    W = arm.matrix_world
    W3 = W.to_3x3()
    bones = arm.data.bones
    up0 = Vector((0, 0, 1))
    right0 = W3 @ (bones["RArm"].head_local - bones["LArm"].head_local)
    right0 = (right0 - up0 * right0.dot(up0)).normalized()
    fwd0 = up0.cross(right0).normalized()
    base = Matrix(((right0.x, up0.x, -fwd0.x), (right0.y, up0.y, -fwd0.y), (right0.z, up0.z, -fwd0.z)))
    rest_head = (W3 @ bones["Head"].matrix_local.to_3x3()).to_quaternion().to_matrix()
    for f in range(a, b + 1):
        sc.frame_set(f)
        bpy.context.view_layer.update()
        head = pb["Head"]
        now = (W3 @ head.matrix.to_3x3()).to_quaternion().to_matrix()
        rel = now @ rest_head.inverted()
        eye = W @ head.head + rel @ (up0 * EYE_UP + fwd0 * EYE_FORWARD)
        pos.append(eye)
        rot.append((rel @ base).to_quaternion())
    return pos, rot


def build_camera(a, pos, rot):
    cam = bpy.data.objects.get(CAMERA_NAME)
    if cam is None:
        data = bpy.data.cameras.new(CAMERA_NAME)
        cam = bpy.data.objects.new(CAMERA_NAME, data)
        bpy.context.scene.collection.objects.link(cam)
    cam.data.angle = math.radians(FOV)
    cam.data.clip_start = CLIP_START
    cam.rotation_mode = "QUATERNION"
    if cam.animation_data:
        cam.animation_data_clear()
    low = smooth_vectors(pos, SMOOTH)
    calm = smooth_quats(rot, SMOOTH)
    pitches = [math.asin(max(-1.0, min(1.0, (q @ Vector((0, 0, -1))).z))) for q in rot]
    lift = Quaternion((1, 0, 0), -HORIZON * sum(pitches) / len(pitches))
    for i, f in enumerate(range(a, a + len(pos))):
        p = low[i] + (pos[i] - low[i]) * BOB
        q = calm[i].slerp(rot[i], TURN) @ lift
        cam.location = p
        cam.rotation_quaternion = q
        cam.keyframe_insert("location", frame=f)
        cam.keyframe_insert("rotation_quaternion", frame=f)
    return cam


def hide_body(arm):
    for bone in arm.data.bones:
        keep = any(w in bone.name for w in ARM_WORDS) or bone.name in ("Hips", "Chest")
        bone.hide = not keep or bone.name in ("Hips", "Chest")


def main():
    arm = find_armature()
    a, b = frame_span(arm)
    pos, rot = sample(arm, a, b)
    cam = build_camera(a, pos, rot)
    if ARMS_ONLY:
        hide_body(arm)
    sc = bpy.context.scene
    sc.camera = cam
    sc.frame_start, sc.frame_end = a, b
    sc.frame_set(a)
    return {"camera": cam.name, "frames": [a, b]}


if __name__ == "__main__":
    print(main())
