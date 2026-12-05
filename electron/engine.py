import glob
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.environ.setdefault("GLOG_minloglevel", "3")
os.environ.setdefault("TF_CPP_MIN_LOG_LEVEL", "3")

from paths import APP_DIR, VERSION

CONFIG = os.path.join(APP_DIR, "settings.json")
SUPPORT_URL = "https://t.me/GloSkel"
EXTS = ("mp4", "mov", "avi", "mkv", "webm", "jpg", "jpeg", "png", "webp", "bmp")
FORMATS = ["bvh", "glb", "bvh+glb"]
MOVES = [(False, False), (True, True), (True, False), (False, True)]
HANDS = ["off", "smart", "max"]
CFG_KEYS = {"lang": None, "theme": "sky", "nv_on": False, "nv_key": "", "nv_func": "", "last": {}}
EVT = "@@"


def load_cfg():
    cfg = dict(CFG_KEYS)
    try:
        with open(CONFIG, encoding="utf8") as fh:
            cfg.update({k: v for k, v in json.load(fh).items() if k in CFG_KEYS})
    except (OSError, ValueError):
        pass
    return cfg


def save_cfg(cfg):
    with open(CONFIG, "w", encoding="utf8") as fh:
        json.dump(cfg, fh)


def emit(**kw):
    sys.stdout.write(EVT + json.dumps(kw, ensure_ascii=False) + "\n")
    sys.stdout.flush()


def build_prop(p):
    import props
    if not p or not p.get("type"):
        return None
    if p["type"] in props.PRESETS:
        spec = props.load_spec(p["type"], p.get("hand", "R"), [float(x) for x in p.get("size", [10, 10, 10])])
        spec["axis"] = p.get("axis", "up")
    elif p.get("file"):
        spec = props.normalize(dict(p["file"], hand=p.get("hand", "R")))
    else:
        return None
    if float(p.get("to") or 0) > float(p.get("frm") or 0):
        spec["held"] = [float(p["frm"]), float(p["to"])]
    return spec


def gemx_ready():
    try:
        import gemx
        return gemx.ready()
    except Exception:
        return False


def run_job(P):
    import animal2bvh
    import face2bvh
    import formats
    import parts as PT
    import video2bvh
    import animations
    cfg = load_cfg()
    lx, lz = MOVES[P.get("move", 1)]
    who, fps = P.get("who", 0), float(P.get("fps") or 0)
    sigma, start, end = float(P.get("sigma", 1.5)), float(P.get("start") or 0), float(P.get("end") or 0)
    bob, loop, foot = bool(P.get("bob", True)), bool(P.get("loop")), bool(P.get("foot"))
    anims = [i for i in P.get("anims", []) if i in [x["id"] for x in animations.catalog(animations.folder_of(APP_DIR))]]
    kind = "animal" if who == 3 else "human"
    valid = [k for k, _ in PT.PARTS[kind]]
    keys = [k for k in valid if k in P.get("parts", [])]
    split = bool(P.get("split"))
    files = [None] if who == 5 else P.get("files", [])
    done = []
    for v in files:
        if v is None:
            emit(t="msg", text="clean")
            done.append(video2bvh.clean_skeleton(os.path.join(APP_DIR, "clean_skeleton.bvh"), end or 10.0, fps or 30.0, anims,
                                                 float(P.get("anim_k", 1.0)), keys, split))
            continue
        if video2bvh.is_photo(v) and who in (3, 4):
            emit(t="warn", text="photo_human_only")
            continue
        emit(t="file", name=os.path.basename(v))
        if who == 4:
            done.append(face2bvh.convert_face(v, None, sigma, start, end, fps))
        elif who == 3:
            done.append(animal2bvh.convert_animal(v, None, sigma, lx, not bob, start, end, fps, loop=loop, foot_lock=foot, parts=keys, split=split))
        elif who in (0, 1, 2) and int(P.get("pmodel", 0)) == 1 and not video2bvh.is_photo(v) and gemx_ready():
            import gemx
            src = gemx.prepare(v, lambda k: emit(t="msg", text=k))
            done.append(video2bvh.convert(src, os.path.splitext(v)[0] + ".bvh", sigma, lx, lz, not bob, start, end, fps, loop, foot, who in (1, 2), who == 2,
                                          keys, split, HANDS[P.get("hands", 0)], build_prop(P.get("prop")), False,
                                          False, 0, False, anims, float(P.get("anim_k", 1.0))))
        else:
            done.append(video2bvh.convert(v, None, sigma, lx, lz, not bob, start, end, fps, loop, foot, who in (1, 2), who == 2,
                                          keys, split, HANDS[P.get("hands", 0)], build_prop(P.get("prop")), False,
                                          bool(cfg["nv_on"] and credentials_ok()), int(P.get("person", 0)), bool(P.get("hq")),
                                          anims, float(P.get("anim_k", 1.0))))
    if not done:
        emit(t="error", text="nothing")
        return
    fmt = FORMATS[P.get("fmt", 0)]
    out = []
    for d in done:
        out.append((formats.apply_format(d[3], fmt), d[1], d[2]))
    rep = dict(video2bvh.LAST_REPORT)
    notes = {"cloud": rep.get("cloud"), "people": rep.get("people", 1), "absent": rep.get("absent", []), "partial": rep.get("partial", [])}
    if who in (3, 4):
        notes = {"cloud": None, "people": 1, "absent": [], "partial": []}
    emit(t="done", items=[{"files": o[0], "frames": o[1], "fps": o[2]} for o in out], notes=notes)


