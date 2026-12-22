"""Register, run and record the S33 evaluation through the lab manager.

S33 trains no parameters. The lab cumulative step ledger is therefore planned
with a cap of zero training steps and must stay unchanged. Each evaluation job
is registered before it runs, skipped when its recorded outputs still match,
and charged to a separate evaluation ledger in CPU seconds.
"""

import argparse
import fcntl
import json
import platform
import subprocess
import sys
import time
import tomllib
from pathlib import Path

import torch

from lab.run import digest, write
from lab import memory

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
EVIDENCE = ROOT / "lab/evidence/s33"
WORK = ROOT / "runs/genesis-s33"
LEDGER = WORK / "ledger.json"
PLAN = HERE / "plan.toml"

OUTPUTS = {
    "study": ["detection.csv", "timeline.csv", "fragments.csv"],
    "summarize": [
        "summary.csv",
        "detection_summary.csv",
        "sensitivity.csv",
    ],
}
MODULES = {"study": "experiments.s33.study", "summarize": "experiments.s33.summarize"}


def sha(path):
    return digest(Path(path).read_bytes())


def inputs():
    files = [
        HERE / "study.py",
        HERE / "summarize.py",
        HERE / "lab_flow.py",
        PLAN,
        ROOT / "experiments/s30/reviewers.pt",
        ROOT / "experiments/s31/study.py",
        ROOT / "experiments/s32/study.py",
        ROOT / "experiments/s32/fragments.csv",
        *sorted((ROOT / "src/genesis").glob("*.py")),
        ROOT / "benchmarks/replay.py",
        *sorted((ROOT / "lab").glob("*.py")),
    ]
    for folder in ("s18", "s19"):
        base = ROOT / "experiments" / folder
        for line in (base / "sources.sha256").read_text().splitlines():
            files.append(base / line.split()[1])
    weights = ROOT / "experiments/s24/weights"
    files += sorted(weights.glob("ctm-6439616.pt.*"))
    return {str(p.relative_to(ROOT)): sha(p) for p in files}


def job_key(job, deps):
    spec = dict(job=job, inputs=deps, torch=str(torch.__version__))
    return digest(json.dumps(spec, sort_keys=True).encode()), spec


def ledger():
    if LEDGER.exists():
        data = json.loads(LEDGER.read_text())
        if abs(data["charged_seconds"] - sum(e["seconds"] for e in data["events"])) > 1e-6:
            raise ValueError("Evaluation ledger mismatch")
        return data
    return dict(unit="cpu_seconds", charged_seconds=0.0, events=[])


def training_plan(plan):
    """Use the lab v4 ledger entry in preview mode. Never trains."""
    corpus = ROOT / plan["lab"]["corpus"]
    if not corpus.exists():
        subprocess.run([sys.executable, "lab/data.py"], cwd=ROOT, check=True)
    result = memory.manage(
        tomllib.loads((ROOT / plan["lab"]["config"]).read_text()),
        corpus.read_text(encoding="utf8"),
        plan["lab"]["training_step_cap"],
        execute=False,
    )
    return dict(
        cap=result["cap"],
        before=result["before"],
        charged=result["charged"],
        projected=result["projected"],
        counts=result["counts"],
        history_records=len(memory.history()),
    )


def intact(job):
    record = WORK / job / "result.json"
    if not record.exists():
        return False
    row = json.loads(record.read_text())
    return all((HERE / n).exists() and sha(HERE / n) == h for n, h in row["outputs"].items())


def run(execute):
    plan = tomllib.loads(PLAN.read_text())
    cap = plan["evaluation"]["seconds_cap"]
    jobs = plan["evaluation"]["jobs"]
    if jobs != ["study", "summarize"]:
        raise ValueError("Unexpected job list")
    torch.set_num_threads(1)
    WORK.mkdir(parents=True, exist_ok=True)
    with (WORK / "lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        deps = inputs()
        book = ledger()
        before = book["charged_seconds"]
        train_before = training_plan(plan)
        actions = []
        projected = before
        for job in jobs:
            key, spec = job_key(job, deps)
            if intact(job) and json.loads((WORK / job / "result.json").read_text())["key"] == key:
                actions.append(dict(job=job, key=key, action="reuse"))
                continue
            if projected >= cap:
                actions.append(dict(job=job, key=key, action="defer"))
                continue
            if not execute:
                actions.append(dict(job=job, key=key, action="new"))
                continue
            folder = WORK / job
            folder.mkdir(exist_ok=True)
            start = time.monotonic()
            event = dict(job=job, key=key, status="reserved", seconds=0.0)
            book["events"].append(event)
            try:
                subprocess.run(
                    [sys.executable, "-m", MODULES[job]], cwd=ROOT, check=True
                )
                event["status"] = "done"
            except BaseException as exc:
                event.update(status="interrupted", error=type(exc).__name__)
                raise
            finally:
                event["seconds"] = round(time.monotonic() - start, 3)
                book["charged_seconds"] = round(
                    sum(e["seconds"] for e in book["events"]), 3
                )
                write(LEDGER, book)
            if book["charged_seconds"] > cap:
                event["status"] = "over_cap"
                write(LEDGER, book)
                raise RuntimeError("Evaluation time cap exceeded")
            write(
                folder / "result.json",
                dict(key=key, spec=spec, outputs={n: sha(HERE / n) for n in OUTPUTS[job]}),
            )
            actions.append(dict(job=job, key=key, action="new", seconds=event["seconds"]))
            projected = book["charged_seconds"]
        train_after = training_plan(plan)
        if train_after["charged"] != train_before["charged"]:
            raise RuntimeError("Training ledger changed during an evaluation-only run")
        report = dict(
            plan=plan,
            executed=execute,
            actions=actions,
            evaluation_ledger=dict(
                unit="cpu_seconds",
                cap=cap,
                before=before,
                charged=book["charged_seconds"],
                events=book["events"],
            ),
            training_ledger_preview=dict(before=train_before, after=train_after),
            environment=dict(
                python=platform.python_version(),
                torch=str(torch.__version__),
                threads=torch.get_num_threads(),
            ),
            inputs=deps,
            outputs={
                n: sha(HERE / n)
                for names in OUTPUTS.values()
                for n in names
                if (HERE / n).exists()
            },
        )
        if execute:
            EVIDENCE.mkdir(parents=True, exist_ok=True)
            write(EVIDENCE / "registry.json", report)
            write(EVIDENCE / "ledger.json", book)
        print(json.dumps({k: report[k] for k in ("actions", "evaluation_ledger", "training_ledger_preview")}, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=["plan", "run"])
    args = parser.parse_args()
    run(args.action == "run")
