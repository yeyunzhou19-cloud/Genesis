"""Persistent, step-budgeted CPU search with a rebuildable evidence index."""
import argparse
from collections import Counter
from dataclasses import asdict
import fcntl
import json
import math
from pathlib import Path
import tomllib

from lab.run import digest, write
from lab.search import grid

ROOT = Path("runs/genesis-memory")
EVIDENCE = Path(__file__).parent/"evidence"


def read(path):
    return json.loads(path.read_text())


def identity(meta, cfg, seed):
    code = {k:v for k,v in meta["code"].items()
            if k in {"genesis/__init__.py","genesis/training.py","genesis/models.py","genesis/evaluation.py"} or (cfg["model"] == "ctm" and k.startswith("cells/"))}
    spec = dict(corpus=meta["corpus"], torch=meta["torch"], code=code, cfg=cfg, seed=seed)
    return digest(json.dumps(spec, sort_keys=True, allow_nan=False).encode()), spec


def record(index, key, spec, source, loss, metric="final"):
    if not math.isfinite(loss):
        raise ValueError("Nonfinite history")
    item = index.setdefault(key,dict(spec=spec,observations=[]))
    item["observations"].append(dict(source=source,metric=metric,loss=loss))


def history(root=ROOT, evidence=EVIDENCE):
    from genesis.training import Config
    index = {}
    if evidence:
        m = read(evidence/"manifest.json")
        m["corpus"] = m["data_sha256"][0]
        for row in read(evidence/"report.json")["runs"]:
            cfg = Config(model=row["model"],width=row["width"],**m["plan"]["train"])
            k,s = identity(m,asdict(cfg),row["seed"])
            record(index,k,s,"v1",row["validation"],"best")
        for name in ("search/search","v3/race","v3/control"):
            data = read(evidence/(name+".json"))
            meta = data["manifest"]
            plan = meta["plan"]
            jobs = grid(plan)
            def add(job,seed,value,metric="final"):
                model,width,lr = job
                cfg = Config(model=model,width=width,lr=lr,**plan["train"])
                k,s = identity(meta,asdict(cfg),seed)
                record(index,k,s,name,value,metric)
            if "runs" in data:
                for r in data["runs"]:
                    add((r["model"],r["width"],r["lr"]),r["seed"],r["validation"])
            elif "curves" in data:
                for job,curve in zip(jobs,data["curves"],strict=True):
                    for seed,value in zip(plan["seeds"],curve[-1],strict=True):
                        add(job,seed,value)
            else:
                for stage in data["stages"]:
                    metric = "final" if stage["step"] == plan["train"]["steps"] else "gate"
                    for row in stage["rows"]:
                        for seed,value in zip(plan["seeds"],row["losses"],strict=True):
                            add(jobs[row["job"]],seed,value,metric)
    for path in root.glob("*/result.json"):
        row = read(path)
        spec = row["spec"]
        key,_ = identity(spec,spec["cfg"],spec["seed"])
        if key != path.parent.name or digest((path.parent/str(spec["seed"])/"last.pt").read_bytes()) != row["sha"]:
            raise ValueError("Changed v4 record or checkpoint")
        record(index,key,spec,"v4",row["loss"])
    return index


def cached(item):
    values = [o["loss"] for o in item.get("observations",[]) if o["metric"]=="final"]
    if values and max(values)-min(values)>1e-6:
        raise ValueError("Conflicting historical losses")
    return values[0] if values else None


