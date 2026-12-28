# Reproduce Round4 (draft)

## On Windows 5060

```powershell
$env:Path = "X:\Genesis-round4\tools\uv;C:\Users\Administrator\.local\bin;" + $env:Path
Set-Location X:\Genesis-round4
# ensure deps
uv pip install --python .\.venv\Scripts\python.exe transformers datasets accelerate trl peft safetensors sentencepiece protobuf huggingface_hub
# after syncing round4 code + round2 group jsonl:
.\.venv\Scripts\python.exe path\to\round4\training\train_sft.py --model models\STUDENT --group A --data data\group_A.jsonl --out runs\A-s42 --seed 42 --budget-mode tokens --token-budget 145288 --device cuda --dtype bf16 --batch 1 --grad-accum 8
```

## On box (docs / CPU only)

```bash
cd /workspace/genesis
python3 research/genesis-core-selection/round4/datasets/build_hidden_test.py --out research/genesis-core-selection/round4/datasets/hidden_test.jsonl --n 600
```

Weights stay outside git. Record revision + sha256 in manifests.
