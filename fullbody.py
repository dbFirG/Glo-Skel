import numpy as np

import video2bvh as v

X, Y, Z = np.array([1.0, 0, 0]), np.array([0.0, 1, 0]), np.array([0.0, 0, 1])
STANCE = 0.035
DROP = -0.025
BASE_ABD, BASE_FWD, BASE_ELBOW = 9.0, 3.0, 16.0
CURL = {"Index": (12, 20, 14), "Middle": (14, 22, 16), "Ring": (16, 24, 18), "Pinky": (18, 26, 20)}
FINGERS = ("Thumb", "Index", "Middle", "Ring", "Pinky")


def ry(deg):
    c, s = np.cos(np.radians(deg)), np.sin(np.radians(deg))
    return np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]])


def rx(deg):
    c, s = np.cos(np.radians(deg)), np.sin(np.radians(deg))
    return np.array([[1, 0, 0], [0, c, -s], [0, s, c]])


def unit(a):
    return a / (np.linalg.norm(a) + 1e-12)


def leg(joints, s, sg, Gh, Ph, target, yaw, pitch):
    l1 = -(joints[f"{s}UpLegRoll"][1][1] + joints[f"{s}Leg"][1][1])
    l2 = -joints[f"{s}Foot"][1][1]
    hip = Ph + Gh @ joints[f"{s}UpLeg"][1]
    d = target - hip
    dist = np.linalg.norm(d)
    u = d / (dist + 1e-12)
    reach = float(np.clip(dist, abs(l1 - l2) + 1e-3, l1 + l2 - 1e-3))
    alpha = np.arccos(np.clip((l1 * l1 + reach * reach - l2 * l2) / (2 * l1 * reach), -1, 1))
    pole = unit(Z - (Z @ u) * u)
    thigh = np.cos(alpha) * u + np.sin(alpha) * pole
    knee = hip + l1 * thigh
    shin = unit(hip + u * reach - knee)
    R_up = v.swing(-Y, Gh.T @ thigh)
    Gup = Gh @ R_up
    R_leg = v.swing(-Y, Gup.T @ shin)
    Gleg = Gup @ R_leg
    R_foot = Gleg.T @ (ry(yaw) @ rx(pitch))
    return v.euler_zxy(R_up), v.euler_zxy(R_leg), v.euler_zxy(R_foot)


def arm(sg, Rc, abd, fwd, elbow):
    a, p, e = np.radians(abd), np.radians(fwd), np.radians(elbow)
    d = unit(np.array([sg * np.sin(a) * np.cos(p), -np.cos(a) * np.cos(p), np.sin(p)]))
    R_arm = v.swing(X * sg, d)
    zp = unit(Z - (Z @ d) * d)
    f = np.cos(e) * d + np.sin(e) * zp
    R_fore = v.swing(X * sg, R_arm.T @ f)
    return v.euler_zxy(R_arm), v.euler_zxy(R_fore)


def solve(joints, rot, pos, ctl):
    """Stands the skeleton on its feet: legs by two-bone IK (feet stay planted while the pelvis moves),
    arms hanging in a relaxed A pose, fingers softly curled. Layered motion already in rot is kept on top."""
    n = len(pos)
    zero = np.zeros(n)
    g = lambda name: ctl.get(name, zero)
    keep = {j: rot[j].copy() for j in rot if j[1:] in ("Arm", "ForeArm", "Hand") or any(f in j for f in FINGERS)}
    pos[:, 1] += DROP
    hw = abs(joints["LUpLeg"][1][0])
    for f in range(n):
        Gh = v.matrix_zxy(rot["Hips"][f])
        Gc = Gh @ v.matrix_zxy(rot["Chest"][f])
        for s, sg in (("L", 1), ("R", -1)):
            target = np.array([sg * (hw + STANCE) + g(f"foot_{s}_x")[f], g(f"foot_{s}_y")[f], g(f"foot_{s}_z")[f]])
            up_, leg_, foot_ = leg(joints, s, sg, Gh, pos[f], target, sg * 6.0 + g(f"foot_{s}_yaw")[f], g(f"foot_{s}_pitch")[f])
            rot[f"{s}UpLeg"][f], rot[f"{s}Leg"][f], rot[f"{s}Foot"][f] = up_, leg_, foot_
            a_, fo_ = arm(sg, Gc, BASE_ABD + g(f"arm_{s}_abd")[f], BASE_FWD + g(f"arm_{s}_fwd")[f],
                          BASE_ELBOW + g(f"arm_{s}_elbow")[f])
            rot[f"{s}Arm"][f], rot[f"{s}ForeArm"][f] = a_, fo_
            for fi, name in enumerate(FINGERS[1:]):
                for j in range(3):
                    key = f"{s}{name}{j + 1}"
                    if key in rot:
                        rot[key][f] = [-sg * CURL[name][j] * (1 + g(f"curl_{s}")[f]), 0, 0]
    for j, base in keep.items():
        if j[1:] in ("Arm", "ForeArm", "Hand") or any(f in j for f in FINGERS):
            rot[j] += base
    for s in "LR":
        for j in (f"{s}ArmRoll", f"{s}UpLegRoll"):
            if j in rot:
                rot[j][:] = 0
