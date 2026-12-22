"""Register, run and record the S34 evaluation and corpus preparation through the lab.

S34 trains no parameters. The lab cumulative step ledger is previewed with a cap
of zero training steps and must stay unchanged. Each job is registered by a
fingerprint of its inputs before it runs, skipped when its recorded outputs still
match, and charged to a separate evaluation ledger in wall-clock seconds.
Adapted from experiments/s33/lab_flow.py.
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
EVIDENCE = ROOT / "lab/evidence/s34"
WORK = ROOT / "runs/genesis-s34"
LEDGER = WORK / "ledger.json"
PLAN = HERE / "plan.toml"

OUTPUTS = {
    "evaluate": ["fragments.csv"],
    "corpus": ["corpus_manifest.csv", "corpus_summary.json"],
    "summarize": ["summary.csv", "paired.csv"],
}
MODULES = {
    "evaluate": "experiments.s34.evaluate",
    "corpus": "experiments.s34.corpus",
    "summarize": "experiments.s34.summarize",
}


def sha(path):
    return digest(Path(path).read_bytes())


def inputs():
    files = [
        HERE / "common.py",
        HERE / "evaluate.py",
        HERE / "corpus.py",
        HERE / "summarize.py",
        HERE / "lab_flow.py",
        HERE / "plan.toml",
        HERE / "sources.sha256",
        *sorted((HERE / "data").glob("*.txt")),
        *sorted((HERE / "corpus/raw").glob("*.txt")),
        HERE / "corpus/pg_catalog.csv",
        ROOT / "experiments/s28/weights.sha256",
        *sorted((ROOT / "experiments/s28/weights").glob("gru-1000.pt.*")),
        *sorted((ROOT / "src/genesis").glob("*.py")),
        *sorted((ROOT / "lab").glob("*.py")),
    ]
    for folder in ("s18", "s19"):
        base = ROOT / "experiments" / folder
        for line in (base / "sources.sha256").read_text().splitlines():
            files.append(base / line.split()[1])
    missing = [str(p) for p in files if not p.exists()]
    if missing:
        raise FileNotFoundError(f"missing inputs: {missing[:5]}")
    return {str(p.relative_to(ROOT)): sha(p) for p in files}


def job_key(job, deps):
    spec = dict(job=job, inputs=deps, torch=str(torch.__version__))
    if job == "corpus":
        import opencc

        spec["opencc"] = getattr(opencc, "__version__", "unknown")
    return digest(json.dumps(spec, sort_keys=True).encode()), spec


def ledger():
    if LEDGER.exists():
        data = json.loads(LEDGER.read_text())
        if abs(data["charged_seconds"] - sum(e["seconds"] for e in data["events"])) > 1e-6:
            raise ValueError("Evaluation ledger mismatch")
        return data
    return dict(unit="wall_seconds", charged_seconds=0.0, events=[])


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
    if jobs != ["evaluate", "corpus", "summarize"]:
        raise ValueError("Unexpected job list")
    torch.set_num_threads(2)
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
            record = WORK / job / "result.json"
            if intact(job) and json.loads(record.read_text())["key"] == key:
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
                subprocess.run([sys.executable, "-m", MODULES[job]], cwd=ROOT, check=True)
                event["status"] = "done"
            except BaseException as exc:
                event.update(status="interrupted", error=type(exc).__name__)
                raise
            finally:
                event["seconds"] = round(time.monotonic() - start, 3)
                book["charged_seconds"] = round(sum(e["seconds"] for e in book["events"]), 3)
                write(LEDGER, book)
            if book["charged_seconds"] > cap:
                event["status"] = "over_cap"
                write(LEDGER, book)
                raise RuntimeError("Evaluation time cap exceeded")
            write(folder / "result.json",
                  dict(key=key, spec=spec, outputs={n: sha(HERE / n) for n in OUTPUTS[job]}))
            actions.append(dict(job=job, key=key, action="new", seconds=event["seconds"]))
            projected = book["charged_seconds"]
        train_after = training_plan(plan)
        if train_after["charged"] != train_before["charged"]:
            raise RuntimeError("Training ledger changed during an evaluation-only run")
        report = dict(
            plan=plan,
            executed=execute,
            actions=actions,
            evaluation_ledger=dict(unit=book["unit"], cap=cap, before=before,
                                   charged=book["charged_seconds"], events=book["events"]),
            training_ledger_preview=dict(before=train_before, after=train_after),
            environment=dict(python=platform.python_version(), torch=str(torch.__version__),
                             threads=torch.get_num_threads()),
            inputs=deps,
            outputs={n: sha(HERE / n) for names in OUTPUTS.values() for n in names
                     if (HERE / n).exists()},
        )
        if execute:
            EVIDENCE.mkdir(parents=True, exist_ok=True)
            write(EVIDENCE / "registry.json", report)
            write(EVIDENCE / "ledger.json", book)
        print(json.dumps({k: report[k] for k in ("actions", "evaluation_ledger", "training_ledger_preview")},
                         indent=2, ensure_ascii=False))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=["plan", "run"])
    args = parser.parse_args()
    run(args.action == "run")
