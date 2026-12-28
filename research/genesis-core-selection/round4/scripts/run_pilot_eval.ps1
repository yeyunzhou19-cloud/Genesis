# Evaluate pilot checkpoints on hidden_test + legacy test (diagnostic)
$ErrorActionPreference = 'Stop'
$env:Path = "X:\Genesis-round4\tools\uv;C:\Users\Administrator\.local\bin;" + $env:Path
Set-Location X:\Genesis-round4
$py = ".\.venv\Scripts\python.exe"
$eval = "X:\Genesis-round4\code\evaluation\evaluate_sft.py"
$groups = @('A','E','F')
foreach ($g in $groups) {
  $model = "X:\Genesis-round4\runs\pilot-$g-s42\final"
  if (-not (Test-Path $model)) { Write-Host "SKIP missing $model"; continue }
  foreach ($split in @(
    @{name='hidden'; path='X:\Genesis-round4\data\hidden_test.jsonl'},
    @{name='legacy_test'; path='X:\Genesis-round4\data\test.inputs.jsonl'}
  )) {
    $out = "X:\Genesis-round4\runs\pilot-$g-s42\eval_$($split.name).json"
    Write-Host "EVAL $g $($split.name)"
    & $py $eval --model $model --data $split.path --out $out --device cuda --dtype bf16 --max-new-tokens 256
  }
}
