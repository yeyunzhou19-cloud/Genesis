# Continues A/E/F pilot if unfinished, then evaluates. Idempotent.
$ErrorActionPreference = 'Continue'
$env:Path = "X:\Genesis-round4\tools\uv;C:\Users\Administrator\.local\bin;" + $env:Path
Set-Location X:\Genesis-round4
$py = ".\.venv\Scripts\python.exe"
$model = "X:\Genesis-round4\models\SmolLM2-360M-Instruct"
$trainPy = "X:\Genesis-round4\code\training\train_sft.py"
$evalPy = "X:\Genesis-round4\code\evaluation\evaluate_sft.py"
$log = "X:\Genesis-round4\runs\continue_pilot.log"

function Train-IfNeeded($g, $data) {
  $out = "X:\Genesis-round4\runs\pilot-$g-s42"
  $final = Join-Path $out "final"
  $tlog = Join-Path $out "train_log.json"
  if ((Test-Path $final) -and (Test-Path $tlog)) {
    Add-Content $log "[$(Get-Date -Format o)] SKIP train $g (final exists)"
    return 0
  }
  New-Item -ItemType Directory -Force -Path $out | Out-Null
  Add-Content $log "[$(Get-Date -Format o)] START train $g"
  & $py $trainPy --model $model --group $g --data $data --out $out --seed 42 --budget-mode tokens --token-budget 145288 --device cuda --dtype bf16 --batch 1 --grad-accum 8 --max-length 512 --lr 5e-5 --grad-checkpoint
  $code = $LASTEXITCODE
  Add-Content $log "[$(Get-Date -Format o)] END train $g exit=$code"
  return $code
}

function Eval-IfNeeded($g) {
  $modelDir = "X:\Genesis-round4\runs\pilot-$g-s42\final"
  if (-not (Test-Path $modelDir)) {
    Add-Content $log "[$(Get-Date -Format o)] SKIP eval $g (no final)"
    return
  }
  foreach ($pair in @(
    @("hidden", "X:\Genesis-round4\data\hidden_test.jsonl"),
    @("legacy_test", "X:\Genesis-round4\data\test.inputs.jsonl")
  )) {
    $name = $pair[0]; $data = $pair[1]
    $out = "X:\Genesis-round4\runs\pilot-$g-s42\eval_$name.json"
    if (Test-Path $out) {
      Add-Content $log "[$(Get-Date -Format o)] SKIP eval $g $name"
      continue
    }
    Add-Content $log "[$(Get-Date -Format o)] START eval $g $name"
    & $py $evalPy --model $modelDir --data $data --out $out --device cuda --dtype bf16 --max-new-tokens 256
    Add-Content $log "[$(Get-Date -Format o)] END eval $g $name exit=$LASTEXITCODE"
  }
}

# Wait until no other heavy train holds GPU? If A still running under another process, exit and let caller retry.
# Detect unfinished A without final but python running: do not start duplicate.
if (-not (Test-Path "X:\Genesis-round4\runs\pilot-A-s42\final")) {
  $pyCount = @(Get-Process python -EA SilentlyContinue).Count
  if ($pyCount -ge 1) {
    Add-Content $log "[$(Get-Date -Format o)] WAIT A still running python=$pyCount"
    exit 0
  }
}

$c = Train-IfNeeded "A" "X:\Genesis-round4\data\groups\group_A.jsonl"
if ($c -ne 0) { exit $c }
$c = Train-IfNeeded "E" "X:\Genesis-round4\data\groups\group_E.jsonl"
if ($c -ne 0) { exit $c }
$c = Train-IfNeeded "F" "X:\Genesis-round4\data\groups\group_F.jsonl"
if ($c -ne 0) { exit $c }

foreach ($g in @("A","E","F")) { Eval-IfNeeded $g }

# Summarize metrics to JSON without weights
& $py -c @"
import json
from pathlib import Path
root=Path(r'X:\Genesis-round4\runs')
out={'pilot':'A/E/F seed42 T3 SmolLM2-360M','runs':{}}
for g in ['A','E','F']:
    d=root/f'pilot-{g}-s42'
    rec={'train':None,'eval':{}}
    tl=d/'train_log.json'
    if tl.exists():
        t=json.loads(tl.read_text(encoding='utf-8'))
        rec['train']={k:t.get(k) for k in ['group','seed','train_mode','nonpad_tokens_seen_est','completion_tokens_seen_est','train_seconds','peak_vram_mb','train_loss','global_step','n_params','n_trainable','gpu_name']}
    for name in ['hidden','legacy_test']:
        p=d/f'eval_{name}.json'
        if p.exists():
            s=json.loads(p.read_text(encoding='utf-8')).get('summary',{})
            rec['eval'][name]={k:s.get(k) for k in ['n','strict_correct','content_correct','strict_acc','content_acc','seconds','tokens_per_sec','peak_vram_mb','invalid_empty']}
    out['runs'][g]=rec
Path(r'X:\Genesis-round4\runs\pilot_summary.json').write_text(json.dumps(out,indent=2),encoding='utf-8')
print(json.dumps(out,indent=2))
"@

Add-Content $log "[$(Get-Date -Format o)] PILOT PIPELINE COMPLETE"
