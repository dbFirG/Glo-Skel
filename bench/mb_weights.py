"""Turns the official MotionBERT-Lite checkpoint (best_epoch.bin, needs torch) into the numpy weights Glo.Skel reads."""
import os
import sys

import numpy as np
import torch

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import models

src = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(models.path("motionbert")), "motionbert", "best_epoch.bin")
ck = torch.load(src, map_location="cpu", weights_only=True)["model_pos"]
np.savez(models.path("motionbert"), **{k.replace("module.", "", 1): v.numpy().astype(np.float32) for k, v in ck.items()})
print(models.path("motionbert"), len(ck))
