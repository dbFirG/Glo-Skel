import json
import os
import zlib

import numpy as np

JAW_DEG = 28.0
AXES = {"roll": 0, "pitch": 1, "yaw": 2}
TAU = 2 * np.pi


class Ctx:
    def __init__(self, rot, pos, blend, names, fps, k, seed, ctl=None):
        self.rot, self.pos, self.blend, self.k = rot, pos, blend, k
        self.full = ctl is not None
        self.ctl = ctl if ctl is not None else {}
        self.n = len(pos)
        self.fps = fps
        self.t = np.arange(self.n) / fps
        self.col = {nm: i for i, nm in enumerate(names)} if names is not None and blend is not None else {}
        self.rng = np.random.default_rng(seed)

    def ph(self, count=1):
        return self.rng.uniform(0, TAU, count) if count > 1 else float(self.rng.uniform(0, TAU))

    def put(self, name, signal):
        self.ctl.setdefault(name, np.zeros(self.n))
        self.ctl[name] += self.k * signal

    def arms(self, abd=0, fwd=0, elbow=0, curl=0):
        for s in "LR":
            self.put(f"arm_{s}_abd", abd)
            self.put(f"arm_{s}_fwd", fwd)
            self.put(f"arm_{s}_elbow", elbow)
            self.put(f"curl_{s}", curl)

    def arm(self, side, abd=0, fwd=0, elbow=0):
        self.put(f"arm_{side}_abd", abd)
        self.put(f"arm_{side}_fwd", fwd)
        self.put(f"arm_{side}_elbow", elbow)

    def foot(self, side, x=0, y=0, z=0, yaw=0, pitch=0):
        for nm, val in (("x", x), ("y", y), ("z", z), ("yaw", yaw), ("pitch", pitch)):
            self.put(f"foot_{side}_{nm}", val)

    def add(self, joint, axis, signal):
        if joint in self.rot:
            self.rot[joint][:, AXES[axis]] += self.k * signal

    def root(self, axis, signal):
        self.pos[:, {"x": 0, "y": 1, "z": 2}[axis]] += self.k * signal

    def face(self, name, signal):
        if name in self.col:
            c = self.col[name]
            self.blend[:, c] = np.clip(np.maximum(self.blend[:, c], self.k * signal), 0, 1)

    def has_face(self, name):
        return name in self.col

    def bump(self, t0, dur):
        x = (self.t - t0) / dur
        return np.where((x > 0) & (x < 1), 0.5 - 0.5 * np.cos(TAU * x), 0.0)

    def events(self, first, gap):
        t, out = self.rng.uniform(*first), []
        while self.n and t < self.t[-1]:
            out.append(t)
            t += self.rng.uniform(*gap)
        return out

    def steps(self, gap, amp, ease=0.35):
        times, vals, t = [0.0], [0.0], 0.0
        end = self.t[-1] + gap[1]
        while t < end:
            t += self.rng.uniform(*gap)
            times.append(t)
            vals.append(self.rng.uniform(-amp, amp))
        out = np.zeros(self.n)
        for i in range(len(times) - 1):
            m = (self.t >= times[i]) & (self.t < times[i + 1])
            x = np.clip((self.t[m] - times[i]) / ease, 0, 1)
            x = x * x * (3 - 2 * x)
            out[m] = vals[i] + (vals[i + 1] - vals[i]) * x
        return out

    def noise(self, freq, count=3):
        out = np.zeros(self.n)
        for i in range(count):
            out += np.sin(TAU * freq * (0.6 + 0.5 * i) * self.t + self.ph())
        return out / count * 1.4


def a_breath(c):
    s = np.sin(TAU * 0.27 * c.t + c.ph())
    c.add("Chest", "pitch", 1.1 * s)
    c.add("Head", "pitch", -0.3 * s)
    if c.full:
        c.add("Chest", "pitch", 0.8 * s)
        c.arms(abd=1.4 * s, elbow=1.0 * s)
        c.root("y", 0.0015 * s)


