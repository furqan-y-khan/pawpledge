"""Robust resumable Kaggle downloader (competitions + datasets), bypassing CLI stalls."""
import os
import sys
import time
import zipfile

import requests
from kaggle.api.kaggle_api_extended import KaggleApi


def stream_download(url, outfile, label):
    os.makedirs(os.path.dirname(outfile), exist_ok=True)
    pos = os.path.getsize(outfile) if os.path.exists(outfile) else 0
    headers = {"Range": f"bytes={pos}-"} if pos else {}
    r = requests.get(url, headers=headers, stream=True, timeout=60)
    if pos and r.status_code == 200:
        pos = 0
        mode = "wb"
    elif r.status_code in (200, 206):
        mode = "ab" if pos else "wb"
    else:
        raise RuntimeError(f"HTTP {r.status_code} for {label}")
    total = None
    cr = r.headers.get("Content-Range")
    if cr and "/" in cr:
        total = int(cr.split("/")[-1])
    elif r.headers.get("Content-Length"):
        total = pos + int(r.headers["Content-Length"])
    print(f"[{label}] starting at {pos} bytes, total={total}", flush=True)
    last = time.time()
    with open(outfile, mode) as f:
        for chunk in r.iter_content(1024 * 1024):
            if not chunk:
                continue
            f.write(chunk)
            pos += len(chunk)
            if time.time() - last > 5:
                pct = f"{pos / total * 100:.1f}%" if total else "?"
                print(f"[{label}] {pos / 1e6:.1f} MB / {total / 1e6:.1f} MB ({pct})", flush=True)
                last = time.time()
    print(f"[{label}] done: {pos} bytes", flush=True)
    return pos


def unzip(zip_path, dest):
    print("[unzip]", zip_path, "->", dest, flush=True)
    with zipfile.ZipFile(zip_path) as z:
        z.extractall(dest)
    print("[unzip] complete", flush=True)


def main():
    what = sys.argv[1]
    base = r"C:\Users\furka\Desktop\Kaggle\selfchoosekaggle\data\raw"
    api = KaggleApi()
    api.authenticate()
    if what == "competition":
        from kagglesdk.competitions.types.competition_api_service import ApiDownloadDataFilesRequest

        name = sys.argv[2]
        with api.build_kaggle_client() as kaggle:
            req = ApiDownloadDataFilesRequest()
            req.competition_name = name
            resp = kaggle.competitions.competition_api_client.download_data_files(req)
        out = os.path.join(base, name, f"{name}.zip")
        stream_download(resp.url, out, name)
        unzip(out, os.path.join(base, name))
    elif what == "dataset":
        from kagglesdk.datasets.types.dataset_api_service import ApiDownloadDatasetRequest

        ref = sys.argv[2]
        owner, ds = ref.split("/")
        with api.build_kaggle_client() as kaggle:
            req = ApiDownloadDatasetRequest()
            req.owner_slug = owner
            req.dataset_slug = ds
            resp = kaggle.datasets.dataset_api_client.download_dataset(req)
        out = os.path.join(base, ds, f"{ds}.zip")
        stream_download(resp.url, out, ds)
        unzip(out, os.path.join(base, ds))
    else:
        raise SystemExit("usage: download_kaggle.py competition|dataset <ref>")


if __name__ == "__main__":
    main()
