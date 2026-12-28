"""Log partition of frozen output rows for exact full-vocabulary cross entropy."""

import torch, sys
from transformers import AutoModelForCausalLM

torch.set_num_threads(5)
data = torch.load("cache/f.pt", weights_only=True)
model = (
    AutoModelForCausalLM.from_pretrained(sys.argv[1], local_files_only=True)
    .eval()
    .requires_grad_(False)
)
W = model.lm_head.weight
values = []
winners = []
with torch.inference_mode():
    for block in torch.cat([x for x, y, n in data["features"]]).split(192):
        scores = block @ W.T
        scores[:, data["vocab"]] = -torch.inf
        values.append(scores.logsumexp(1))
        winners.append(scores.argmax(1))
torch.save(torch.cat(values), "cache/logsum.pt")
torch.save(torch.cat(winners), "cache/winners.pt")