def a_headdrift(c):
    p = c.ph(4)
    yaw = 0.9 * np.sin(TAU * 0.11 * c.t + p[0]) + 0.4 * np.sin(TAU * 0.23 * c.t + p[1])
    c.add("Head", "yaw", yaw)
    if c.full:
        c.add("Chest", "yaw", 0.4 * yaw)
        c.add("Hips", "yaw", 0.15 * yaw)
    c.add("Head", "pitch", 0.6 * np.sin(TAU * 0.09 * c.t + p[2]))
    c.add("Head", "roll", 0.4 * np.sin(TAU * 0.14 * c.t + p[3]))


def blink_curve(c):
    out = np.zeros(c.n)
    down, up = max(1, round(0.07 * c.fps)), max(2, round(0.13 * c.fps))
    t = c.rng.uniform(0.8, 2.0)
    while t < c.t[-1]:
        i0 = int(t * c.fps)
        for i in range(down):
            if i0 + i < c.n:
                out[i0 + i] = max(out[i0 + i], (i + 1) / down)
        for i in range(up):
            if i0 + down + i < c.n:
                out[i0 + down + i] = max(out[i0 + down + i], 1 - (i + 1) / up)
        t += c.rng.uniform(2.4, 5.5) + (0.25 if c.rng.random() < 0.15 else 0)
    return out


def a_blink(c):
    if not c.has_face("eyeBlinkLeft"):
        return
    if max(c.blend[:, c.col["eyeBlinkLeft"]].max(), c.blend[:, c.col["eyeBlinkRight"]].max()) >= 0.3:
        return
    b = blink_curve(c)
    c.face("eyeBlinkLeft", b)
    c.face("eyeBlinkRight", b)


def a_talk(c):
    if not c.has_face("jawOpen") or c.blend[:, c.col["jawOpen"]].max() >= 0.1:
        return
    out = np.zeros(c.n)
    t = c.rng.uniform(0.3, 1.0)
    while t < c.t[-1]:
        length, rate, amp = c.rng.uniform(1.4, 3.2), c.rng.uniform(3.8, 5.2), c.rng.uniform(0.18, 0.5)
        a, b = int(t * c.fps), min(c.n, int((t + length) * c.fps))
        if b > a:
            tt = np.arange(b - a) / c.fps
            syl = 0.5 - 0.5 * np.cos(TAU * rate * tt)
            syl = syl * (0.55 + 0.45 * np.abs(np.sin(TAU * (rate / 2.7) * tt + c.ph())))
            out[a:b] = np.maximum(out[a:b], amp * syl * np.minimum(1.0, np.minimum(tt, length - tt) / 0.25))
        t += length + c.rng.uniform(0.8, 2.4)
    c.face("jawOpen", out)
    c.face("mouthFunnel", 0.35 * out)
    if c.full:
        c.arms(elbow=24 * out, fwd=10 * out, abd=2 * out)
        c.add("Head", "pitch", 2.0 * out)
        c.add("Head", "yaw", 1.5 * np.sin(TAU * 0.4 * c.t))
    if "Jaw" in c.rot:
        c.rot["Jaw"][:, 1] = np.maximum(c.rot["Jaw"][:, 1], JAW_DEG * c.k * out)


def a_smile(c):
    env = np.zeros(c.n)
    for t0 in c.events((1.0, 4.0), (6.0, 11.0)):
        env = np.maximum(env, c.bump(t0, c.rng.uniform(2.0, 3.5)))
    for nm in ("mouthSmileLeft", "mouthSmileRight"):
        c.face(nm, 0.4 * env)
    for nm in ("cheekSquintLeft", "cheekSquintRight"):
        c.face(nm, 0.25 * env)


def a_brows(c):
    up, outer = np.zeros(c.n), np.zeros(c.n)
    for t0 in c.events((0.8, 3.0), (3.0, 6.0)):
        d = c.rng.uniform(0.5, 0.9)
        up = np.maximum(up, 0.45 * c.bump(t0, d))
        outer = np.maximum(outer, 0.35 * c.bump(t0, d))
    c.face("browInnerUp", up)
    c.face("browOuterUpLeft", outer)
    c.face("browOuterUpRight", outer)


def a_eyes(c):
    yaw, pitch = c.steps((0.6, 2.4), 12, 0.12), c.steps((0.8, 2.8), 6, 0.12)
    for e in ("EyeL", "EyeR"):
        c.add(e, "yaw", yaw)
        c.add(e, "pitch", pitch)
    if c.full:
        c.add("Head", "yaw", 0.3 * yaw)
        c.add("Head", "pitch", 0.2 * pitch)


