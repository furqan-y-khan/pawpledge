"""Export the ImageNet-pretrained MobileNetV3-Small pet checker to ONNX + labels JSON.

Used by the app to (a) tell cats from dogs and (b) warn on non-pet uploads.
ImageNet-1k class indices 151-268 are dogs and 281-285 are cats in torchvision's ordering.
"""
import json
import sys
from pathlib import Path

import torch
import torchvision
from torchvision import models

OUT_DIR = Path(r"C:\Users\furka\Desktop\Kaggle\selfchoosekaggle\modeling\outputs\petcheck")
OUT_DIR.mkdir(parents=True, exist_ok=True)
APP_MODELS = Path(r"C:\Users\furka\Desktop\Kaggle\selfchoosekaggle\app\models")
APP_DATA = Path(r"C:\Users\furka\Desktop\Kaggle\selfchoosekaggle\app\data")
APP_MODELS.mkdir(parents=True, exist_ok=True)
APP_DATA.mkdir(parents=True, exist_ok=True)


class Wrapper(torch.nn.Module):
    def __init__(self, model):
        super().__init__()
        self.model = model

    def forward(self, x):
        return self.model(x)


def main():
    weights = models.MobileNet_V3_Small_Weights.IMAGENET1K_V1
    model = models.mobilenet_v3_small(weights=weights).eval()
    labels = weights.meta["categories"]
    onnx_path = OUT_DIR / "petcheck_mobilenetv3_small.onnx"
    dummy = torch.randn(1, 3, 224, 224)
    torch.onnx.export(
        Wrapper(model), dummy, str(onnx_path),
        input_names=["input"], output_names=["logits"],
        dynamic_axes={"input": {0: "batch"}, "logits": {0: "batch"}},
        opset_version=17,
    )
    (APP_DATA / "imagenet_labels.json").write_text(json.dumps(labels), encoding="utf-8")
    print("exported", onnx_path, "labels", len(labels))

    # parity check with onnxruntime
    import onnxruntime as ort
    import numpy as np
    sess = ort.InferenceSession(str(onnx_path), providers=["CPUExecutionProvider"])
    x = np.random.rand(1, 3, 224, 224).astype("float32")
    with torch.no_grad():
        pt = model(torch.from_numpy(x)).numpy()
    ox = sess.run(None, {"input": x})[0]
    print("max abs diff:", float(np.abs(pt - ox).max()))


if __name__ == "__main__":
    main()