def credentials_ok():
    import nvidia_pose
    return bool(nvidia_pose.credentials()[0])


def run_build(P):
    import face2bvh
    import video2bvh
    lx, lz = MOVES[P.get("move", 1)]
    sigma, start, end, fps = float(P.get("sigma", 1.5)), float(P.get("start") or 0), float(P.get("end") or 0), float(P.get("fps") or 0)
    done = []
    for key in ("face", "body", "hands"):
        v = (P.get("sections") or {}).get(key)
        if not v:
            continue
        emit(t="file", name=os.path.basename(v), section=key)
        out = os.path.splitext(v)[0] + f".{key}.bvh"
        if key == "face":
            res = face2bvh.convert_face(v, out, sigma, start, end, fps)
        elif key == "body":
            res = video2bvh.convert(v, out, sigma, lx, lz, not P.get("bob", True), start, end, fps, bool(P.get("loop")), bool(P.get("foot")),
                                    False, False, [], False, "off", None)
        else:
            h = HANDS[P.get("hands", 0)]
            res = video2bvh.convert(v, out, sigma, lx, lz, not P.get("bob", True), start, end, fps, False, False, True, False,
                                    ["handL", "handR"], False, h if h != "off" else "smart", None)
        done.append({"section": key, "files": [res[0]]})
    emit(t="build", items=done)


def run_people(P):
    import people
    path, n = people.preview(P["file"], int(P.get("person", 0)))
    emit(t="people", path=path, count=n)


def child_main(mode, arg):
    for s in (sys.stdout, sys.stderr):
        try:
            s.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass
    with open(arg, encoding="utf8") as fh:
        P = json.load(fh)
    try:
        {"job": run_job, "build": run_build, "people": run_people}[mode](P)
    except SystemExit as e:
        emit(t="error", text=str(e))
    except Exception as e:
        import traceback
        traceback.print_exc()
        emit(t="error", text=str(e) or e.__class__.__name__)


