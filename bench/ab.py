import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
OUT = os.path.join(HERE, "out")
VID = os.environ.get("BENCH_VIDEO", "xbot")
for cam in ("front", "q45", "side", "high"):
    subprocess.run([sys.executable, os.path.join(ROOT, "video2bvh.py"), os.path.join(OUT, VID, cam + ".mp4"),
                    os.path.join(OUT, f"res_{cam}.bvh"), "--foot-lock", "--precise", "--keep-all"],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True, cwd=ROOT)
subprocess.run([sys.executable, os.path.join(HERE, "run_bench.py")], check=True, cwd=ROOT)