def a_nod(c):
    sig = np.zeros(c.n)
    for t0 in c.events((1.5, 4.0), (5.0, 9.0)):
        m = (c.t > t0) & (c.t < t0 + 1.4)
        sig[m] = np.sin(TAU * 1.4 * (c.t[m] - t0)) * np.sin(np.pi * (c.t[m] - t0) / 1.4)
    c.add("Head", "pitch", 6 * sig)
    if c.full:
        c.add("Chest", "pitch", 1.8 * sig)
        c.root("y", -0.004 * np.abs(sig))


def a_shake(c):
    sig = np.zeros(c.n)
    for t0 in c.events((2.0, 5.0), (7.0, 12.0)):
        m = (c.t > t0) & (c.t < t0 + 1.3)
        sig[m] = np.sin(TAU * 1.6 * (c.t[m] - t0)) * np.sin(np.pi * (c.t[m] - t0) / 1.3)
    c.add("Head", "yaw", 7 * sig)
    if c.full:
        c.add("Chest", "yaw", 2.6 * sig)
        c.add("Hips", "yaw", 1.0 * sig)


def a_tilt(c):
    s = np.sin(TAU * 0.06 * c.t + c.ph())
    c.add("Head", "roll", 4 * s)
    if c.full:
        c.add("Chest", "roll", 1.2 * s)
        c.add("Hips", "roll", -0.6 * s)


def a_sway(c):
    s = np.sin(TAU * 0.18 * c.t + c.ph())
    c.add("Hips", "roll", 2.0 * s)
    c.add("Chest", "roll", -1.2 * s)
    c.root("x", 0.012 * s)
    if c.full:
        c.root("x", 0.018 * s)
        c.arm("L", abd=2.5 * s, fwd=1.5 * np.cos(TAU * 0.18 * c.t))
        c.arm("R", abd=-2.5 * s, fwd=-1.5 * np.cos(TAU * 0.18 * c.t))


def a_shift(c):
    side = c.steps((3.0, 5.5), 1.0, 0.9)
    c.add("Hips", "roll", 2.5 * side)
    c.add("Chest", "roll", -1.5 * side)
    c.root("x", 0.02 * side)
    if c.full:
        c.root("x", 0.03 * side)
        c.root("y", -0.008 * np.abs(side))
        loadL, loadR = np.clip(side, 0, 1), np.clip(-side, 0, 1)
        c.foot("R", y=0.012 * loadL, pitch=7 * loadL, x=0.01 * loadL)
        c.foot("L", y=0.012 * loadR, pitch=7 * loadR, x=-0.01 * loadR)
        c.arm("L", abd=2.0 * side)
        c.arm("R", abd=2.0 * side)


def a_tremble(c):
    for j, a in (("LHand", 0.7), ("RHand", 0.7), ("LForeArm", 0.4), ("RForeArm", 0.4), ("Head", 0.35)):
        for ax in ("roll", "pitch", "yaw"):
            c.add(j, ax, a * c.noise(9.0))
    if c.full:
        c.root("y", 0.0015 * c.noise(9.0))
        c.root("x", 0.0008 * c.noise(7.0))
        c.arms(abd=1.2 * c.noise(8.0), elbow=1.5 * c.noise(10.0))
        c.add("Chest", "pitch", 0.4 * c.noise(9.0))


def a_heavy(c):
    s = np.sin(TAU * 0.6 * c.t + c.ph())
    c.add("Chest", "pitch", 3.0 * s)
    c.add("Head", "pitch", 0.8 * s)
    c.add("LArm", "roll", 1.5 * s)
    c.add("RArm", "roll", -1.5 * s)
    c.root("y", 0.004 * s)
    if c.full:
        c.root("y", -0.02)
        c.add("Hips", "pitch", 3.0)
        c.add("Chest", "pitch", 3.5 + 1.5 * s)
        c.add("Head", "pitch", -2.0)
        c.arms(abd=2.5 * s, fwd=8.0 + 2 * s, elbow=6.0)


