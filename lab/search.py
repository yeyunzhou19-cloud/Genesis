"""Bounded CPU grid search. No holdout or OOD inputs."""
import argparse
import csv
import fcntl
import itertools
import json
import math
from pathlib import Path
import statistics
import time
import tomllib

from lab.run import digest, write


def grid(plan):
    keys = ("models", "widths", "rates", "seeds")
    for key in keys:
        if not plan[key] or len(set(plan[key])) != len(plan[key]):
            raise ValueError(key)
    if any(type(x) is not int or x < 1 for x in plan["widths"]):
        raise ValueError("widths")
    if any(type(x) is not int or not 0 <= x < 2**32 for x in plan["seeds"]):
        raise ValueError("seeds")
    if len(plan["seeds"]) < 2 or any(not (math.isfinite(x) and x > 0) for x in plan["rates"]):
        raise ValueError("Need positive rates and two or more seeds")
    if not set(plan["models"]) <= {"gru", "ctm"}:
        raise ValueError("models")
    if math.prod(len(plan[k]) for k in keys) > plan["max_jobs"]:
        raise ValueError("Job budget exceeded")
    if plan["train"].get("device", "cpu") != "cpu" or plan["train"].get("patience", 0):
        raise ValueError("Use CPU with fixed steps")
    return list(itertools.product(*(plan[k] for k in keys[:3])))


def rank(rows, plan):
    ranked = []
    for model, width, lr in grid(plan):
        group = [r for r in rows if (r["model"], r["width"], r["lr"]) == (model, width, lr)]
        if sorted(r["seed"] for r in group) != sorted(plan["seeds"]):
            continue
        scores = [r["validation"] for r in group]
        if not all(math.isfinite(x) for x in scores):
            continue
        avg, sd = statistics.mean(scores), statistics.stdev(scores)
        ranked.append(dict(model=model, width=width, lr=lr, mean=avg, sd=sd,
                           score=avg+sd, params=group[0]["params"],
                           seconds=sum(r["seconds"] for r in group)))
    return sorted(ranked, key=lambda r: (r["score"], r["params"], r["model"], r["lr"]))


def run(path, corpus, dry=False):
    import torch
    from genesis import training
    torch.set_num_threads(1)
    plan = tomllib.loads(path.read_text())
    jobs = grid(plan)
    text = corpus.read_text(encoding="utf8")
    files = [Path(__file__), Path(__file__).with_name("run.py"),
             *Path(training.__file__).parent.glob("*.py")]
    if "ctm" in plan["models"]:
        import models.cells.ctm as cell
        files.extend(Path(cell.__file__).parent.glob("*.py"))
    manifest = dict(plan=plan, corpus=digest(text.encode()), torch=str(torch.__version__),
                    code={p.parent.name+"/"+p.name:digest(p.read_bytes()) for p in files})
    root = Path("runs/genesis-search") / digest(json.dumps(manifest, sort_keys=True).encode())[:20]
    count = len(jobs)*len(plan["seeds"])
    print(root, count, "jobs", flush=True)
    if dry:
        return
    root.mkdir(parents=True, exist_ok=True)
    with (root/"lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        write(root/"manifest.json", manifest)
        rows = []
        for i, (model, width, lr) in enumerate(jobs):
            cfg = training.Config(model=model, width=width, lr=lr, **plan["train"])
            base = root/str(i)
            for seed in plan["seeds"]:
                out = base/str(seed)
                result = out/"result.json"
                if not result.exists():
                    t = time.monotonic()
                    net = training.train(text, cfg, seed, base, resume=(out/"last.pt").exists())
                    with (out/"metrics.csv").open() as f:
                        final = list(csv.DictReader(f))[-1]
                    loss = float(final["validation"])
                    if int(final["step"]) != cfg.steps or not math.isfinite(loss):
                        raise ValueError("Missing or invalid final validation")
                    write(result, dict(model=model, width=width, lr=lr, seed=seed,
                          params=sum(p.numel() for p in net.parameters()), validation=loss,
                          seconds=time.monotonic()-t, checkpoint=digest((out/"last.pt").read_bytes())))
                row = json.loads(result.read_text())
                if row["checkpoint"] != digest((out/"last.pt").read_bytes()):
                    raise ValueError("Changed checkpoint")
                rows.append(row)
                ranking = rank(rows, plan)
                complete = len(ranking) == len(jobs)
                write(root/"search.json", dict(manifest=manifest, planned=count, runs=rows,
                      ranking=ranking, winner=ranking[0] if complete else None))
                if complete:
                    best = ranking[0]
                    fields = dict(models=[best["model"]], widths=[best["width"]], seeds=plan["seeds"])
                    lines = [f"{k} = {json.dumps(v)}" for k,v in fields.items()]
                    lines.append("[train]")
                    lines.extend(f"{k} = {json.dumps(v)}" for k,v in dict(plan["train"], lr=best["lr"]).items())
                    (root/"candidate.toml").write_text("\n".join(lines)+"\n")
    return root


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("config", type=Path)
    parser.add_argument("corpus", type=Path)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    run(args.config, args.corpus, args.dry_run)
