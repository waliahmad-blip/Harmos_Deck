"""Conservation circuit: sum(amounts) - claimed_total, zero when balanced."""
import torch
import torch.nn as nn

BATCH = 4


class Conservation(nn.Module):
    def forward(self, amounts, claimed_total):
        return torch.sum(amounts, dim=1, keepdim=True) - claimed_total


model = Conservation()
model.eval()
torch.onnx.export(
    model,
    (torch.zeros(1, BATCH), torch.zeros(1, 1)),
    "circuits/conservation.onnx",
    input_names=["amounts", "claimed_total"],
    output_names=["residual"],
    opset_version=17,
    dynamo=False,
)
print("wrote circuits/conservation.onnx")