def a_hands(c):
    for j, a in (("LHand", 3.0), ("RHand", 3.0), ("LForeArm", 1.5), ("RForeArm", 1.5)):
        for ax in ("roll", "pitch", "yaw"):
            c.add(j, ax, a * c.noise(0.8))
    if c.full:
        c.arm("L", abd=4 * c.noise(0.5), fwd=7 * c.noise(0.6), elbow=10 * c.noise(0.7))
        c.arm("R", abd=4 * c.noise(0.55), fwd=7 * c.noise(0.65), elbow=10 * c.noise(0.75))
        c.arms(curl=0.5 * c.noise(0.9))


def a_bounce(c):
    s = 0.5 - 0.5 * np.cos(TAU * 2.0 * c.t)
    c.root("y", 0.014 * s)
    c.add("Head", "pitch", 2.0 * (s - 0.5))
    c.add("Chest", "pitch", 1.0 * (s - 0.5))
    if c.full:
        c.root("y", -0.04 * (1 - s))
        c.arm("L", fwd=10 * (s - 0.5), abd=3 * (s - 0.5))
        c.arm("R", fwd=10 * (s - 0.5), abd=3 * (s - 0.5))
        c.add("Hips", "pitch", 1.5 * (1 - s))


def a_look(c):
    yaw = c.steps((2.5, 5.0), 22, 0.5)
    c.add("Head", "yaw", yaw)
    for e in ("EyeL", "EyeR"):
        c.add(e, "yaw", 0.3 * yaw)
    if c.full:
        c.add("Chest", "yaw", 0.35 * yaw)
        c.add("Hips", "yaw", 0.2 * yaw)


def ramp(c):
    return np.minimum(1.0, c.t / 0.6)


def a_slouch(c):
    r = ramp(c)
    c.add("Chest", "pitch", 6 * r)
    c.add("Head", "pitch", 7 * r)
    if c.full:
        c.add("Hips", "pitch", 3.0 * r)
        c.root("y", -0.015 * r)
        c.arms(abd=-3.0 * r, fwd=10 * r, elbow=6 * r)


def a_proud(c):
    r = ramp(c)
    c.add("Chest", "pitch", -4 * r)
    c.add("Head", "pitch", -3 * r)
    if c.full:
        c.add("Hips", "pitch", -1.5 * r)
        c.root("y", 0.015 * r)
        c.arms(abd=6.0 * r, fwd=-4 * r, elbow=-4 * r)


def a_yawn(c):
    jaw = np.zeros(c.n)
    for t0 in c.events((3.0, 6.0), (14.0, 22.0)):
        e = c.bump(t0, 2.4)
        jaw = np.maximum(jaw, e)
        c.add("Head", "pitch", -6 * e)
        c.add("Chest", "pitch", -2 * e)
        if c.full:
            c.add("Chest", "pitch", -4 * e)
            c.arms(abd=18 * e, fwd=10 * e, elbow=20 * e)
    c.face("jawOpen", 0.9 * jaw)
    c.face("eyeBlinkLeft", 0.8 * jaw)
    c.face("eyeBlinkRight", 0.8 * jaw)
    if "Jaw" in c.rot:
        c.rot["Jaw"][:, 1] = np.maximum(c.rot["Jaw"][:, 1], JAW_DEG * c.k * 0.9 * jaw)


def a_headbang(c):
    s = np.sin(TAU * 2.0 * c.t)
    c.add("Head", "pitch", 5 * s)
    c.add("Chest", "pitch", 1.5 * s)
    if c.full:
        beat = 0.5 - 0.5 * np.cos(TAU * 2.0 * c.t)
        c.root("y", -0.03 * (1 - beat))
        c.add("Chest", "pitch", 3.0 * s)
        c.arm("L", fwd=12 * s, abd=4 * beat)
        c.arm("R", fwd=-12 * s, abd=4 * beat)


def a_wobble(c):
    c.add("Hips", "roll", 3.0 * c.noise(0.35))
    c.add("Hips", "pitch", 1.5 * c.noise(0.3))
    c.add("Chest", "roll", -1.8 * c.noise(0.35))
    c.add("Head", "roll", 1.5 * c.noise(0.4))
    if c.full:
        c.root("x", 0.02 * c.noise(0.3))
        c.root("y", -0.01 + 0.006 * c.noise(0.35))
        c.arm("L", abd=6 * c.noise(0.4), fwd=5 * c.noise(0.45))
        c.arm("R", abd=6 * c.noise(0.42), fwd=5 * c.noise(0.47))


