import math
import os
import sys

import bpy
import mathutils

argv = sys.argv[sys.argv.index("--") + 1:]
bvh, outdir = argv[0], argv[1]
still = int(argv[2]) if len(argv) > 2 and argv[2] != "-" else None
FACE = "noface" not in argv
CAMS = {"front": (0, 0), "q45": (45, 0), "side": (90, 0), "high": (0, 30)}
W, H = 540, 960

MODEL = argv[argv.index("--model") + 1] if "--model" in argv else None

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
if MODEL:
    import importlib.util
    spec = importlib.util.spec_from_file_location("glo_apply", os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "blender", "apply_bvh_to_model.py"))
    glo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(glo)
    new = glo.import_model(MODEL)
    tgt = [o for o in new if o.type == "ARMATURE"][0]
    glo.run(bvh, tgt.name)
    sc.frame_start = 1
    sc.frame_end = int(next(l for l in open(bvh, encoding="utf8") if l.startswith("Frames:")).split()[1])
else:
    bpy.ops.import_anim.bvh(filepath=bvh, axis_forward="-Z", axis_up="Y", global_scale=1.0, rotate_mode="NATIVE",
                            use_fps_scale=False, update_scene_fps=True, update_scene_duration=True)
    arm = bpy.context.object
    bones = arm.data.bones
    head = lambda n: mathutils.Vector(bones[n].head_local)

if not MODEL:
    SEG = [
        ("Hips", "Chest", 0.15, "shirt"), ("LArm", "RArm", 0.05, "shirt"),
        ("LArm", "LForeArm", 0.045, "shirt"), ("LForeArm", "LHand", 0.035, "skin"), ("LHand", "LMiddle1", 0.03, "skin"),
        ("RArm", "RForeArm", 0.045, "shirt"), ("RForeArm", "RHand", 0.035, "skin"), ("RHand", "RMiddle1", 0.03, "skin"),
        ("LUpLeg", "RUpLeg", 0.085, "pants"),
        ("LUpLeg", "LLeg", 0.075, "pants"), ("LLeg", "LFoot", 0.055, "pants"),
        ("RUpLeg", "RLeg", 0.075, "pants"), ("RLeg", "RFoot", 0.055, "pants"),
        ("Chest", "Head", 0.05, "skin"),
    ]
    COL = {"skin": (0.85, 0.62, 0.5, 1), "shirt": (0.12, 0.2, 0.55, 1), "pants": (0.07, 0.07, 0.09, 1), "shoe": (0.9, 0.9, 0.9, 1), "dark": (0.03, 0.025, 0.02, 1), "lips": (0.45, 0.15, 0.13, 1), "hair": (0.09, 0.06, 0.04, 1)}
    mats = {}
    for k, c in COL.items():
        m = bpy.data.materials.new(k)
        m.use_nodes = True
        m.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = c
        m.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.8
        mats[k] = m


    def cyl(a, b, r, group, mat, name):
        d = b - a
        mid = (a + b) / 2
        bpy.ops.mesh.primitive_cylinder_add(vertices=16, radius=r, depth=max(d.length, 1e-3), location=mid)
        o = bpy.context.object
        o.rotation_mode = "QUATERNION"
        o.rotation_quaternion = d.to_track_quat("Z", "Y")
        bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
        return finish(o, group, mat, name)


    def sphere(c, r, group, mat, name, scale=(1, 1, 1)):
        bpy.ops.mesh.primitive_uv_sphere_add(radius=r, location=c, segments=24, ring_count=12)
        o = bpy.context.object
        o.scale = scale
        bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
        return finish(o, group, mat, name)


    def box(c, size, group, mat, name):
        bpy.ops.mesh.primitive_cube_add(size=1, location=c)
        o = bpy.context.object
        o.scale = size
        bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
        return finish(o, group, mat, name)


    def finish(o, group, mat, name):
        o.name = name
        o.data.materials.append(mats[mat])
        o.vertex_groups.new(name=group).add(range(len(o.data.vertices)), 1.0, "REPLACE")
        mod = o.modifiers.new("arm", "ARMATURE")
        mod.object = arm
        o.parent = arm
        return o


    act = arm.animation_data.action
    sc.frame_start = 1
    sc.frame_end = int(round(act.frame_range[1]))
    sc.frame_set(sc.frame_start)
    for i, (a, b, r, mat) in enumerate(SEG):
        cyl(head(a), head(b), r, a, mat, f"seg{i}")
    hd = head("Head")
    sphere(hd + mathutils.Vector((0, 0, 0.11 if not FACE else 0.05)), 0.105, "Head", "skin", "skull", (0.9, 1.0, 1.1 if not FACE else 1.18))
    sphere(head("Hips"), 0.0001, "Hips", "pants", "dummy")
    for s in "LR":
        f = head(s + "Foot")
        box(f + mathutils.Vector((0, -0.09, 0.0)), (0.09, 0.24, 0.07), s + "Foot", "shoe", f"foot{s}")
        sphere(head(s + "Hand") + mathutils.Vector((0, 0, 0)), 0.045, s + "Hand", "skin", f"palm{s}")
        if FACE:
            for fg in ("Index", "Middle", "Ring", "Pinky", "Thumb"):
                a, b = head(f"{s}{fg}1"), head(f"{s}{fg}3")
                cyl(a, b + (b - a) * 0.4, 0.011 if fg != "Thumb" else 0.013, f"{s}{fg}1", "skin", f"finger{s}{fg}")
    if FACE:
        fw = mathutils.Vector((0, -1, 0))
        for s in "LR":
            sphere(head("Eye" + s) + fw * 0.0, 0.016, "Head", "dark", "eye" + s)
        mid = (head("EyeL") + head("EyeR")) / 2
        sphere(mid + fw * 0.015 + mathutils.Vector((0, 0, -0.025)), 0.016, "Head", "skin", "nose", (1, 1.3, 1.4))
        box(mid + fw * -0.008 + mathutils.Vector((0, 0, -0.06)), (0.05, 0.012, 0.012), "Head", "lips", "mouth")
        sphere(hd + mathutils.Vector((0, 0.02, 0.085)), 0.104, "Head", "hair", "hair", (0.95, 1.0, 1.0))
        for s, sg in (("L", 1), ("R", -1)):
            sphere(hd + mathutils.Vector((sg * 0.093, 0.01, 0.035)), 0.022, "Head", "skin", "ear" + s, (0.6, 1, 1.3))