class Job:
    def __init__(self):
        self.reset()

    def reset(self):
        self.state, self.log, self.msg, self.result, self.proc, self.t0, self.error, self.warn = "idle", [], "", None, None, 0.0, None, []
        self.file = ""

    def start(self, mode, params):
        if self.state == "running":
            return False
        self.reset()
        fd, path = tempfile.mkstemp(suffix=".json", prefix="gloskel_job_")
        with os.fdopen(fd, "w", encoding="utf8") as fh:
            json.dump(params, fh)
        self.state, self.t0, self.mode = "running", time.time(), mode
        cmd = [sys.executable, "--" + mode, path] if getattr(sys, "frozen", False) else [sys.executable, os.path.abspath(__file__), "--" + mode, path]
        self.proc = subprocess.Popen(cmd, cwd=APP_DIR, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                                     encoding="utf-8", errors="replace", creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                                     env=dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONUNBUFFERED="1"))
        threading.Thread(target=self.pump, args=(path,), daemon=True).start()
        return True

    def pump(self, path):
        proc = self.proc
        for line in proc.stdout:
            line = line.rstrip()
            if line.startswith(EVT):
                try:
                    e = json.loads(line[len(EVT):])
                except ValueError:
                    continue
                t = e.get("t")
                if t == "file":
                    self.file = e["name"]
                    self.log.append(["file", e["name"]])
                elif t == "warn":
                    self.warn.append(e["text"])
                elif t == "msg":
                    self.log.append(["msg", e["text"]])
                elif t == "error":
                    self.error = e["text"]
                elif t in ("done", "build", "people"):
                    self.result = e
            elif line.strip():
                self.log.append(["log", line])
                del self.log[:-400]
        proc.wait()
        if self.state == "cancelled":
            pass
        elif self.error or self.result is None:
            self.state, self.error = "error", self.error or "exit %s" % proc.returncode
        else:
            self.state = "done"
        try:
            os.remove(path)
        except OSError:
            pass

    def cancel(self):
        if self.state == "running" and self.proc:
            self.state = "cancelled"
            subprocess.run(["taskkill", "/F", "/T", "/PID", str(self.proc.pid)], capture_output=True)

    def snap(self):
        return {"state": self.state, "file": self.file, "log": self.log[-200:], "result": self.result, "error": self.error,
                "warn": self.warn, "elapsed": (time.time() - self.t0) if self.state == "running" else 0}


JOB = Job()
MODELS = {"running": False, "items": {}, "failed": [], "done": False}


def models_status():
    import models
    out = []
    for k, m in models.MODELS.items():
        st = MODELS["items"].get(k, {})
        out.append({"key": k, "name": m[0], "mb": m[1] // 1048576, "ok": models.is_ok(k), "state": st.get("state", ""), "pct": st.get("pct", 0)})
    return {"items": out, "running": MODELS["running"], "failed": MODELS["failed"], "done": MODELS["done"]}


def models_ensure():
    import models
    if MODELS["running"]:
        return
    MODELS.update(running=True, failed=[], done=False, items={})

    def work():
        for key in list(models.MODELS):
            size = models.MODELS[key][1]
            if models.is_ok(key):
                continue

            def report(k, state, err, key=key):
                MODELS["items"][key] = dict(MODELS["items"].get(key, {}), state=state)

            def progress(k, done, tot, key=key):
                MODELS["items"][key] = {"state": "download", "pct": int(100 * done / max(1, tot))}

            MODELS["failed"] += models.ensure([key], progress=progress, report=report)
        MODELS.update(running=False, done=True)

    threading.Thread(target=work, daemon=True).start()


def video_info(path):
    import base64
    import cv2
    info = {"path": path, "name": os.path.basename(path), "size": os.path.getsize(path)}
    try:
        import video2bvh
        info["photo"] = video2bvh.is_photo(path)
    except Exception:
        info["photo"] = False
    info["cached"] = os.path.exists(path + ".pose.npz")
    cap = cv2.VideoCapture(path)
    try:
        info["fps"] = cap.get(cv2.CAP_PROP_FPS) or 0
        n = cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0
        info["w"], info["h"] = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)), int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        info["seconds"] = (n / info["fps"]) if info["fps"] and n > 1 else 0
        ok, fr = cap.read()
        if ok:
            s = 320.0 / max(fr.shape[:2])
            fr = cv2.resize(fr, (int(fr.shape[1] * s), int(fr.shape[0] * s)))
            ok, buf = cv2.imencode(".jpg", fr, [cv2.IMWRITE_JPEG_QUALITY, 70])
            if ok:
                info["thumb"] = "data:image/jpeg;base64," + base64.b64encode(buf.tobytes()).decode()
    finally:
        cap.release()
    return info


