"""Train a character CTM (Sakana AI Continuous Thought Machine cell) with one step per character.

Recipe follows S22/S28 single-step training: non-overlapping windows of 64 targets
within each book, windows shuffled once, batch 80, AdamW lr 0.001 (defaults otherwise),
gradient clipping 1, one full pass over the data, final weights kept. Vocabulary is the
S18 training-pool vocabulary (1,999 characters plus <unk>), as for all earlier CTMs.

Usage: python -m experiments.s35.train --width 1275 --data big [--seed 42] [--threads 8] [--resume]
"""

import argparse
import csv
import hashlib
import json
import random
import resource
import signal
import time

import torch
from torch.nn import functional as F

from genesis.models import CTM
from genesis.training import checkpoint

from .common import BATCH, LOCAL, PARAMS, SEED, big_corpus, old_pool, vocab_old

STOP = False


def _stop(signum, frame):
    global STOP
    STOP = True


def stream(docs, vocab, shuffle_seed):
    ids = {c: i for i, c in enumerate(vocab)}
    blocks = [
        (k, i, min(64, len(doc) - 1 - i))
        for k, doc in docs.items()
        for i in range(0, len(doc) - 1, 64)
    ]
    random.Random(shuffle_seed).shuffle(blocks)
    h = hashlib.sha256()
    data = torch.full((len(blocks), 65), -100, dtype=torch.long)
    for j, (k, i, n) in enumerate(blocks):
        h.update(f"{k},{i},{n}\n".encode())
        data[j, : n + 1] = torch.tensor([ids.get(c, 0) for c in docs[k][i : i + n + 1]])
    targets = int((data[:, 1:] != -100).sum())
    assert targets == sum(len(d) - 1 for d in docs.values())
    return data, h.hexdigest(), targets


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--width", type=int, required=True)
    ap.add_argument("--data", choices=["big", "old"], default="big")
    ap.add_argument("--seed", type=int, default=SEED)
    ap.add_argument("--threads", type=int, default=8)
    ap.add_argument("--resume", action="store_true")
    ap.add_argument("--max-steps", type=int, default=None, help="stop after this many steps")
    ap.add_argument("--tag", default=None)
    args = ap.parse_args()
    tag = args.tag or f"ctm{args.width}-{args.data}-{args.seed}"
    shuffle_seed = 42000 + args.seed
    signal.signal(signal.SIGTERM, _stop)
    signal.signal(signal.SIGINT, _stop)

    LOCAL.mkdir(exist_ok=True)
    torch.set_num_threads(args.threads)
    torch.manual_seed(args.seed)
    docs = big_corpus() if args.data == "big" else old_pool()
    vocab = vocab_old()
    data, digest, targets = stream(docs, vocab, shuffle_seed)
    batches = data.split(BATCH)
    m = CTM(width=args.width)
    params = sum(p.numel() for p in m.parameters())
    assert params == PARAMS[args.width], params
    opt = torch.optim.AdamW(m.parameters(), lr=0.001)
    path = LOCAL / f"{tag}.ckpt.pt"
    trace, prior, inv = [], 0.0, 0
    if path.exists():
        if not args.resume:
            raise FileExistsError(f"{path} exists; pass --resume")
        state = torch.load(path, weights_only=True)
        assert state["digest"] == digest and state["vocab"] == vocab and state["seed"] == args.seed
        assert state["width"] == args.width
        m.load_state_dict(state["model"])
        opt.load_state_dict(state["optimizer"])
        torch.set_rng_state(state["rng"])
        trace, prior, inv = state["trace"], state["seconds_before"], state.get("invocations", 1)
        if trace:
            prior += trace[-1]["seconds"]
        print("resumed at step", len(trace), flush=True)
    inv += 1
    signature = dict(tag=tag, model="ctm", width=args.width, seed=args.seed,
                     shuffle_seed=shuffle_seed, data=args.data, books=len(docs),
                     chars=sum(map(len, docs.values())), targets=targets, blocks=len(data),
                     steps=len(batches), digest=digest, params=params, threads=args.threads,
                     invocations=inv, vocab_sha256=hashlib.sha256(
                         json.dumps(vocab, ensure_ascii=False).encode()).hexdigest())
    print(json.dumps(signature), flush=True)
    limit = len(batches) if args.max_steps is None else min(args.max_steps, len(batches))
    start = time.perf_counter()
    base = trace[-1]["seconds"] if trace else 0.0

    def save_ckpt():
        checkpoint(path, dict(model=m.state_dict(), optimizer=opt.state_dict(),
                              rng=torch.get_rng_state(), digest=digest, vocab=vocab,
                              seed=args.seed, width=args.width, trace=trace,
                              seconds_before=prior, invocations=inv))

    finished = False
    try:
        for step, b in enumerate(batches, 1):
            if step <= len(trace):
                continue
            if step > limit:
                break
            opt.zero_grad(set_to_none=True)
            loss = F.cross_entropy(m(b[:, :-1].clamp_min(0)).flatten(0, 1), b[:, 1:].flatten())
            loss.backward()
            torch.nn.utils.clip_grad_norm_(m.parameters(), 1, error_if_nonfinite=True)
            opt.step()
            trace.append(dict(step=step, targets=int((b[:, 1:] != -100).sum()), loss=loss.item(),
                              seconds=round(base + time.perf_counter() - start, 3),
                              peak_kib=resource.getrusage(0).ru_maxrss))
            if step % 100 == 0 or step == 1 or step == len(batches):
                print(tag, trace[-1], flush=True)
            if step % 200 == 0:
                save_ckpt()
            if STOP:
                print("stop requested at step", step, flush=True)
                break
        finished = len(trace) == len(batches)
    finally:
        if trace and not finished:
            save_ckpt()
        progress = dict(signature, steps_done=len(trace),
                        targets_seen=sum(t["targets"] for t in trace),
                        train_seconds=round(prior + (trace[-1]["seconds"] if trace else 0), 3),
                        finished=finished)
        (LOCAL / f"{tag}.progress.json").write_text(json.dumps(progress, indent=2) + "\n")
    if not finished:
        print("not finished", json.dumps(progress), flush=True)
        return
    final = LOCAL / f"{tag}.pt"
    torch.save(m.state_dict(), final)
    with (LOCAL / f"train-{tag}.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(trace[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(trace)
    signature.update(steps_done=len(trace), targets_seen=sum(t["targets"] for t in trace),
                     train_seconds=round(prior + trace[-1]["seconds"], 3),
                     final_loss=trace[-1]["loss"],
                     weights_sha256=hashlib.sha256(final.read_bytes()).hexdigest(),
                     peak_kib=max(t["peak_kib"] for t in trace))
    (LOCAL / f"{tag}.json").write_text(json.dumps(signature, indent=2) + "\n")
    print("done", json.dumps(signature), flush=True)


if __name__ == "__main__":
    main()