BUILTIN = [
    ("breath", a_breath, "Дыхание", "Breathing", "呼吸", "Грудь мягко поднимается и опускается.", "The chest gently rises and falls.", "胸部轻柔起伏。"),
    ("headdrift", a_headdrift, "Покачивание головы", "Head drift", "头部轻晃", "Голова едва заметно плавает.", "The head drifts a little.", "头部轻微漂移。"),
    ("blink", a_blink, "Моргание", "Blinking", "眨眼", "Моргает, если в видео моргания не найдено.", "Blinks when the video has none.", "视频中没有眨眼时自动眨眼。"),
    ("talk", a_talk, "Говорение", "Talking", "说话", "Рот двигается, как при речи, если в видео он стоит.", "The mouth talks if it never moves in the video.", "视频中嘴不动时让嘴像说话一样动。"),
    ("smile", a_smile, "Улыбка", "Smile", "微笑", "Время от времени лёгкая улыбка.", "A light smile now and then.", "不时露出轻微的笑容。"),
    ("brows", a_brows, "Брови", "Eyebrows", "眉毛", "Брови изредка приподнимаются.", "The eyebrows rise now and then.", "眉毛偶尔扬起。"),
    ("eyes", a_eyes, "Взгляд по сторонам", "Eye wander", "眼神游移", "Глаза быстро перебегают с точки на точку.", "The eyes dart from point to point.", "眼睛在不同点之间快速扫视。"),
    ("nod", a_nod, "Кивки", "Nodding", "点头", "Иногда кивает головой.", "Nods now and then.", "偶尔点头。"),
    ("shake", a_shake, "Мотание головой", "Head shake", "摇头", "Иногда качает головой «нет».", "Shakes the head \"no\" now and then.", "偶尔摇头表示“不”。"),
    ("tilt", a_tilt, "Наклон головы", "Head tilt", "歪头", "Голова медленно наклоняется набок.", "The head slowly tilts to the side.", "头缓缓歪向一侧。"),
    ("sway", a_sway, "Покачивание корпуса", "Body sway", "身体摇摆", "Корпус плавно покачивается из стороны в сторону.", "The body sways from side to side.", "身体左右轻摆。"),
    ("shift", a_shift, "С ноги на ногу", "Weight shift", "换脚站立", "Переносит вес с одной ноги на другую.", "Shifts weight from one leg to the other.", "重心在两腿之间转换。"),
    ("tremble", a_tremble, "Дрожь", "Tremble", "颤抖", "Мелкая дрожь рук и головы (холод, страх).", "A fine tremble of hands and head.", "手和头的轻微颤抖（冷或害怕）。"),
    ("heavy", a_heavy, "Тяжёлое дыхание", "Heavy breathing", "喘息", "Частое глубокое дыхание после бега.", "Fast deep breathing after a run.", "跑步后的急促深呼吸。"),
    ("hands", a_hands, "Живые кисти", "Lively hands", "灵动的手", "Кисти и предплечья слегка шевелятся.", "Hands and forearms stir a little.", "手和前臂轻轻晃动。"),
    ("bounce", a_bounce, "Пружинка в ритм", "Beat bounce", "节拍弹跳", "Лёгкое подпрыгивание в такт (2 раза в секунду).", "A light bounce to the beat, twice a second.", "随节拍轻轻弹跳（每秒两次）。"),
    ("look", a_look, "Осматривается", "Looking around", "环顾四周", "Голова и глаза поворачиваются по сторонам.", "Head and eyes turn to look around.", "头和眼睛转动环顾。"),
    ("slouch", a_slouch, "Сутулость", "Slouch", "驼背", "Плечи и голова опущены вперёд.", "Shoulders and head drop forward.", "肩和头向前垂下。"),
    ("proud", a_proud, "Гордая осанка", "Proud posture", "挺拔姿态", "Грудь вперёд, голова выше.", "Chest out, head up.", "挺胸抬头。"),
    ("yawn", a_yawn, "Зевота", "Yawn", "打哈欠", "Время от времени зевает.", "Yawns from time to time.", "时不时打哈欠。"),
    ("headbang", a_headbang, "Хедбенг", "Headbang", "甩头", "Голова качается в такт музыке.", "The head bangs to the beat.", "头随音乐节拍甩动。"),
    ("wobble", a_wobble, "Шатание", "Wobble", "摇晃", "Нетвёрдая, усталая походка стоя.", "An unsteady, tired standing wobble.", "站立时不稳、疲惫的摇晃。"),
]
FUNCS = {b[0]: b[1] for b in BUILTIN}
FOLDER_NAME = "animations"


