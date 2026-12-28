# Round5 multi-seed formal for selected groups after Round4 pilot.
# Usage: .\run_multiseed_sft.ps1 -Groups A,E -Seeds 42,43,44,45,46
param(
  [string]$Groups = "A,E,F",
  [string]$Seeds = "42,43,44,45,46",
  [string]$StudentDir = "X:\Genesis-round4\models\SmolLM2-360M-Instruct",
  [int]$TokenBudget = 145288
)
$ErrorActionPreference = "Stop"
$env:Path = "X:\Genesis-round4\tools\uv;C:\Users\Administrator\.local\bin;" + $env:Path
Set-Location X:\Genesis-round4
$py = ".\.venv\Scripts\python.exe"
$trainPy = "X:\Genesis-round4\code\training\train_sft.py"
$map = @{
  A = "X:\Genesis-round4\data\groups\group_A.jsonl"
  E = "X:\Genesis-round4\data\groups\group_E.jsonl"
  F = "X:\Genesis-round4\data\groups\group_F.jsonl"
}
New-Item -ItemType Directory -Force -Path X:\Genesis-round4\runs\round5 | Out-Null
foreach ($g in $Groups.Split(",")) {
  $g = $g.Trim()
  foreach ($s in $Seeds.Split(",")) {
    $s = [int]$s.Trim()
    $out = "X:\Genesis-round4\runs\round5\$g-s$s"
    if ((Test-Path "$out\final") -and (Test-Path "$out\train_log.json")) {
      Write-Host "SKIP $g seed $s"
      continue
    }
    New-Item -ItemType Directory -Force -Path $out | Out-Null
    Write-Host "TRAIN $g seed $s"
    & $py $trainPy --model $StudentDir --group $g --data $map[$g] --out $out --seed $s --budget-mode tokens --token-budget $TokenBudget --device cuda --dtype bf16 --batch 1 --grad-accum 8 --max-length 512 --lr 5e-5 --grad-checkpoint
    if ($LASTEXITCODE -ne 0) { throw "train failed $g $s" }
  }
}