def manage(plan, text, cap, execute=False, root=ROOT, evidence=EVIDENCE):
    import torch
    from genesis import training
    from lab.diagnose import diagnose
    if type(cap) is not int or cap < 0:
        raise ValueError("Invalid cumulative step cap")
    jobs = grid(plan)
    torch.set_num_threads(1)
    files = list(Path(training.__file__).parent.glob("*.py"))
    if "ctm" in plan["models"]:
        import models.cells.ctm as cell
        files.extend(Path(cell.__file__).parent.glob("*.py"))
    meta = dict(torch=str(torch.__version__),corpus=digest(text.encode()),
                code={p.parent.name+"/"+p.name:digest(p.read_bytes()) for p in files})
    root.mkdir(parents=True,exist_ok=True)
    with (root/"lock").open("a") as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        index = history(root,evidence)
        path = root/"ledger.json"
        if not path.exists() and any(root.glob("*/")):
            raise ValueError("Missing ledger")
        ledger = read(path) if path.exists() else dict(charged=0,events=[])
        if ledger["charged"] != sum(e["steps"] for e in ledger["events"]):
            raise ValueError("Ledger mismatch")
        before = ledger["charged"]
        rows, actions = [], []
        projected = before
        for model,width,lr in jobs:
            cfg = training.Config(model=model,width=width,lr=lr,**plan["train"])
            if type(cfg.steps) is not int:
                raise ValueError("Integer steps required")
            for seed in plan["seeds"]:
                key,spec = identity(meta,asdict(cfg),seed)
                folder = root/key
                last = folder/str(seed)/"last.pt"
                loss = cached(index.get(key,{}))
                action = "reuse"
                if loss is None:
                    start = 0
                    if last.exists():
                        state = torch.load(last,map_location="cpu",weights_only=True)
                        start = state["step"]
                        if state["signature"] != (asdict(cfg),seed,meta["corpus"]) or not 0<=start<=cfg.steps:
                            raise ValueError("Checkpoint mismatch")
                    cost = cfg.steps-start
                    action = "resume" if last.exists() else "new"
                    if projected+cost > cap and cost:
                        action = "defer"
                    else:
                        projected += cost
                        if execute:
                            event = dict(key=key,steps=cost,action=action,status="reserved")
                            ledger["events"].append(event)
                            ledger["charged"] += cost
                            write(path,ledger)
                            try:
                                training.train(text,cfg,seed,folder,resume=last.exists())
                                state = torch.load(last,map_location="cpu",weights_only=True)
                                loss = state["history"][-1]["validation"]
                                if state["step"] != cfg.steps or not math.isfinite(loss):
                                    raise ValueError("Invalid final checkpoint")
                                write(folder/"result.json",dict(spec=spec,loss=loss,sha=digest(last.read_bytes())))
                                event["status"]="done"
                            except BaseException as exc:
                                event.update(status="interrupted",diagnosis=diagnose(exc))
                                raise
                            finally:
                                write(path,ledger)
                actions.append(dict(key=key,action=action,seed=seed,model=model,width=width,lr=lr,loss=loss))
                if loss is not None:
                    rows.append(dict(model=model,width=width,lr=lr,seed=seed,validation=loss))
        # Keep ranking independent of the machine and parameter-count metadata.
        import statistics
        ranking = []
        for model,width,lr in jobs:
            scores = [r["validation"] for r in rows if (r["model"],r["width"],r["lr"])==(model,width,lr)]
            if len(scores)==len(plan["seeds"]):
                ranking.append(dict(model=model,width=width,lr=lr,
                                    score=statistics.mean(scores)+statistics.stdev(scores)))
        ranking.sort(key=lambda r:r["score"])
        return dict(cap=cap,before=before,charged=ledger["charged"],projected=projected,
                    counts=dict(Counter(a["action"] for a in actions)),actions=actions,
                    winner=ranking[0] if len(ranking)==len(jobs) else None,ranking=ranking)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    subs = parser.add_subparsers(dest="command",required=True)
    q = subs.add_parser("query")
    q.add_argument("--model",choices=["ctm","gru"])
    q.add_argument("--seed",type=int)
    for name in ("plan","run"):
        p = subs.add_parser(name)
        p.add_argument("config",type=Path)
        p.add_argument("corpus",type=Path)
        p.add_argument("--cap",type=int,required=True)
    args = parser.parse_args()
    if args.command=="query":
        result = {k:v for k,v in history().items()
                  if (args.model is None or v["spec"]["cfg"]["model"]==args.model)
                  and (args.seed is None or v["spec"]["seed"]==args.seed)}
    else:
        result = manage(tomllib.loads(args.config.read_text()),args.corpus.read_text(encoding="utf8"),
                        args.cap,args.command=="run")
    print(json.dumps(result,indent=2,ensure_ascii=False))