PACK_LIST = [
    ("01_locomotion", "GloSkel-pack-locomotion", ("Движение: ходьба, бег, прыжки", "Locomotion: walk, run, jump", "移动：走、跑、跳"), 15),
    ("02_gestures", "GloSkel-pack-gestures", ("Эмоции и жесты", "Emotions and gestures", "情绪与手势"), 15),
    ("03_action_dance", "GloSkel-pack-action-dance", ("Бой, спорт и танцы", "Combat, sport and dance", "格斗、运动与舞蹈"), 15),
]
PACK_OWNER = "dbFirG"
PACK_STATE = {}
PACK_MAX = 30 * 1024 * 1024
PACK_REMOTE = {}
PACK_CHECK = {"t": 0, "busy": False}


def pack_sha(repo):
    import urllib.request
    req = urllib.request.Request(f"https://api.github.com/repos/{PACK_OWNER}/{repo}/commits/main",
                                 headers={"User-Agent": "GloSkel", "Accept": "application/vnd.github.sha"})
    with urllib.request.urlopen(req, timeout=15) as r:
        v = r.read(100).decode("ascii", "ignore").strip()
    return v if len(v) == 40 and all(c in "0123456789abcdef" for c in v) else ""


def pack_local_sha(pid):
    try:
        return open(os.path.join(pack_dir(pid), ".sha"), encoding="ascii").read().strip()
    except OSError:
        return ""


def packs_check_run():
    for pid, repo, _n, _c in PACK_LIST:
        if os.path.isfile(os.path.join(pack_dir(pid), "pack.json")):
            try:
                PACK_REMOTE[pid] = pack_sha(repo)
            except Exception:
                pass
    PACK_CHECK["busy"] = False


def packs_check():
    import time
    if PACK_CHECK["busy"] or time.time() - PACK_CHECK["t"] < 600:
        return False
    PACK_CHECK["busy"] = True
    PACK_CHECK["t"] = time.time()
    threading.Thread(target=packs_check_run, daemon=True).start()
    return True


def pack_dir(pid):
    import animations
    return os.path.join(animations.folder_of(APP_DIR), pid)


def packs_list():
    out = []
    for pid, repo, name, count in PACK_LIST:
        st = PACK_STATE.get(pid, {})
        d = pack_dir(pid)
        have = 0
        if os.path.isfile(os.path.join(d, "pack.json")):
            have = len([f for f in os.listdir(d) if f.lower().endswith(".bvh")])
        out.append({"id": pid, "repo": repo, "name": list(name), "count": count, "installed": have > 0, "have": have,
                    "update": have > 0 and bool(PACK_REMOTE.get(pid)) and PACK_REMOTE[pid] != pack_local_sha(pid), "checking": PACK_CHECK["busy"],
                    "state": st.get("state", "idle"), "error": st.get("error", ""), "url": f"https://github.com/{PACK_OWNER}/{repo}"})
    return out


