# After Round4 A/E/F pilot numbers exist: run factor-split pilot seed 42 on 360M.
# Factors: A0,F1,E1,B1,Ev with same token budget.
$ErrorActionPreference = "Stop"
$env:Path = "X:\Genesis-round4\tools\uv;C:\Users\Administrator\.local\bin;" + $env:Path
Set-Location X:\Genesis-round4
$py = ".\.venv\Scripts\python.exe"
$trainPy = "X:\Genesis-round4\code\training\train_sft.py"
$model = "X:\Genesis-round4\models\SmolLM2-360M-Instruct"
$dataRoot = "X:\Genesis-round4\data\factor_split"
New-Item -ItemType Directory -Force -Path $dataRoot, X:\Genesis-round4\runs\factor_split | Out-Null

# Build factor groups if missing (requires group_B on disk)
if (-not (Test-Path "$dataRoot\manifest.json")) {
  if (-not (Test-Path "X:\Genesis-round4\data\groups\group_B.jsonl")) {
    throw "group_B.jsonl missing; copy from GitHub branch before factor split"
  }
  & $py X:\Genesis-round4\code\experiments\factor_split\build_factor_groups.py --groups-dir X:\Genesis-round4\data\groups --out $dataRoot
}

foreach ($g in @("A0","F1","E1","B1","Ev")) {
  $out = "X:\Genesis-round4\runs\factor_split\$g-s42"
  if ((Test-Path "$out\final") -and (Test-Path "$out\train_log.json")) {
    Write-Host "SKIP $g"
    continue
  }
  New-Item -ItemType Directory -Force -Path $out | Out-Null
  Write-Host "TRAIN factor $g"
  & $py $trainPy --model $model --group $g --data "$dataRoot\$g.jsonl" --out $out --seed 42 --budget-mode tokens --token-budget 145288 --device cuda --dtype bf16 --batch 1 --grad-accum 8 --max-length 512 --lr 5e-5 --grad-checkpoint
  if ($LASTEXITCODE -ne 0) { throw "factor train failed $g" }
}
