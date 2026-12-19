"""Create a temporary (untrained) compact adoption ONNX model so the UI flow can be tested end-to-end
before the final Kaggle GPU outputs are downloaded."""
from pathlib import Path

import torch
import torch.nn as nn

N = 21
OUT = Path(r"C:\Users\furka\Desktop\Kaggle\selfchoosekaggle\app\models\adoption.onnx")


class Net(nn.Module):
    def __init__(self):
        super().__init__()
        self.fc1 = nn.Linear(N, 64)
        self.fc2 = nn.Linear(64, 64)
        self.head = nn.Linear(64, 5)

    def forward(self, x):
        z = (x - 0.5) / 2.0
        z = torch.relu(self.fc1(z))
        z = torch.relu(self.fc2(z))
        return torch.softmax(self.head(z), dim=1)


torch.manual_seed(0)
m = Net().eval()
torch.onnx.export(m, torch.zeros(1, N), str(OUT), input_names=["input"], output_names=["probs"],
                  dynamic_axes={"input": {0: "batch"}, "probs": {0: "batch"}}, opset_version=17)
import onnx
mo = onnx.load(str(OUT), load_external_data=True)
onnx.save_model(mo, str(OUT))
ext = Path(str(OUT) + ".data")
if ext.exists():
    ext.unlink()
print("wrote", OUT, OUT.stat().st_size)
