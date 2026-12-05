# Put the animation on your own model

`apply_bvh_to_model.py` takes a `.bvh` made by Glo.Skel and applies it to a ready-made character in Blender
(Mixamo, VRM, Rigify-like, MMD and most rigs with normal bone names). It keyframes the model's own bones,
so you keep your mesh, weights and materials.

## In Blender

1. Open your character (`.blend`, or import the `.fbx` / `.vrm` / `.pmx`).
2. Switch to the **Scripting** workspace and open `apply_bvh_to_model.py`.
3. Click the model's armature so it is the active object (or set `TARGET_ARMATURE = "Name"` at the top of the script).
4. Press **Run Script**. A file window opens: pick the `.bvh`. The scene frame range and fps are set from it.

If you prefer to type the path, set `BVH_PATH = r"C:\path\to\animation.bvh"` at the top. Keep the `r` before the quote
(or use `/` instead of `\`), otherwise Python fails with a `unicodeescape` error.

From the command line:

```
blender model.blend -b --python apply_bvh_to_model.py -- animation.bvh ArmatureName
```

## What it does

- Recognises bones by name: Mixamo (`mixamorig:LeftArm`), VRM (`J_Bip_L_UpperArm`, `leftUpperArm`),
  Rigify-style (`upper_arm.L`), MMD (Japanese names) and similar.
- Hips, spine, neck and head follow the rotation of the source. Arms, forearms, hands, legs and every finger bone
  are aimed in the same direction as the source bones. Because of that it works for both T-pose and A-pose
  models and for different proportions.
- Hip movement is scaled by the height ratio of the two skeletons.
- The rig's own animation is left alone: the result goes into a new action called `GloSkel`.
- The direction of a bone is taken towards the next bone of the chain, so rigs with odd bone tails work too.

## Mixing animations from different videos (body from one, face from another)

Every `.bvh` can be applied "in parts" and the parts of several files end up in the same animation of the same model:

```
python video2bvh.py walk.mp4 body.bvh --plus --hands smart --parts armL,armR,legL,legR,torso,handL,handR
python face2bvh.py talking_head.mp4 face.bvh
blender model.blend -b --python apply_bvh_to_model.py -- --src body.bvh:body,hands --src face.bvh:face --armature Girl
```

- Parts: `body` (hips, spine, arms, legs), `hands` (fingers), `face` (neck, head, jaw, eyes and the face shape keys), `all`.
  In Blender's window the "What to take from this file" list does the same: run the script once per file, body first, then the face.
- The second file adds to the same action (`GloSkel`); bones that file does not drive keep what the first one gave them.
  The scene's last frame becomes the longest of the files; a shorter animation holds its last pose.
- **Face only:** `face2bvh.py` (or "Face only" in the menu) works on a close-up where shoulders are not in the frame:
  it gives the head turn and tilt, jaw and eyes, plus `<file>.bvh.blendshapes.json` with 52 face shape values.
- **Face shape keys:** the script keys the model's shape keys from that JSON. It understands the ARKit names (`jawOpen`, `eyeBlinkLeft`,
  `mouthSmileRight`...), and approximates VRM presets (`Blink`, `A`, `I`, `U`, `E`, `O`, `Joy`, `Angry`, `Sorrow`, `Surprised`).
  Anything else: `--face-map map.json` with `{"MyShapeKey": {"jawOpen": 1.0, "mouthSmileLeft": 0.5}}`. The script prints the names it could not match.

- **Project file:** `-- --project character.glo.json` (made by the "Character build" menu page) applies every section in one go; the face is always applied last.

## A held object (cup, phone, sword, your own 3D model)

Tell Glo.Skel what the person holds and it adds a marker bone in the hand (`RProp` / `LProp`) and writes `animation.bvh.prop.json`
next to the `.bvh`. When you apply the animation with this script, the object appears in Blender and follows the hand.

```
python video2bvh.py clip.mp4 out.bvh --plus --prop cup --prop-hand R
python video2bvh.py clip.mp4 out.bvh --plus --prop sword --prop-hand L --prop-size 4,1,110
python video2bvh.py clip.mp4 out.bvh --plus --prop my_cup.fbx --prop-size 12
python video2bvh.py clip.mp4 out.bvh --plus --prop my_prop.json
```

- Presets: `cup`, `bottle`, `phone`, `book`, `stick`, `sword`, `ball`, `box`. Or a `.json` with parameters, or a 3D file (`.obj .stl .fbx .glb .gltf .dae .ply`).
  For a model, `--prop-size` is the length of its longest side in cm (the model is scaled to it).
- Parameters in the `.json`: `shape` (`box`, `cylinder`, `sphere`, `model`), `size_cm` (width, thickness, length), `hand` (`L`/`R`),
  `axis` (`along` the fingers, `up` from the palm, `across` the hand), `grip_cm` (where the grip is: along the fingers, up, across),
  `rotation_deg` (extra turn), `model` (path), `fit_cm`, `held` (`[from_sec, to_sec]`; hidden outside it).
- In the menu: "Prop in hand" opens a page with the same options.
- In Blender the prop hangs on an empty called `GloSkel_Prop_R_grip` that follows the hand: select that empty and move or rotate it once to set the grip
  exactly the way you want, the whole animation follows.
- Does not do (yet): finding the object in the video by itself, two-handed grips, an object that leaves the hand.

## Limits

- Twist around a bone is not copied (forearm and wrist roll), only its direction.
- Jaw, eyes and toes are not driven.
- Needs the `Full` human mode for fingers (`--plus`); the basic skeleton has no fingers.
- Bones with unusual names stay in the rest pose; the script prints how many bones it matched.
- Tested on generated Mixamo-style rigs in T-pose and A-pose (direction error of limbs 0 degrees, torso about 2.5 degrees).
  Not yet tried on a real downloaded character: if a rig does not match, send the bone names.

## First-person camera

`first_person.py` adds a camera `FP_Camera` that moves like the head of the person in the Glo.Skel BVH, and hides every bone except the arms (an arms-only view like in shooters).

1. Import the BVH from Glo.Skel: File > Import > Motion Capture (.bvh). For running, use "In place" and "Seamless loop".
2. Select the armature, open the Scripting tab, load `first_person.py` and press Run Script.
3. Change the values at the top of the file: `BOB` (strength of the head bob, 0-1), `TURN` (how much the camera follows the head turns), `HORIZON` (levels the horizon, 0-1), `SMOOTH` (smoothing in frames), `FOV`, `ARMS_ONLY`.

The camera follows the head itself, not the shoulders, so the picture does not swing with the torso while running. If the head looks down in the video, `HORIZON` lifts it. The bones `Head`, `LArm` and `RArm` are required.
