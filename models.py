import hashlib
import os
import urllib.request

from paths import MODELS_DIR, VERSION

GOOGLE = "https://storage.googleapis.com/mediapipe-models/"
OWN = "https://github.com/dbFirG/Glo-Skel/releases/download/models-1/"

MODELS = {
    "pose": ("pose_landmarker_heavy.task", 30664242, None,
             GOOGLE + "pose_landmarker/pose_landmarker_heavy/float16/latest/pose_landmarker_heavy.task"),
    "holistic": ("holistic_landmarker.task", 13683609, None,
                 GOOGLE + "holistic_landmarker/holistic_landmarker/float16/latest/holistic_landmarker.task"),
    "hand": ("hand_landmarker.task", 7819105, None,
             GOOGLE + "hand_landmarker/hand_landmarker/float16/latest/hand_landmarker.task"),
    "face": ("face_landmarker.task", 3758596, None,
             GOOGLE + "face_landmarker/face_landmarker/float16/latest/face_landmarker.task"),
    "detector": ("efficientdet_lite0.tflite", 7254339, None,
                 GOOGLE + "object_detector/efficientdet_lite0/float16/latest/efficientdet_lite0.tflite"),
    "animal": ("rtm_animal_fp16.onnx", 54921477,
               "401a657ea5aefcef95ebf321fe62906fb9d9322a484e26dd2bb0b4f49438a91f",
               "https://huggingface.co/mlboydaisuke/RTMPose-Animal-AP10K-OpenVINO/resolve/main/rtm_animal_fp16.onnx"),
    "rtmpose": ("rtmpose_m_halpe26.onnx", 55685444,
                "26f3a19e61304a600dfb82d1001d41d24343b89fc70a33ffc84657e0b0bf2ecf", OWN + "rtmpose_m_halpe26.onnx"),
    "motionbert": ("motionbert_lite.npz", 64079984,
                   "7688786951d0babbb7490f81f9f91ef9be0a24c36f3305e07f060c089d65daea", OWN + "motionbert_lite.npz"),
}


def path(key):
    return os.path.join(MODELS_DIR, MODELS[key][0])


def is_ok(key):
    p = path(key)
    return os.path.isfile(p) and os.path.getsize(p) == MODELS[key][1]


def missing():
    return [k for k in MODELS if not is_ok(k)]


def download(key, progress=None):
    name, size, sha, url = MODELS[key]
    os.makedirs(MODELS_DIR, exist_ok=True)
    dest = path(key)
    part = dest + ".part"
    req = urllib.request.Request(url, headers={"User-Agent": f"GloSkel/{VERSION}"})
    h = hashlib.sha256()
    done = 0
    with urllib.request.urlopen(req, timeout=30) as r, open(part, "wb") as f:
        while True:
            chunk = r.read(1 << 16)
            if not chunk:
                break
            f.write(chunk)
            h.update(chunk)
            done += len(chunk)
            if progress:
                progress(done, size)
    if done != size or (sha and h.hexdigest() != sha):
        os.remove(part)
        raise IOError(f"{name}: broken download ({done} of {size} bytes)")
    os.replace(part, dest)


def ensure(keys=None, progress=None, report=None):
    failed = []
    for key in keys or MODELS:
        if is_ok(key):
            if report:
                report(key, "ok", None)
            continue
        try:
            if report:
                report(key, "download", None)
            download(key, (lambda d, t, k=key: progress(k, d, t)) if progress else None)
            if report:
                report(key, "done", None)
        except Exception as e:
            failed.append(key)
            if report:
                report(key, "fail", e)
    return failed


def require(key):
    if not is_ok(key):
        ensure([key])
    if not is_ok(key):
        raise SystemExit(f"Model {MODELS[key][0]} is missing and could not be downloaded.")
    return path(key)
