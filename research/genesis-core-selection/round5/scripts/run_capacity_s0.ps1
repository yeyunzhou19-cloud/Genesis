# Round5 capacity: SmolLM2-135M vs existing 360M recipe (same family).
# Downloads 135M tokenizer+weights (no ONNX), trains A and E seed42 only as first capacity probe.
$ErrorActionPreference = "Stop"
$env:Path = "X:\Genesis-round4\tools\uv;C:\Users\Administrator\.local\bin;" + $env:Path
Set-Location X:\Genesis-round4
$py = ".\.venv\Scripts\python.exe"
$dest = "X:\Genesis-round4\models\SmolLM2-135M-Instruct"
New-Item -ItemType Directory -Force -Path $dest, X:\Genesis-round4\runs\round5 | Out-Null
& $py -c "from huggingface_hub import hf_hub_download, snapshot_download; import os; repo='HuggingFaceTB/SmolLM2-135M-Instruct'; dest=r'X:\Genesis-round4\models\SmolLM2-135M-Instruct';
files=['config.json','generation_config.json','tokenizer.json','tokenizer_config.json','vocab.json','merges.txt','special_tokens_map.json','model.safetensors','README.md']
for f in files:
  try:
    print(hf_hub_download(repo_id=repo, filename=f, local_dir=dest))
  except Exception as e:
    print('skip', f, e)
"
$trainPy = "X:\Genesis-round4\code\training\train_sft.py"
foreach ($pair in @(@("A","group_A.jsonl"), @("E","group_E.jsonl"))) {
  $g=$pair[0]; $data="X:\Genesis-round4\data\groups\" + $pair[1]
  $out = "X:\Genesis-round4\runs\round5\S0-$g-s42"
  if (Test-Path "$out\final") { Write-Host "SKIP $out"; continue }
  New-Item -ItemType Directory -Force -Path $out | Out-Null
  & $py $trainPy --model $dest --group $g --data $data --out $out --seed 42 --budget-mode tokens --token-budget 145288 --device cuda --dtype bf16 --batch 1 --grad-accum 8 --max-length 512 --lr 5e-5 --grad-checkpoint
  if ($LASTEXITCODE -ne 0) { throw "capacity train failed $g" }
}