def folder_of(app_dir):
    return os.path.join(app_dir, FOLDER_NAME)


def read_custom(folder):
    out = []
    if not os.path.isdir(folder):
        return out
    for f in sorted(os.listdir(folder)):
        path = os.path.join(folder, f)
        stem, ext = os.path.splitext(f)
        if ext.lower() == ".json":
            try:
                spec = json.load(open(path, encoding="utf8"))
                if not isinstance(spec, dict) or stem.startswith("_"):
                    continue
                name = str(spec.get("name") or stem)
                out.append({"id": "file:" + f, "name": (name, name, name), "desc": (str(spec.get("description", "")),) * 3,
                            "custom": True, "path": path, "kind": "json", "spec": spec})
            except (OSError, ValueError):
                continue
        elif ext.lower() == ".bvh":
            out.append({"id": "file:" + f, "name": (stem, stem, stem), "desc": ("BVH",) * 3, "custom": True,
                        "path": path, "kind": "bvh", "spec": None})
        elif os.path.isdir(path):
            out.extend(read_pack(path, f))
    return out


def read_pack(path, sub):
    try:
        meta = json.load(open(os.path.join(path, "pack.json"), encoding="utf8"))
    except (OSError, ValueError):
        return []
    pname = meta.get("name") or {}
    pdesc = (str(pname.get("ru", sub)), str(pname.get("en", sub)), str(pname.get("zh", sub)))
    out = []
    for a in meta.get("animations", []):
        file = os.path.basename(str(a.get("file", "")))
        full = os.path.join(path, file)
        if not file.lower().endswith(".bvh") or not os.path.isfile(full):
            continue
        nm = a.get("name") or {}
        stem = os.path.splitext(file)[0]
        out.append({"id": "file:" + sub + "/" + file, "name": (str(nm.get("ru", stem)), str(nm.get("en", stem)), str(nm.get("zh", stem))),
                    "desc": pdesc, "custom": True, "path": full, "kind": "bvh", "spec": None, "pack": sub, "absolute": True})
    return out


GROUPS = [
    ("Тело", "Body", "身体", ["breath", "heavy", "sway", "shift", "wobble", "bounce", "slouch", "proud", "tremble", "hands"]),
    ("Голова", "Head", "头部", ["headdrift", "nod", "shake", "tilt", "look", "headbang"]),
    ("Лицо", "Face", "脸部", ["blink", "talk", "smile", "brows", "eyes", "yawn"]),
]


def catalog(folder):
    by = {b[0]: {"id": b[0], "name": b[2:5], "desc": b[5:8], "custom": False} for b in BUILTIN}
    items = []
    for gi, g in enumerate(GROUPS):
        for i in g[3]:
            by[i]["group"] = gi
            items.append(by[i])
    for x in read_custom(folder):
        x["group"] = len(GROUPS) + (1 if x.get("pack") else 0)
        items.append(x)
    return items


def run_json(c, spec):
    for o in spec.get("oscillators", []):
        j, ax = o.get("joint"), o.get("axis", "yaw")
        if j in c.rot and ax in AXES:
            sig = float(o.get("offset", 0)) + float(o.get("amp", 1)) * np.sin(TAU * float(o.get("freq", 0.5)) * c.t + float(o.get("phase", 0)))
            c.add(j, ax, sig)
    for o in spec.get("noise", []):
        j, ax = o.get("joint"), o.get("axis", "all")
        for a in (AXES if ax == "all" else [ax]):
            if j in c.rot and a in AXES:
                c.add(j, a, float(o.get("amp", 1)) * c.noise(float(o.get("freq", 1.0))))
    for o in spec.get("blend", []):
        sig = float(o.get("offset", 0)) + float(o.get("amp", 0.3)) * np.sin(TAU * float(o.get("freq", 0.2)) * c.t + float(o.get("phase", 0)))
        c.face(str(o.get("name")), np.clip(sig, 0, 1))
    for ax, o in (spec.get("root") or {}).items():
        if ax in ("x", "y", "z") and isinstance(o, dict):
            c.root(ax, float(o.get("offset", 0)) + float(o.get("amp", 0.01)) * np.sin(TAU * float(o.get("freq", 0.3)) * c.t + float(o.get("phase", 0))))


