import io
import os
import shutil
import subprocess
import sys
import threading
import urllib.request
import zipfile

from paths import APP_DIR

ROOT = os.environ.get("GS_GEMX_DIR") or os.path.join(APP_DIR, "gemx")
REPO = os.path.join(ROOT, "gem-x")
VENV = os.path.join(ROOT, ".venv")
WEIGHTS = os.path.join(REPO, "weights")
SOMA = os.path.join(REPO, "assets", "soma")
CODE_URL = "https://github.com/NVlabs/gem-x/archive/refs/heads/main.zip"
HF = "https://huggingface.co/nvidia/GEM-X/resolve/main/"
HF_SOMA = "https://huggingface.co/nvidia/SOMA-X/resolve/v0.3.3/"
YOLOX_URL = "https://download.openmmlab.com/mmpose/v1/projects/rtmposev1/onnx_sdk/yolox_x_8xb8-300e_humanart-a39d44ed.zip"
WEIGHT_FILES = [
    ("body_config.json", 0), ("body_video_native77.yaml", 0), ("motion_native77.yaml", 0), ("motion_stats_raw.npz", 0),
    ("motion_native77_e774_s292175.ckpt", 187134331), ("body_s240000.ckpt", 3538753341), ("vitpose.pth", 3388483384),
]
SOMA_FILES = ["SOMA_neutral.npz", "SOMA_template_rig.usda", "SOMA_procedural_transforms.json", "correctives_model.pt"]
CODE_SKIP = ("assets/", "tests/", "docs/assets/", ".github/")
MB = 1024 * 1024
COST = {"code": 150, "env_cpu": 700, "env_cuda": 3000, "weights": 7200, "yolox": 370, "soma": 150}
NEED_FREE_GB = 14
MIN_PY, MAX_PY = (3, 10), (3, 14)

STATE = {"state": "idle", "step": "", "pct": 0, "error": ""}
STOP = threading.Event()
HW = {}


def flags():
    return getattr(subprocess, "CREATE_NO_WINDOW", 0)


def run_cmd(cmd, timeout=None):
    return subprocess.run(cmd, capture_output=True, text=True, encoding="utf8", errors="replace", timeout=timeout, creationflags=flags())


def gpu_info():
    try:
        r = run_cmd(["nvidia-smi", "--query-gpu=name,memory.total", "--format=csv,noheader,nounits"], 10)
        best = ("", 0)
        for line in r.stdout.strip().splitlines():
            name, _, mem = line.rpartition(",")
            if mem.strip().isdigit() and int(mem) > best[1]:
                best = (name.strip(), int(mem))
        return best
    except Exception:
        return ("", 0)


def py_ok(exe):
    try:
        r = run_cmd([exe, "-c", "import sys;print(sys.version_info[0],sys.version_info[1])"], 15)
        a, b = r.stdout.split()[:2]
        v = (int(a), int(b))
        return v if MIN_PY <= v <= MAX_PY else None
    except Exception:
        return None


def find_python():
    cands = []
    if not getattr(sys, "frozen", False):
        cands.append(sys.executable)
    try:
        for line in run_cmd(["py", "-0p"], 15).stdout.splitlines():
            p = line.strip().split()[-1] if line.strip() else ""
            if p.lower().endswith("python.exe") and os.path.isfile(p):
                cands.append(p)
    except Exception:
        pass
    w = shutil.which("python")
    if w:
        cands.append(w)
    best = None
    for c in dict.fromkeys(cands):
        v = py_ok(c)
        if v and (best is None or v > best[0]):
            best = (v, c)
    return best[1] if best else ""


def env_python():
    return os.path.join(VENV, "Scripts", "python.exe") if os.name == "nt" else os.path.join(VENV, "bin", "python")


def have_file(path, size=0):
    try:
        n = os.path.getsize(path)
    except OSError:
        return False
    return n >= size if size else n > 0


def parts():
    scripts = os.path.join(VENV, "Scripts" if os.name == "nt" else "bin")
    return {
        "code": have_file(os.path.join(REPO, "pyproject.toml")),
        "env": have_file(env_python()) and any(os.path.isfile(os.path.join(scripts, n)) for n in ("gem-infer.exe", "gem-infer")),
        "weights": all(have_file(os.path.join(WEIGHTS, n), s) for n, s in WEIGHT_FILES),
        "yolox": have_file(os.path.join(WEIGHTS, "yolox_humanart.onnx"), MB),
        "soma": all(have_file(os.path.join(SOMA, n)) for n in SOMA_FILES),
    }


