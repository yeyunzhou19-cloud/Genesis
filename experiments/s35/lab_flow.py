"""Register, run and record the S35 CTM experiment through the lab.

Evaluation jobs (existing, evaluate, summarize) never train parameters. They are
registered by a fingerprint of their inputs, skipped when recorded outputs still
match, and charged to an evaluation ledger in wall-clock seconds.

The training job trains the ~10M CTM on the S34 corpus. Its optimizer steps are
recorded in a separate S35 training ledger (unit: optimizer steps). The lab v4
cumulative training ledger only tracks lab-managed training jobs; it is previewed
before and after with a cap of zero and must stay unchanged.

Adapted from experiments/s34/lab_flow.py.
"""

import argparse
import csv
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
EVIDENCE = ROOT / "lab/evidence/s35"
WORK = ROOT / "runs/genesis-s35"
LEDGER = WORK / "ledger.json"
TRAIN_LEDGER = WORK / "training_ledger.json"
LOCAL = HERE / "runs"
PLAN = HERE / "plan.toml"

OUTPUTS = {
    "existing": ["existing.csv"],
    "evaluate": ["trained.csv"],
    "summarize": ["summary.csv", "paired.csv"],
}
MODULES = {
    "existing": "experiments.s35.evaluate_existing",
    "evaluate": "experiments.s35.evaluate",
    "summarize": "experiments.s35.summarize",
}
TRAINING = {
    "train_ctm10m_big": dict(tag="ctm1275-big-42", width=1275, data="big", seed=42, threads=8),
}


def sha(path):
    return digest(Path(path).read_bytes())


def inputs():
    files = [
        HERE / "common.py",
        HERE / "evaluate_existing.py",
        HERE / "evaluate.py",
        HERE / "summarize.py",
        HERE / "train.py",
        HERE / "lab_flow.py",
        HERE / "plan.toml",
        HERE / "__init__.py",
        EXP_CORPUS := ROOT / "experiments/s34/corpus/corpus.txt",
        ROOT / "experiments/s34/corpus_manifest.csv",
        ROOT / "experiments/s34/fragments.csv",
        ROOT / "experiments/s34/common.py",
        *sorted((ROOT / "experiments/s34/data").glob("*.txt")),
        *sorted((ROOT / "src/genesis").glob("*.py")),
        *sorted((ROOT / "lab").glob("*.py")),
        *sorted((ROOT / "runs/upstream/models/cells").glob("*.py")),
    ]
    for folder in ("s18", "s19"):
        base = ROOT / "experiments" / folder
        for line in (base / "sources.sha256").read_text().splitlines():
            files.append(base / line.split()[1])
    for folder in ("s20", "s21", "s22", "s23", "s24"):
        base = ROOT / "experiments" / folder
        files.append(base / "weights.sha256")
        files += sorted((base / "weights").glob("ctm-*"))
    missing = [str(p) for p in files if not p.exists()]
    if missing:
        raise FileNotFoundError(f"missing inputs: {missing[:5]}")
    return {str(p.relative_to(ROOT)): sha(p) for p in files}


def job_key(job, deps):
    spec = dict(job=job, inputs=deps, torch=str(torch.__version__))
    if job == "evaluate":
        spec["trained_weights"] = {p.name: sha(p) for p in sorted(LOCAL.glob("ctm*-*-*.pt"))
                                  if not p.name.endswith(".ckpt.pt")}
    return digest(json.dumps(spec, sort_keys=True).encode()), spec


def ledger(path, unit, field):
    if path.exists():
        data = json.loads(path.read_text())
        if abs(data[field] - sum(e[unit] for e in data["events"])) > 1e-6:
            raise ValueError(f"Ledger mismatch: {path}")
        return data
    return dict(unit=unit, **{field: 0}, events=[])


def training_plan(plan):
    corpus = ROOT / plan["lab"]["corpus"]
    if not corpus.exists():
        subprocess.run([sys.executable, "lab/data.py"], cwd=ROOT, check=True)
    result = memory.manage(
        tomllib.loads((ROOT / plan["lab"]["config"]).read_text()),
        corpus.read_text(encoding="utf8"),
        plan["lab"]["training_step_cap"],
        execute=False,
    )
    return dict(cap=result["cap"], before=result["before"], charged=result["charged"],
                projected=result["projected"], counts=result["counts"],
                history_records=len(memory.history()))


def intact(job):
    record = WORK / job / "result.json"
    if not record.exists():
        return False
    row = json.loads(record.read_text())
    return all((HERE / n).exists() and sha(HERE / n) == h for n, h in row["outputs"].items())


def trained_steps(tag):
    """Steps and targets recorded for a training run, from its progress file."""
    p = LOCAL / f"{tag}.progress.json"
    if not p.exists():
        return 0, 0, False
    d = json.loads(p.read_text())
    return d["steps_done"], d["targets_seen"], d["finished"]