bpy.ops.mesh.primitive_plane_add(size=30, location=(0, 0, -0.005))
fl = bpy.context.object
fm = bpy.data.materials.new("floor")
fm.use_nodes = True
nt = fm.node_tree
chk = nt.nodes.new("ShaderNodeTexChecker")
chk.inputs["Scale"].default_value = 24
chk.inputs["Color1"].default_value = (0.55, 0.55, 0.5, 1)
chk.inputs["Color2"].default_value = (0.35, 0.35, 0.33, 1)
nt.links.new(chk.outputs["Color"], nt.nodes["Principled BSDF"].inputs["Base Color"])
fl.data.materials.append(fm)
sun = bpy.data.lights.new("sun", "SUN")
sun.energy = 3.0
so = bpy.data.objects.new("sun", sun)
bpy.context.collection.objects.link(so)
so.rotation_euler = (math.radians(50), 0, math.radians(30))
world = bpy.data.worlds.new("w")
sc.world = world
world.use_nodes = True
world.node_tree.nodes["Background"].inputs["Color"].default_value = (0.72, 0.78, 0.85, 1)
world.node_tree.nodes["Background"].inputs["Strength"].default_value = 1.0

sc.render.engine = "BLENDER_EEVEE"
sc.render.resolution_x, sc.render.resolution_y = W, H
sc.render.resolution_percentage = 100
cam_d = bpy.data.cameras.new("cam")
cam_d.lens = 50
cam_d.sensor_fit = "VERTICAL"
cam_d.sensor_height = 36
cam = bpy.data.objects.new("cam", cam_d)
bpy.context.collection.objects.link(cam)
sc.camera = cam
if MODEL:
    fwd = mathutils.Vector((0, -1, 0))
else:
    fwd = (head("EyeL") + head("EyeR")) / 2 - head("Head")
    fwd = mathutils.Vector((fwd.x, fwd.y, 0)).normalized()
target = mathutils.Vector((0, 0, 0.92))
os.makedirs(outdir, exist_ok=True)
for name, (yaw, elev) in CAMS.items():
    dist = 3.5
    d = mathutils.Matrix.Rotation(math.radians(yaw), 3, "Z") @ fwd
    pos = target + d * dist * math.cos(math.radians(elev)) + mathutils.Vector((0, 0, dist * math.sin(math.radians(elev))))
    cam.location = pos
    cam.rotation_euler = (target - pos).to_track_quat("-Z", "Y").to_euler()
    if still is not None:
        sc.frame_set(still)
        sc.render.image_settings.file_format = "PNG"
        sc.render.filepath = os.path.join(outdir, f"{name}.png")
        bpy.ops.render.render(write_still=True)
    else:
        sc.render.image_settings.media_type = "VIDEO"
        sc.render.image_settings.file_format = "FFMPEG"
        sc.render.ffmpeg.format = "MPEG4"
        sc.render.ffmpeg.codec = "H264"
        sc.render.ffmpeg.constant_rate_factor = "HIGH"
        sc.render.filepath = os.path.join(outdir, f"{name}.mp4")
        bpy.ops.render.render(animation=True)
print("done", sc.frame_start, sc.frame_end)