def status():
    if not HW:
        name, mem = gpu_info()
        HW.update({"gpu": name, "vram": mem})
    p = parts()
    try:
        os.makedirs(ROOT, exist_ok=True)
        free = round(shutil.disk_usage(ROOT).free / 1024 ** 3, 1)
    except OSError:
        free = 0
    if "py" not in HW and STATE["state"] != "run":
        HW["py"] = find_python()
    py = HW.get("py", "")
    return {"installed": all(p.values()), "parts": p, "gpu": HW["gpu"], "vram": HW["vram"], "cuda": HW["vram"] >= 6000,
            "free": free, "need": NEED_FREE_GB, "python": bool(py), "dir": ROOT, "state": STATE["state"], "step": STATE["step"],
            "pct": STATE["pct"], "error": STATE["error"]}


class Stop(Exception):
    pass


def progress(done_before, total, cost, frac):
    STATE["pct"] = min(99, int(100 * (done_before + cost * frac) / total))


def download(url, dest, expect, cb):
    part = dest + ".part"
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    have = os.path.getsize(part) if os.path.exists(part) else 0
    headers = {"User-Agent": "GloSkel"}
    if have:
        headers["Range"] = f"bytes={have}-"
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=60) as r:
        if have and r.status != 206:
            have = 0
        total = (int(r.headers.get("Content-Length", 0)) + have) if r.headers.get("Content-Length") else expect
        with open(part, "ab" if have else "wb") as f:
            while True:
                if STOP.is_set():
                    raise Stop()
                chunk = r.read(1024 * 256)
                if not chunk:
                    break
                f.write(chunk)
                have += len(chunk)
                if total:
                    cb(min(1.0, have / total))
    if expect and have < expect:
        raise ValueError("incomplete download: " + os.path.basename(dest))
    os.replace(part, dest)


def pip(args):
    r = run_cmd([env_python(), "-m", "pip"] + args)
    if r.returncode != 0:
        raise RuntimeError("pip: " + (r.stderr or r.stdout).strip().splitlines()[-1][:200])


def extract_code(raw):
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        for m in z.infolist():
            rel = m.filename.split("/", 1)[1] if "/" in m.filename else ""
            if m.is_dir() or not rel or rel.startswith(CODE_SKIP) or ".." in rel.split("/"):
                continue
            dst = os.path.join(REPO, *rel.split("/"))
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            with z.open(m) as src, open(dst, "wb") as out:
                shutil.copyfileobj(src, out)


def install_run():
    cuda = HW.get("vram", 0) >= 6000
    total = COST["code"] + COST["env_cuda" if cuda else "env_cpu"] + COST["weights"] + COST["yolox"] + COST["soma"]
    done = 0
    try:
        free = shutil.disk_usage(ROOT).free / 1024 ** 3
        if free < NEED_FREE_GB:
            raise RuntimeError(f"disk: need {NEED_FREE_GB} GB, free {free:.1f} GB")
        p = parts()
        if not p["code"]:
            STATE["step"] = "code"
            def cb(f):
                progress(done, total, COST["code"], f)
            tmp = os.path.join(ROOT, "code.zip")
            download(CODE_URL, tmp, 0, cb)
            extract_code(open(tmp, "rb").read())
            os.remove(tmp)
        done += COST["code"]
        if not p["env"]:
            STATE["step"] = "env"
            py = find_python()
            if not py:
                raise RuntimeError("python")
            if not os.path.isfile(env_python()):
                r = run_cmd([py, "-m", "venv", VENV])
                if r.returncode != 0:
                    raise RuntimeError("venv: " + (r.stderr or r.stdout).strip()[-200:])
            if STOP.is_set():
                raise Stop()
            pip(["install", "-q", "--upgrade", "pip"])
            idx = "https://download.pytorch.org/whl/" + ("cu128" if cuda else "cpu")
            pip(["install", "-q", "torch==2.10.0", "torchvision==0.25.0", "--index-url", idx])
            if STOP.is_set():
                raise Stop()
            pip(["install", "-q", "-e", REPO + "[video]"])
        done += COST["env_cuda" if cuda else "env_cpu"]
        STATE["pct"] = min(99, int(100 * done / total))
        STATE["step"] = "weights"
        wtotal = sum(s for _n, s in WEIGHT_FILES) or 1
        got = 0
        for name, size in WEIGHT_FILES:
            dest = os.path.join(WEIGHTS, name)
            if have_file(dest, size):
                got += size or 0
                continue
            base = got

            def cbw(f, base=base, size=size):
                progress(done, total, COST["weights"], (base + f * (size or 1)) / wtotal)
            download(HF + name, dest, size, cbw)
            got += size or 0
        done += COST["weights"]
        if not parts()["yolox"]:
            STATE["step"] = "yolox"
            tmp = os.path.join(WEIGHTS, "yolox_humanart.zip")
            download(YOLOX_URL, tmp, 0, lambda f: progress(done, total, COST["yolox"], f))
            with zipfile.ZipFile(tmp) as z:
                m = next(n for n in z.namelist() if n.endswith("/end2end.onnx"))
                with z.open(m) as src, open(os.path.join(WEIGHTS, "yolox_humanart.onnx"), "wb") as out:
                    shutil.copyfileobj(src, out)
            os.remove(tmp)
        done += COST["yolox"]
        STATE["step"] = "soma"
        for i, name in enumerate(SOMA_FILES):
            dest = os.path.join(SOMA, name)
            if not have_file(dest):
                download(HF_SOMA + name, dest, 0, lambda f, i=i: progress(done, total, COST["soma"], (i + f) / len(SOMA_FILES)))
        STATE.update({"state": "idle", "step": "", "pct": 100, "error": ""})
    except Stop:
        STATE.update({"state": "idle", "step": "", "pct": 0, "error": ""})
    except Exception as e:
        STATE.update({"state": "error", "step": "", "error": str(e)[:240]})


