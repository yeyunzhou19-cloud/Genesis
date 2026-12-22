"""Genesis CPU experiment manager. Run from the repository root."""
import argparse
import csv
import fcntl
import hashlib
import json
import math
from pathlib import Path
import statistics
import time
import tomllib


def digest(data):
    return hashlib.sha256(data).hexdigest()


def write(path, obj):
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(obj, indent=2, sort_keys=True, allow_nan=False) + "\n")
    tmp.replace(path)


def inspect(root):
    for path in sorted(root.rglob("metrics.csv")):
        try:
            with path.open() as stream:
                rows = list(csv.DictReader(stream))
            row = rows[-1]
            values = [float(row[k]) for k in ("loss", "validation", "accuracy")]
            if not all(map(math.isfinite, values)):
                raise ValueError
            print(path, int(row["step"]), *values)
        except (OSError, csv.Error, IndexError, ValueError, KeyError, TypeError):
            print(path, "incomplete or invalid")


def evaluate(model, vocab, text, length, ticks):
    import torch
    ids = {c: i+1 for i, c in enumerate(vocab)}
    data = torch.tensor([ids.get(c, 0) for c in text])
    windows = data.unfold(0, length+1, length)
    correct = known = total = 0
    loss = 0.
    model.eval()
    with torch.inference_mode():
        for block in windows.split(16):
            x, y = block[:, :-1], block[:, 1:]
            logits = model(x, torch.full_like(x, ticks))
            mask = y != 0
            known += int(mask.sum())
            total += y.numel()
            correct += int(((logits.argmax(-1) == y) & mask).sum())
            loss += torch.nn.functional.cross_entropy(
                logits.transpose(1, 2), y, ignore_index=0, reduction="sum").item()
    if not known:
        raise ValueError("No known targets in holdout")
    return dict(n=known, coverage=known/total, accuracy=correct/known, nll=loss/known)


def summarize(rows):
    groups = {}
    for row in rows:
        groups.setdefault((row["model"], row["width"]), []).append(row)
    report = []
    for (name, width), group in sorted(groups.items()):
        result = dict(model=name, width=width, seeds=len(group), params=group[0]["params"])
        for key in ("seconds", "estimated_cost", "id1", "id2", "ood1", "ood2",
                    "id_delta", "ood_delta", "validation"):
            values = [r[key] for r in group]
            result[key] = statistics.mean(values)
            result[key+"_sd"] = statistics.stdev(values) if len(values)>1 else None
        report.append(result)
    return report


def execute(args):
    import torch
    from genesis import training
    torch.set_num_threads(1)
    plan = tomllib.loads(args.plan.read_text())
    texts = [p.read_text(encoding="utf8") for p in (args.corpus, args.holdout, args.ood)]
    hashes = list(map(lambda x: digest(x.encode()), texts))
    if len(set(hashes)) != 3 or any(t in texts[0] for t in texts[1:]):
        raise ValueError("Use separate training, holdout and shifted corpora")
    for key in ("models", "widths", "seeds"):
        if not plan[key] or len(set(plan[key])) != len(plan[key]):
            raise ValueError(key)
    if plan.get("hourly", 0) < 0 or plan["train"].get("device","cpu") != "cpu":
        raise ValueError("CPU only, nonnegative hourly rate")
    jobs = [(training.Config(model=m, width=w, **plan["train"]), s)
            for m in plan["models"] for w in plan["widths"] for s in plan["seeds"]]
    if min(map(len, texts[1:])) <= jobs[0][0].length:
        raise ValueError("Short holdout")
    files = [Path(__file__), *Path(training.__file__).parent.glob("*.py")]
    if "ctm" in plan["models"]:
        import models.cells.ctm as cell
        files.extend(Path(cell.__file__).parent.glob("*.py"))
    manifest = dict(plan=plan, data_sha256=hashes, torch=str(torch.__version__),
                    code={p.parent.name+"/"+p.name:digest(p.read_bytes()) for p in files})
    key = digest(json.dumps(manifest, sort_keys=True).encode())[:20]
    root = Path("runs/genesis-lab") / key
    print(root, flush=True)
    if args.action == "plan":
        print(len(jobs), "jobs")
        return
    root.mkdir(parents=True, exist_ok=True)
    with (root/"lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        write(root/"manifest.json", manifest)
        rows = []
        for cfg, seed in jobs:
            base = root / f"{cfg.model}-{cfg.width}"
            out = base / str(seed)
            out.mkdir(parents=True, exist_ok=True)
            result = out/"result.json"
            if not result.exists():
                clock = out/"elapsed.json"
                elapsed = json.loads(clock.read_text()) if clock.exists() else 0
                start = time.monotonic()
                write(out/"status.json", {"state":"running"})
                try:
                    model = training.train(texts[0], cfg, seed, base,
                                           resume=(out/"last.pt").exists())
                    best = torch.load(out/"best.pt", map_location="cpu", weights_only=True)
                    model.load_state_dict(best["model"])
                    with (out/"metrics.csv").open() as stream:
                        history = list(csv.DictReader(stream))
                    row = dict(model=cfg.model, width=cfg.width, seed=seed,
                               params=sum(p.numel() for p in model.parameters()),
                               step=int(history[-1]["step"]), best_step=best["step"],
                               validation=min(float(r["validation"]) for r in history),
                               checkpoint_sha256=digest((out/"best.pt").read_bytes()))
                    for label, text in zip(("id", "ood"), texts[1:]):
                        for ticks in (1, 2):
                            k = label+str(ticks)
                            metrics = evaluate(model, best["vocab"], text, cfg.length, ticks)
                            row[k] = metrics["accuracy"]
                            row[k+"_metrics"] = metrics
                        row[label+"_delta"] = row[label+"2"] - row[label+"1"]
                    row["seconds"] = elapsed + time.monotonic()-start
                    row["estimated_cost"] = row["seconds"]*plan.get("hourly",0)/3600
                    write(result, row)
                except BaseException as error:
                    write(clock, elapsed + time.monotonic()-start)
                    write(out/"status.json", dict(state="interrupted", error=type(error).__name__))
                    raise
            row = json.loads(result.read_text())
            if digest((out/"best.pt").read_bytes()) != row["checkpoint_sha256"]:
                raise ValueError("Changed checkpoint")
            write(out/"status.json", {"state":"complete"})
            rows.append(row)
            write(root/"report.json", dict(completed=len(rows), planned=len(jobs),
                  total_seconds=sum(r["seconds"] for r in rows),
                  total_estimated_cost=sum(r["estimated_cost"] for r in rows),
                  groups=summarize(rows), runs=rows))
            print(base.name, seed, row["ood_delta"], flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest="action", required=True)
    sub.add_parser("inspect").add_argument("root", type=Path)
    for action in ("run", "plan"):
        command = sub.add_parser(action)
        for field in ("plan", "corpus", "holdout", "ood"):
            command.add_argument(field, type=Path)
    args = parser.parse_args()
    if args.action == "inspect":
        inspect(args.root)
    else:
        execute(args)