def run_training(job, spec, book, cap, execute, actions):
    tag = spec["tag"]
    record = WORK / job / "result.json"
    final = LOCAL / f"{tag}.json"
    if record.exists() and final.exists():
        row = json.loads(record.read_text())
        if row.get("weights_sha256") == sha(LOCAL / f"{tag}.pt"):
            actions.append(dict(job=job, action="reuse"))
            return
    if not execute:
        actions.append(dict(job=job, action="new"))
        return
    done, _, already = trained_steps(tag)
    if already and final.exists():
        # Trained outside this flow (for example started directly and finished).
        # Register it without retraining and charge its recorded steps and seconds.
        meta = json.loads(final.read_text())
        prog = json.loads((LOCAL / f"{tag}.progress.json").read_text())
        event = dict(job=job, tag=tag, status="adopted", steps_before=0,
                     steps=prog["steps_done"], steps_after=prog["steps_done"],
                     seconds=meta["train_seconds"], invocations=meta.get("invocations"))
        book["events"].append(event)
        book["charged_steps"] = sum(e["steps"] for e in book["events"])
        book["charged_seconds"] = round(sum(e["seconds"] for e in book["events"]), 3)
        write(TRAIN_LEDGER, book)
        if book["charged_steps"] > cap:
            raise RuntimeError("Training step cap exceeded")
        (WORK / job).mkdir(exist_ok=True)
        write(record, dict(tag=tag, weights_sha256=sha(LOCAL / f"{tag}.pt"), result=meta))
        actions.append(dict(job=job, action="adopted", steps=event["steps"],
                            seconds=event["seconds"]))
        return
    cmd = [sys.executable, "-m", "experiments.s35.train", "--width", str(spec["width"]),
           "--data", spec["data"], "--seed", str(spec["seed"]), "--threads", str(spec["threads"])]
    if (LOCAL / f"{tag}.ckpt.pt").exists():
        cmd.append("--resume")
    start = time.monotonic()
    event = dict(job=job, tag=tag, status="reserved", steps_before=done, steps=0,
                 targets=0, seconds=0.0)
    book["events"].append(event)
    log = WORK / f"{job}.log"
    try:
        with log.open("a") as f:
            subprocess.run(cmd, cwd=ROOT, check=True, stdout=f, stderr=subprocess.STDOUT)
        event["status"] = "done"
    except BaseException as exc:
        event.update(status="interrupted", error=type(exc).__name__)
        raise
    finally:
        after, targets_after, finished = trained_steps(tag)
        event["steps"] = after - done
        event["steps_after"] = after
        event["seconds"] = round(time.monotonic() - start, 3)
        book["charged_steps"] = sum(e["steps"] for e in book["events"])
        book["charged_seconds"] = round(sum(e["seconds"] for e in book["events"]), 3)
        write(TRAIN_LEDGER, book)
    if book["charged_steps"] > cap:
        event["status"] = "over_cap"
        write(TRAIN_LEDGER, book)
        raise RuntimeError("Training step cap exceeded")
    if not finished:
        raise RuntimeError("Training stopped before the end; rerun to resume")
    (WORK / job).mkdir(exist_ok=True)
    write(record, dict(tag=tag, weights_sha256=sha(LOCAL / f"{tag}.pt"),
                       result=json.loads(final.read_text())))
    actions.append(dict(job=job, action="new", steps=event["steps"], seconds=event["seconds"]))


def run(execute, train):
    plan = tomllib.loads(PLAN.read_text())
    cap = plan["evaluation"]["seconds_cap"]
    jobs = plan["evaluation"]["jobs"]
    if jobs != ["existing", "evaluate", "summarize"]:
        raise ValueError("Unexpected job list")
    torch.set_num_threads(2)
    WORK.mkdir(parents=True, exist_ok=True)
    with (WORK / "lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        deps = inputs()
        book = ledger(LEDGER, "seconds", "charged_seconds")
        tbook = ledger(TRAIN_LEDGER, "steps", "charged_steps")
        tbook.setdefault("charged_seconds", 0.0)
        before = book["charged_seconds"]
        train_before = training_plan(plan)
        actions, tactions = [], []
        if train:
            for job in plan["training"]["jobs"]:
                run_training(job, TRAINING[job], tbook, plan["training"]["steps_cap"],
                             execute, tactions)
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
            raise RuntimeError("Lab training ledger changed")
        report = dict(
            plan=plan,
            executed=execute,
            actions=actions,
            training_actions=tactions,
            evaluation_ledger=dict(unit="wall_seconds", cap=cap, before=before,
                                   charged=book["charged_seconds"], events=book["events"]),
            s35_training_ledger=dict(unit="optimizer_steps", cap=plan["training"]["steps_cap"],
                                     charged=tbook["charged_steps"],
                                     charged_seconds=tbook["charged_seconds"],
                                     events=tbook["events"]),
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
            write(EVIDENCE / "training_ledger.json", tbook)
        print(json.dumps({k: report[k] for k in ("actions", "training_actions",
                                                "evaluation_ledger", "s35_training_ledger",
                                                "training_ledger_preview")},
                         indent=2, ensure_ascii=False))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=["plan", "run", "train"])
    args = parser.parse_args()
    run(args.action != "plan", args.action == "train")