def install():
    if STATE["state"] == "run":
        return False
    status()
    os.makedirs(ROOT, exist_ok=True)
    STOP.clear()
    STATE.update({"state": "run", "step": "code", "pct": 0, "error": ""})
    threading.Thread(target=install_run, daemon=True).start()
    return True


def stop():
    STOP.set()
    return True


def remove():
    if STATE["state"] == "run":
        return False
    shutil.rmtree(ROOT, ignore_errors=True)
    STATE.update({"state": "idle", "step": "", "pct": 0, "error": ""})
    return True


def gem_infer():
    scripts = os.path.join(VENV, "Scripts" if os.name == "nt" else "bin")
    for n in ("gem-infer.exe", "gem-infer"):
        p = os.path.join(scripts, n)
        if os.path.isfile(p):
            return p
    return ""


def ready():
    return all(parts().values()) and bool(gem_infer())


def video_seconds(path):
    import cv2
    cap = cv2.VideoCapture(path)
    try:
        fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
        return cap.get(cv2.CAP_PROP_FRAME_COUNT) / fps
    finally:
        cap.release()


def prepare(video, say):
    import hashlib
    import gemx_pose
    key = hashlib.md5(f"{os.path.abspath(video)}|{os.path.getsize(video)}|{int(os.path.getmtime(video))}".encode()).hexdigest()[:12]
    wd = os.path.join(ROOT, "work", key)
    wv = os.path.join(wd, "video" + os.path.splitext(video)[1])
    cache = wv + ".pose.npz"
    if os.path.isfile(cache) and os.path.isfile(wv):
        say("gemx_cached")
        return wv
    secs = video_seconds(video)
    if secs > 60:
        raise RuntimeError("GEM-X: video is longer than 60 s")
    os.makedirs(wd, exist_ok=True)
    shutil.copyfile(video, wv)
    if not HW:
        HW["gpu"], HW["vram"] = gpu_info()
    device = "cuda" if HW.get("vram", 0) >= 6000 else "cpu"
    motion, fk = os.path.join(wd, "motion.pt"), os.path.join(wd, "fk.npz")
    say("gemx_run" if device == "cuda" else "gemx_cpu")
    cmd = [gem_infer(), "motion-video", "--task", "body", "--input", wv, "--config", os.path.join(REPO, "docs", "configs", "body_video_native77.yaml"),
           "--start", "0", "--duration", str(max(0.5, round(secs, 2))), "--device", device, "--output", motion]
    r = run_cmd(cmd)
    if r.returncode != 0 or not os.path.isfile(motion):
        raise RuntimeError("GEM-X: " + ((r.stderr or r.stdout).strip().splitlines() or ["failed"])[-1][:200])
    say("gemx_fk")
    r = run_cmd([env_python(), os.path.join(os.path.dirname(os.path.abspath(__file__)), "gemx_fk.py"), REPO, motion, fk])
    if r.returncode != 0 or not os.path.isfile(fk):
        raise RuntimeError("GEM-X: " + ((r.stderr or r.stdout).strip().splitlines() or ["failed"])[-1][:200])
    gemx_pose.build_cache(fk, cache)
    return wv
