"""Merge ONNX external-data files into a single self-contained .onnx model."""
import argparse
from pathlib import Path

import onnx


def merge(src: Path, dst: Path):
    model = onnx.load(str(src), load_external_data=True)
    dst.parent.mkdir(parents=True, exist_ok=True)
    onnx.save_model(model, str(dst), save_as_external_data=False)
    print(f"{src.name} -> {dst} ({dst.stat().st_size / 1e6:.2f} MB)")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("src")
    ap.add_argument("dst")
    args = ap.parse_args()
    merge(Path(args.src), Path(args.dst))
