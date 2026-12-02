import json
import os
import struct

import numpy as np

import video2bvh as v

FORMATS = ["bvh", "glb", "bvh+glb"]


def parse_bvh(path):
    with open(path, encoding="utf8") as fh:
        lines = [ln.strip() for ln in fh if ln.strip()]
    joints, stack, i = [], [], 1
    while lines[i] != "MOTION":
        ln = lines[i].split()
        if ln[0] in ("ROOT", "JOINT"):
            joints.append({"name": ln[1], "parent": stack[-1] if stack else -1, "offset": None, "chan": []})
            stack.append(len(joints) - 1)
        elif ln[0] == "End":
            stack.append(None)
        elif ln[0] == "OFFSET" and stack[-1] is not None:
            joints[stack[-1]]["offset"] = [float(x) for x in ln[1:4]]
        elif ln[0] == "CHANNELS" and stack[-1] is not None:
            joints[stack[-1]]["chan"] = ln[2:]
        elif ln[0] == "}":
            stack.pop()
        i += 1
    n = int(lines[i + 1].split()[1])
    dt = float(lines[i + 2].split()[2])
    data = np.array([[float(x) for x in ln.split()] for ln in lines[i + 3:i + 3 + n]])
    return joints, data, dt


def quat(R):
    t = np.trace(R)
    if t > 0:
        s = np.sqrt(t + 1) * 2
        q = [(R[2, 1] - R[1, 2]) / s, (R[0, 2] - R[2, 0]) / s, (R[1, 0] - R[0, 1]) / s, s / 4]
    else:
        k = int(np.argmax(np.diag(R)))
        a, b = (k + 1) % 3, (k + 2) % 3
        s = np.sqrt(1 + R[k, k] - R[a, a] - R[b, b]) * 2
        q = [0.0] * 4
        q[k] = s / 4
        q[a] = (R[a, k] + R[k, a]) / s
        q[b] = (R[b, k] + R[k, b]) / s
        q[3] = (R[b, a] - R[a, b]) / s
    q = np.array(q)
    return q / np.linalg.norm(q)


def bvh_to_glb(path, out=None):
    out = out or os.path.splitext(path)[0] + ".glb"
    joints, data, dt = parse_bvh(path)
    n, nj = len(data), len(joints)
    col, quats, trans = 0, [], None
    for j in joints:
        ch = j["chan"]
        pos = [c for c in ch if c.endswith("position")]
        if pos:
            trans = data[:, col:col + 3]
            col += 3
        ang = data[:, col:col + 3]
        col += 3
        order = "".join(c[0] for c in ch if c.endswith("rotation"))
        qs = np.array([quat(v.matrix_order(a, order)) for a in ang])
        for k in range(1, n):
            if np.dot(qs[k], qs[k - 1]) < 0:
                qs[k] = -qs[k]
        quats.append(qs)
    world = []
    for j in joints:
        p = np.array(j["offset"])
        world.append(p if j["parent"] < 0 else world[j["parent"]] + p)
    chunks, views, acc = [], [], []

    def add(arr, typ, comp, target=None, minmax=False):
        arr = np.ascontiguousarray(arr, dtype=np.float32 if comp == 5126 else np.uint16)
        raw = arr.tobytes()
        pad = (-len(raw)) % 4
        off = sum(len(c) for c in chunks)
        chunks.append(raw + b"\0" * pad)
        views.append({"buffer": 0, "byteOffset": off, "byteLength": len(raw), **({"target": target} if target else {})})
        a = {"bufferView": len(views) - 1, "componentType": comp, "count": len(arr), "type": typ}
        if minmax:
            a["min"], a["max"] = np.atleast_1d(arr.min(0)).tolist(), np.atleast_1d(arr.max(0)).tolist()
        acc.append(a)
        return len(acc) - 1

    nodes = []
    for idx, j in enumerate(joints):
        node = {"name": j["name"], "translation": [float(x) for x in j["offset"]]}
        kids = [k for k, jj in enumerate(joints) if jj["parent"] == idx]
        if kids:
            node["children"] = kids
        nodes.append(node)
    inv = np.zeros((nj, 16), np.float32)
    for k, w in enumerate(world):
        m = np.eye(4)
        m[:3, 3] = -w
        inv[k] = m.T.reshape(16)
    ibm = add(inv.reshape(nj, 16), "MAT4", 5126)
    tri = np.array([[0, 0, 0], [0.001, 0, 0], [0, 0.001, 0]], np.float32)
    pos_a = add(tri, "VEC3", 5126, 34962, True)
    jt_a = add(np.zeros((3, 4)), "VEC4", 5123, 34962)
    wt_a = add(np.tile([1.0, 0, 0, 0], (3, 1)), "VEC4", 5126, 34962)
    nodes.append({"name": "GloSkelMesh", "mesh": 0, "skin": 0})
    t = add(np.arange(n) * dt, "SCALAR", 5126, None, True)
    samplers, channels = [], []
    for idx, qs in enumerate(quats):
        samplers.append({"input": t, "output": add(qs, "VEC4", 5126), "interpolation": "LINEAR"})
        channels.append({"sampler": len(samplers) - 1, "target": {"node": idx, "path": "rotation"}})
    if trans is not None:
        samplers.append({"input": t, "output": add(trans, "VEC3", 5126), "interpolation": "LINEAR"})
        channels.append({"sampler": len(samplers) - 1, "target": {"node": 0, "path": "translation"}})
    doc = {"asset": {"version": "2.0", "generator": "Glo.Skel"}, "scene": 0,
           "scenes": [{"nodes": [0, nj]}], "nodes": nodes,
           "skins": [{"joints": list(range(nj)), "inverseBindMatrices": ibm, "skeleton": 0}],
           "meshes": [{"primitives": [{"attributes": {"POSITION": pos_a, "JOINTS_0": jt_a, "WEIGHTS_0": wt_a}}]}],
           "animations": [{"name": "GloSkel", "samplers": samplers, "channels": channels}],
           "accessors": acc, "bufferViews": views, "buffers": [{"byteLength": sum(len(c) for c in chunks)}]}
    js = json.dumps(doc, separators=(",", ":")).encode()
    js += b" " * ((-len(js)) % 4)
    bin_ = b"".join(chunks)
    with open(out, "wb") as fh:
        fh.write(struct.pack("<4sII", b"glTF", 2, 12 + 8 + len(js) + 8 + len(bin_)))
        fh.write(struct.pack("<I4s", len(js), b"JSON") + js)
        fh.write(struct.pack("<I4s", len(bin_), b"BIN\0") + bin_)
    return out


def apply_format(files, fmt):
    """Write the chosen format next to each .bvh; returns the final list of files."""
    if fmt == "bvh":
        return list(files)
    res = []
    for f in files:
        if f.endswith(".bvh"):
            g = bvh_to_glb(f)
            if fmt == "glb":
                for extra in (f, f + ".blendshapes.json", f + ".prop.json", f + ".fill.json"):
                    if extra != f and os.path.exists(extra):
                        os.replace(extra, g + extra[len(f):])
                os.remove(f)
                res.append(g)
            else:
                res.extend([f, g])
        else:
            res.append(f)
    return res
