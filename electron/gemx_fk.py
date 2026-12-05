import json
import os
import sys

import numpy as np
import torch


def main(repo, motion, out):
    sys.path.insert(0, repo)
    from gem.common.soma.body import SomaFixedGs1BodyAdapter, SomaRuntimeConfig
    d = torch.load(motion, map_location="cpu", weights_only=False)
    ad = SomaFixedGs1BodyAdapter(SomaRuntimeConfig(data_root=os.path.abspath(os.path.join(repo, "assets", "soma")), device="cpu", lod="xlo"))
    res = {}
    for key in ("incam", "global"):
        g = d["pred_soma_params_" + key]
        with torch.no_grad():
            o = ad(global_orient=g["global_orient"], body_pose=g["body_pose"], identity_coeffs=g["identity_coeffs"],
                   scale_params=g["scale_params"], transl=g["transl"], return_joints_only=True)
        res[key] = o["joints"][0].numpy()
    names = list(ad.runtime.public_joint_names)
    np.savez(out, incam=res["incam"], world=res["global"], K=d["conditions"]["K_fullimg"][0].numpy(),
             times=d["frame_times"][0].numpy(), names=json.dumps(names))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], sys.argv[3])
