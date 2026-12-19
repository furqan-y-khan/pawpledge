"""Local fallback: compute first-photo PawPularity features for all adoption profiles with the exported
v4 PawPularity ONNX model (single best-fold model; the Notebook uses the 5-fold ensemble)."""
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

import onnxruntime as ort
import numpy as np
import pandas as pd
from PIL import Image

ROOT = Path(r"C:\Users\furka\Desktop\Kaggle\selfchoosekaggle")
ADOPT = ROOT / "data" / "raw" / "petfinder-ai-fur-good" / "petfinder-adoption-prediction"
MODEL = ROOT / "app" / "models" / "pawpularity.onnx"
OUT = ROOT / "modeling" / "outputs" / "adoption"
OUT.mkdir(parents=True, exist_ok=True)
MEAN = np.array([0.485, 0.456, 0.406], dtype=np.float32)
STD = np.array([0.229, 0.224, 0.225], dtype=np.float32)

_tls = threading.local()


def get_sess():
    if not hasattr(_tls, "sess"):
        so = ort.SessionOptions()
        so.intra_op_num_threads = 1
        so.inter_op_num_threads = 1
        _tls.sess = ort.InferenceSession(str(MODEL), sess_options=so, providers=["CPUExecutionProvider"])
    return _tls.sess


def infer(item):
    i, path = item
    try:
        im = Image.open(path)
        im.draft("RGB", (448, 448))
        im = im.convert("RGB").resize((224, 224), Image.BILINEAR)
        a = (np.asarray(im, dtype=np.float32) / 255.0 - MEAN) / STD
        x = np.transpose(a, (2, 0, 1))[None].astype(np.float32)
        s, f = get_sess().run(None, {"input": x})
        return i, float(s[0][0]), [float(v) for v in f[0]]
    except Exception:
        return i, None, None


def main():
    df = pd.read_csv(ADOPT / "train" / "train.csv")
    img_dir = ADOPT / "train_images"
    first_img = {}
    for f in sorted(img_dir.iterdir()):
        pid = f.name.split("-")[0]
        if pid not in first_img:
            first_img[pid] = f
    items = [(i, first_img[str(pid)]) for i, pid in enumerate(df["PetID"]) if str(pid) in first_img]
    print("profiles:", len(df), "images:", len(items), flush=True)
    scores = np.full(len(df), np.nan)
    flags = np.full((len(df), 12), np.nan)
    t0 = time.time()
    done = 0
    with ThreadPoolExecutor(max_workers=8) as ex:
        futs = [ex.submit(infer, it) for it in items]
        for fut in as_completed(futs):
            i, s, f = fut.result()
            if s is not None:
                scores[i] = s
                flags[i] = f
            done += 1
            if done % 1000 == 0:
                elapsed = time.time() - t0
                print(f"{done}/{len(items)} in {elapsed:.0f}s ({done/elapsed:.1f}/s)", flush=True)
    out = pd.DataFrame({"PetID": df["PetID"].astype(str), "paw_score": scores})
    for i in range(12):
        out[f"flag_{i}"] = flags[:, i]
    out.to_csv(OUT / "adoption_photo_features.csv", index=False)
    print("coverage:", round(float(out["paw_score"].notna().mean()), 3), "time", round(time.time() - t0, 1), "s", flush=True)


if __name__ == "__main__":
    main()