def run_bvh(c, path, absolute=False):
    import formats
    joints, data, dt = formats.parse_bvh(path)
    if len(data) < 2:
        return
    col, dur = 0, dt * (len(data) - 1)
    src_t = np.arange(len(data)) * dt
    if absolute:
        dur = dt * len(data)
    wrap = np.mod(c.t, max(dur, 1e-6))
    series_at = (lambda y: np.interp(wrap, src_t, y, period=dur)) if absolute else (lambda y: np.interp(wrap, src_t, y))
    for j in joints:
        ch = j["chan"]
        if any(x.endswith("position") for x in ch):
            if absolute and j["parent"] < 0:
                for k, ax in enumerate("xyz"):
                    ci = {"x": 0, "y": 1, "z": 2}[ax]
                    c.pos[:, ci] = (1 - c.k) * c.pos[:, ci] + c.k * series_at(data[:, col + k])
            col += 3
        names = [x[0] for x in ch if x.endswith("rotation")]
        block = data[:, col:col + 3]
        col += 3
        if j["name"] not in c.rot or len(names) != 3:
            continue
        for axis_col, letter in enumerate("ZXY"):
            if letter in names:
                series = block[:, names.index(letter)]
                if absolute:
                    c.rot[j["name"]][:, axis_col] = (1 - c.k) * c.rot[j["name"]][:, axis_col] + c.k * series_at(series)
                else:
                    c.rot[j["name"]][:, axis_col] += c.k * series_at(series - series[0])


def apply(rot, pos, blend, names, fps, ids, strength=1.0, folder=None, joints=None, full=False):
    """Adds the chosen light animations on top of the captured motion. Returns the ids that were applied."""
    if not len(pos) or (not ids and not (full and joints is not None)):
        return []
    custom = {x["id"]: x for x in read_custom(folder)} if folder else {}
    done = []
    ctl = {} if full and joints is not None else None
    later = []
    for i in ids:
        if ctl is not None and i in custom and custom[i].get("absolute"):
            later.append(i)
            continue
        c = Ctx(rot, pos, blend, names, fps, strength, zlib.crc32(i.encode()), ctl)
        if i in FUNCS:
            FUNCS[i](c)
        elif i in custom:
            item = custom[i]
            run_json(c, item["spec"]) if item["kind"] == "json" else run_bvh(c, item["path"], item.get("absolute", False))
        else:
            continue
        done.append(i)
    if ctl is not None:
        import fullbody
        fullbody.solve(joints, rot, pos, ctl)
    for i in later:
        run_bvh(Ctx(rot, pos, blend, names, fps, strength, zlib.crc32(i.encode()), None), custom[i]["path"], True)
        done.append(i)
    return done


TEMPLATE = {
    "name": "Мой пример: кивок и улыбка",
    "description": "Шаблон своей анимации. Меняйте числа и переименуйте файл. Оси: roll, pitch, yaw. Углы в градусах, root в метрах.",
    "oscillators": [{"joint": "Head", "axis": "pitch", "amp": 4, "freq": 0.5, "phase": 0, "offset": 0},
                    {"joint": "Chest", "axis": "roll", "amp": 1.5, "freq": 0.25}],
    "noise": [{"joint": "RHand", "axis": "all", "amp": 2.0, "freq": 1.0}],
    "blend": [{"name": "mouthSmileLeft", "amp": 0.15, "freq": 0.2, "offset": 0.2},
              {"name": "mouthSmileRight", "amp": 0.15, "freq": 0.2, "offset": 0.2}],
    "root": {"x": {"amp": 0.01, "freq": 0.3}},
}


def make_template(folder):
    os.makedirs(folder, exist_ok=True)
    n = 1
    while True:
        path = os.path.join(folder, "my_animation.json" if n == 1 else f"my_animation_{n}.json")
        if not os.path.exists(path):
            break
        n += 1
    with open(path, "w", encoding="utf8") as fh:
        json.dump(TEMPLATE, fh, ensure_ascii=False, indent=2)
    return path
