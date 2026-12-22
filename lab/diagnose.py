"""Paired learning-rate races with one validation gate and replay auditing."""
import argparse
import csv
import fcntl
import json
import math
from pathlib import Path
import statistics
import tomllib

from lab.run import digest, write
from lab.search import grid


def score(values):
    if not all(map(math.isfinite, values)):
        raise FloatingPointError("nonfinite validation")
    return statistics.mean(values) + statistics.stdev(values)


def select(jobs, scores):
    keep = set()
    for family in {job[:2] for job in jobs}:
        group = [i for i,j in enumerate(jobs) if j[:2] == family]
        if any(i not in scores for i in group):
            keep.update(group)
            continue
        cutoff = sorted(scores[i] for i in group)[min(1,len(group)-1)]
        keep.update(i for i in group if scores[i] <= cutoff)
    return sorted(keep)


def at(folder, step):
    with (folder/"metrics.csv").open() as f:
        matches = [r for r in csv.DictReader(f) if int(r["step"]) == step]
    if len(matches) != 1:
        raise ValueError("missing or duplicate validation")
    r = matches[0]
    if not all(math.isfinite(float(r[k])) for k in ("loss","validation","accuracy")):
        raise FloatingPointError("nonfinite metric")
    return float(r["validation"])


def diagnose(exc):
    msg = str(exc).lower()
    if isinstance(exc, FloatingPointError) or "non-finite" in msg or "nonfinite" in msg:
        return "numerical", "检查梯度与数据，降低学习率后单独复测"
    if isinstance(exc, MemoryError) or "out of memory" in msg:
        return "memory", "缩小批量，并重新建立同预算对照"
    if isinstance(exc, OSError):
        return "storage", "检查文件、磁盘空间及访问权限"
    if "checkpoint" in msg or "signature" in msg:
        return "checkpoint", "核验检查点与配置指纹，保留故障副本"
    return "unknown", "检查异常堆栈，单独复现失败种子"


def replay(root):
    manifest = json.loads((root/"manifest.json").read_text())
    plan = manifest["plan"]
    jobs = grid(plan)
    steps = plan["train"]
    result = {"manifest":manifest, "curves":[]}
    for i, job in enumerate(jobs):
        result["curves"].append([[at(root/str(i)/str(s), step) for s in plan["seeds"]]
                                 for step in (steps["interval"],steps["steps"])])
    return audit(result)


def audit(data):
    jobs = grid(data["manifest"]["plan"])
    scores = [{i:score(c[t]) for i,c in enumerate(data["curves"])} for t in (0,1)]
    kept = select(jobs, scores[0])
    missed = []
    for pair in sorted(set(j[:2] for j in jobs)):
        group = [i for i,j in enumerate(jobs) if j[:2] == pair]
        if min(scores[1][i] for i in group if i in kept) > min(scores[1][i] for i in group):
            missed.append(pair)
    return dict(data, kept=kept, missed=missed)


def run(path, corpus):
    import torch
    from genesis import training
    torch.set_num_threads(1)
    plan = tomllib.loads(path.read_text())
    jobs = grid(plan)
    seeds = plan["seeds"]
    gate, end = (plan["train"][k] for k in ("interval","steps"))
    if not 0 < gate < end:
        raise ValueError("gate must precede final step")
    text = corpus.read_text(encoding="utf8")
    files = [*Path(__file__).parent.glob("*.py"), *Path(training.__file__).parent.glob("*.py")]
    if "ctm" in plan["models"]:
        import models.cells.ctm as cell
        files.extend(Path(cell.__file__).parent.glob("*.py"))
    meta = dict(plan=plan, torch=str(torch.__version__), corpus=digest(text.encode()),
                code={p.parent.name+"/"+p.name:digest(p.read_bytes()) for p in files})
    root = Path("runs/genesis-race")/digest(json.dumps(meta,sort_keys=True).encode())[:20]
    root.mkdir(parents=True,exist_ok=True)
    print(root,flush=True)
    with (root/"lock").open("a") as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        report = dict(manifest=meta, failures=[], stages=[], suggestions=[])
        target = root/"race.json"
        kept = list(range(len(jobs)))
        for step in (gate,end):
            scores = {}
            rows = []
            for i in kept:
                model,width,lr = jobs[i]
                cfg = training.Config(model=model,width=width,lr=lr,**plan["train"])
                losses = []
                for seed in seeds:
                    folder = root/str(i)/str(seed)
                    try:
                        last = folder/"last.pt"
                        if not last.exists() or torch.load(last,weights_only=True)["step"] < step:
                            training.train(text,cfg,seed,folder.parent,resume=last.exists(),stop_at=step)
                        losses.append(at(folder,step))
                    except Exception as exc:
                        kind, advice = diagnose(exc)
                        report["failures"].append(dict(job=i,seed=seed,step=step,kind=kind,
                                                       error=type(exc).__name__,advice=advice))
                        write(target,report)
                        raise
                scores[i] = score(losses)
                rows.append(dict(job=i,model=model,width=width,lr=lr,losses=losses,
                                 score=scores[i],sd=statistics.stdev(losses)))
            report["stages"].append(dict(step=step,rows=rows))
            if step == gate:
                kept = select(jobs,scores)
                report["pruned"] = sorted(set(range(len(jobs)))-set(kept))
                write(target,report)
        ranked = sorted(rows,key=lambda r:r["score"])
        report["winner"] = ranked[0]
        report["budget_steps"] = end*len(jobs)*len(seeds)
        report["saved_steps"] = (end-gate)*len(report["pruned"])*len(seeds)
        for model in plan["models"]:
            best = next(r for r in ranked if r["model"] == model)
            advice = []
            if best["lr"] in (min(plan["rates"]),max(plan["rates"])):
                advice.append("学习率位于边界，补测相邻值并监测梯度")
            if best["width"] == max(plan["widths"]):
                advice.append("宽度达到上限，增加等参数量对照")
            if best["sd"] > .05*best["score"]:
                advice.append("种子波动超过得分的 5%，增加独立种子")
            advice.append("延长训练，保留全程对照检查早停误判")
            report["suggestions"].append(dict(model=model,job=best["job"],advice=advice))
        write(target,report)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--replay",type=Path)
    p.add_argument("--plan",type=Path,default=Path("lab/search.toml"))
    p.add_argument("--train",type=Path)
    args = p.parse_args()
    if args.replay:
        print(json.dumps(replay(args.replay),indent=2))
    elif args.train:
        run(args.plan,args.train)
    else:
        p.error("pass --replay or --train")
