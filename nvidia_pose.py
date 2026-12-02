import json
import os
import shutil
import subprocess
import tempfile

import numpy as np

from paths import APP_DIR

TARGET = "grpc.nvcf.nvidia.com:443"
FUNCTION_ID = "254b3621-bb66-4b7b-9c89-621c352b4d91"
CHUNK = 256 * 1024
MAX_SIDE = 1280


def credentials():
    """(api key, function id): environment variables first, then the user's settings.json. Never printed."""
    key, func = os.environ.get("NVIDIA_API_KEY", ""), os.environ.get("NVIDIA_FUNCTION_ID", "")
    try:
        with open(os.path.join(APP_DIR, "settings.json"), encoding="utf8") as fh:
            cfg = json.load(fh)
        key, func = key or cfg.get("nv_key", ""), func or cfg.get("nv_func", "")
    except (OSError, ValueError):
        pass
    return key.strip(), func.strip() or FUNCTION_ID


def ready():
    key, func = credentials()
    return bool(key and func)


def boxes_from_pose(img, scale=1.0, pad=0.12):
    """Person box per frame from the pose points we already have: {frame: (x, y, w, h)}."""
    out = {}
    for i, p in enumerate(img):
        ok = np.isfinite(p).all(axis=1)
        if ok.sum() < 6:
            continue
        lo, hi = p[ok].min(0), p[ok].max(0)
        size = hi - lo
        lo, hi = lo - pad * size, hi + pad * size
        out[i] = tuple(float(x) * scale for x in (lo[0], lo[1], hi[0] - lo[0], hi[1] - lo[1]))
    return out


def prepare_video(video, fps, width, workdir):
    """The service wants constant frame rate, 4:2:0 8-bit H.264. Re-encode with ffmpeg and shrink big frames."""
    ff = shutil.which("ffmpeg")
    if not ff:
        raise RuntimeError("ffmpeg not found: install it (it is needed to prepare the video for the cloud)")
    scale = min(1.0, MAX_SIDE / float(width)) if width else 1.0
    out = os.path.join(workdir, "in.mp4")
    vf = f"scale={MAX_SIDE}:-2" if scale < 1.0 else "scale=trunc(iw/2)*2:trunc(ih/2)*2"
    cmd = [ff, "-y", "-loglevel", "error", "-i", video, "-an", "-r", f"{fps:.5f}", "-vf", vf,
           "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "23", "-movflags", "+faststart", out]
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode or not os.path.exists(out):
        raise RuntimeError("ffmpeg failed: " + (r.stderr or "").strip()[-200:])
    return out, scale


def run(video, img, fps, width, progress=None):
    """Hip travel from the cloud service: (n, 3) metres in camera axes (x right, y down, z forward), NaN where missing."""
    import grpc
    from gloskel_nv.nvidia.ai4m.body_pose.v1 import body_pose_pb2 as pb
    from gloskel_nv.nvidia.ai4m.body_pose.v1 import body_pose_pb2_grpc as pbg
    key, func = credentials()
    if not (key and func):
        raise RuntimeError("no API key")
    with tempfile.TemporaryDirectory() as tmp:
        path, scale = prepare_video(video, fps, width, tmp)
        boxes = boxes_from_pose(img, scale)
        if not boxes:
            raise RuntimeError("no person found to send")
        frames = [pb.FrameBoxes(frame_id=f, boxes=[pb.BoundingBox(x=b[0], y=b[1], width=max(b[2], 1.0),
                                                                    height=max(b[3], 1.0), tracking_id=0)])
                  for f, b in sorted(boxes.items())]

        def requests():
            yield pb.BodyPoseRequest(config=pb.BodyPoseConfig(), tracked_bboxes=frames)
            with open(path, "rb") as fh:
                while True:
                    chunk = fh.read(CHUNK)
                    if not chunk:
                        break
                    yield pb.BodyPoseRequest(video_data=chunk)

        n = len(img)
        root = np.full((n, 3), np.nan)
        meta = (("authorization", "Bearer " + key), ("function-id", func))
        try:
            with grpc.secure_channel(TARGET, grpc.ssl_channel_credentials(),
                                     options=[("grpc.max_send_message_length", 64 << 20),
                                              ("grpc.max_receive_message_length", 64 << 20)]) as ch:
                for resp in pbg.BodyPoseServiceStub(ch).EstimateBodyPose(requests(), metadata=meta, timeout=1800):
                    if resp.ready and resp.bodies and resp.frame_id < n:
                        t = resp.bodies[0].root_pose.translation
                        root[resp.frame_id] = (t.x, t.y, t.z)
                        if progress:
                            progress(resp.frame_id, n)
                    if resp.stream_flushed:
                        break
        except grpc.RpcError as e:
            raise RuntimeError(f"cloud service: {e.code().name}: {(e.details() or '')[:160]}") from None
    if not np.isfinite(root).any():
        raise RuntimeError("the service returned no poses")
    return root


def load(video, img, fps, width, progress=None):
    cache = video + ".nvidia.npz"
    if os.path.exists(cache) and os.path.getmtime(cache) >= os.path.getmtime(video):
        d = np.load(cache)
        if len(d["root"]) == len(img):
            return d["root"]
    root = run(video, img, fps, width, progress)
    np.savez(cache, root=root)
    return root


def travel(root):
    """Camera-axis hip path -> our axes (x right, z toward the viewer), start at zero."""
    from video2bvh import fill_nan
    r = fill_nan(root)
    r = r - r[np.isfinite(r).all(axis=1)][0]
    return np.stack([r[:, 0], -r[:, 2]], 1)