def pack_install_run(pid, repo):
    import io
    import urllib.request
    import zipfile
    try:
        try:
            sha = pack_sha(repo)
        except Exception:
            sha = ""
        req = urllib.request.Request(f"https://github.com/{PACK_OWNER}/{repo}/archive/refs/heads/main.zip", headers={"User-Agent": "GloSkel"})
        with urllib.request.urlopen(req, timeout=60) as r:
            raw = r.read(PACK_MAX + 1)
        if len(raw) > PACK_MAX:
            raise ValueError("archive too large")
        tmp = pack_dir(pid) + ".tmp"
        shutil.rmtree(tmp, ignore_errors=True)
        os.makedirs(tmp)
        with zipfile.ZipFile(io.BytesIO(raw)) as z:
            for m in z.infolist():
                nm = os.path.basename(m.filename)
                if m.is_dir() or not (nm.lower().endswith(".bvh") or nm == "pack.json") or m.file_size > 8 * 1024 * 1024:
                    continue
                with z.open(m) as src, open(os.path.join(tmp, nm), "wb") as dst:
                    shutil.copyfileobj(src, dst)
        meta = json.load(open(os.path.join(tmp, "pack.json"), encoding="utf8"))
        if not [f for f in os.listdir(tmp) if f.endswith(".bvh")] or not meta.get("animations"):
            raise ValueError("empty pack")
        if sha:
            open(os.path.join(tmp, ".sha"), "w", encoding="ascii").write(sha)
            PACK_REMOTE[pid] = sha
        shutil.rmtree(pack_dir(pid), ignore_errors=True)
        os.replace(tmp, pack_dir(pid))
        PACK_STATE[pid] = {"state": "idle", "error": ""}
    except Exception as e:
        shutil.rmtree(pack_dir(pid) + ".tmp", ignore_errors=True)
        PACK_STATE[pid] = {"state": "error", "error": str(e)[:200]}


def pack_install(pid):
    ent = next((x for x in PACK_LIST if x[0] == pid), None)
    if not ent or PACK_STATE.get(pid, {}).get("state") == "download":
        return False
    PACK_STATE[pid] = {"state": "download", "error": ""}
    threading.Thread(target=pack_install_run, args=(pid, ent[1]), daemon=True).start()
    return True


def pack_remove(pid):
    if any(x[0] == pid for x in PACK_LIST):
        shutil.rmtree(pack_dir(pid), ignore_errors=True)
    PACK_STATE.pop(pid, None)


def state():
    import animations
    import parts as PT
    import props
    import nvidia_pose
    cfg = load_cfg()
    key, func = nvidia_pose.credentials()
    vids = sorted(sum((glob.glob(os.path.join(APP_DIR, f"*.{e}")) for e in EXTS), []))
    cat = animations.catalog(animations.folder_of(APP_DIR))
    return {"version": VERSION, "appDir": APP_DIR, "support": SUPPORT_URL,
            "cfg": {k: (v if k != "nv_key" else "") for k, v in cfg.items()},
            "nv": {"key": bool(key), "func": bool(func)},
            "videos": [{"path": v, "name": os.path.basename(v), "cached": os.path.exists(v + ".pose.npz")} for v in vids],
            "animations": [{"id": x["id"], "group": x["group"], "custom": x["custom"], "name": x["name"], "desc": x["desc"], "pack": x.get("pack", "")} for x in cat],
            "groups": [g[:3] for g in animations.GROUPS],
            "parts": {k: [list(p) for p in v] for k, v in PT.PARTS.items()},
            "props": {k: [v[0], list(v[1]), v[2]] for k, v in props.PRESETS.items()},
            "propExt": list(props.MODEL_EXT)}


def move(src, dst):
    if os.path.abspath(src) == os.path.abspath(dst):
        return
    for a, b in ((src, dst), (src + ".blendshapes.json", dst + ".blendshapes.json")):
        if os.path.exists(a):
            shutil.copy2(a, b)
            os.remove(a)


def api(method, path, body):
    import animations
    if path == "/api/state":
        return state()
    if path == "/api/settings":
        cfg = load_cfg()
        for k, v in (body or {}).items():
            if k in CFG_KEYS:
                cfg[k] = v
        save_cfg(cfg)
        return {"ok": True}
    if path == "/api/models":
        return models_status()
    if path == "/api/models/ensure":
        models_ensure()
        return {"ok": True}
    if path == "/api/run":
        return {"ok": JOB.start("job", body)}
    if path == "/api/build":
        return {"ok": JOB.start("build", body)}
    if path == "/api/people":
        return {"ok": JOB.start("people", body)}
    if path == "/api/job":
        return JOB.snap()
    if path == "/api/cancel":
        JOB.cancel()
        return {"ok": True}
    if path == "/api/video-info":
        return video_info(body["path"])
    if path == "/api/prop-load":
        import props
        return props.load_spec(body["path"], body.get("hand", "R"))
    if path == "/api/clear-cache":
        n = 0
        for f in sum((glob.glob(os.path.join(APP_DIR, f"*.{k}.npz")) for k in ("pose", "animal", "plus")), []):
            os.remove(f)
            n += 1
        return {"removed": n}
    if path == "/api/anim-folder":
        d = animations.folder_of(APP_DIR)
        os.makedirs(d, exist_ok=True)
        return {"path": d}
    if path == "/api/anim-template":
        d = animations.folder_of(APP_DIR)
        os.makedirs(d, exist_ok=True)
        return {"path": animations.make_template(d)}
    if path == "/api/gemx":
        import gemx
        return gemx.status()
    if path == "/api/gemx/install":
        import gemx
        return {"ok": gemx.install()}
    if path == "/api/gemx/stop":
        import gemx
        return {"ok": gemx.stop()}
    if path == "/api/gemx/remove":
        import gemx
        return {"ok": gemx.remove()}
    if path == "/api/packs":
        packs_check()
        return {"packs": packs_list()}
    if path == "/api/packs/install":
        return {"ok": pack_install(str(body.get("id", "")))}
    if path == "/api/packs/remove":
        pack_remove(str(body.get("id", "")))
        return {"ok": True}
    if path == "/api/save":
        saved = []
        for src in body["files"]:
            dst = body["dest"]
            if os.path.isdir(dst):
                dst = os.path.join(dst, os.path.basename(src))
            move(src, dst)
            saved.append(os.path.normpath(dst))
        return {"saved": saved}
    if path == "/api/build-save":
        folder, secs = body["dest"], []
        for it in body["items"]:
            dst = os.path.join(folder, os.path.basename(it["files"][0]))
            move(it["files"][0], dst)
            secs.append({"name": it["section"], "bvh": os.path.basename(dst), "parts": it["section"]})
        p = os.path.join(folder, "character.glo.json")
        with open(p, "w", encoding="utf8", newline="\n") as fh:
            json.dump({"version": 1, "sections": secs}, fh, ensure_ascii=False, indent=2)
        return {"path": p}
    if path == "/api/read-file":
        with open(body["path"], encoding="utf8") as fh:
            return {"text": fh.read()}
    raise KeyError(path)


class H(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def handle_any(self):
        if self.headers.get("X-Token") != TOKEN:
            self.send_response(403)
            self.end_headers()
            return
        n = int(self.headers.get("Content-Length") or 0)
        body = json.loads(self.rfile.read(n).decode("utf8")) if n else None
        try:
            code, out = 200, api(self.command, self.path, body)
        except KeyError:
            code, out = 404, {"error": "not found"}
        except Exception as e:
            code, out = 500, {"error": str(e)}
        data = json.dumps(out, ensure_ascii=False).encode("utf8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    do_GET = do_POST = handle_any


TOKEN = ""


def serve(token):
    global TOKEN
    TOKEN = token
    srv = ThreadingHTTPServer(("127.0.0.1", 0), H)
    sys.stdout.write("PORT %d\n" % srv.server_address[1])
    sys.stdout.flush()
    srv.serve_forever()


if __name__ == "__main__":
    a = sys.argv[1:]
    if a[:1] in (["--job"], ["--build"], ["--people"]):
        child_main(a[0][2:], a[1])
    else:
        serve(a[0] if a else "")
