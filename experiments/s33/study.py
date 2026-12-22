"""S33: detect copied advice from past suggestion agreement, without provenance."""

import csv
from collections import Counter
from pathlib import Path
import torch
from benchmarks.replay import books, EXP, model
from genesis.revision import network, propose, decide
from genesis.evaluation import save
from experiments.s31.study import SEEDS, prepare, feedback
from experiments.s32.study import CUT, predict, scenarios

ROOT = Path(__file__).resolve().parent
NFRAG = 128
WINDOW = 8  # fragments, about 512 positions
MIN_N = 20  # minimum positions where both channels suggest something
TAUS = (0.6, 0.75, 0.9)
PRIMARY_TAU = 0.75
REF = (8, 32)  # reference fragments used only by the drift statistic
GATES = (0.2, 0.35, 0.5)
PRIMARY_GATE = 0.35
CASES = ("clean", "copy", "conflict", "hidden", "switch")


def load():
    torch.set_num_threads(1)
    net = model("ctm")
    docs = dict(books(EXP / "s18"))
    train = [d for k, d in docs.items() if k not in (23950, 25327, 24032)]
    vocab = ["<unk>"] + [c for c, _ in Counter("".join(train)).most_common(1999)]
    ids = {c: i for i, c in enumerate(vocab)}
    return net, docs, ids


def channel_names(case, f):
    return scenarios(f < CUT)[case][:2]


@torch.no_grad()
def extract():
    """Per book and fragment, store votes, targets and base probabilities."""
    net, docs, ids = load()
    data = {}
    for book, doc in [*books(EXP / "s19"), (23950, docs[23950]), (25327, docs[25327])]:
        mem, batch = prepare(doc, ids)
        frags = []
        for b in batch:
            x, y = b[None, :-1], b[1:]
            p = net(x, torch.tensor([1, 2]).repeat(1, 32)).flatten(0, 1).softmax(-1)
            anchor, B, C = [feedback(m, x, p) for m in mem]
            top = p.topk(3, 1).indices
            frags.append(
                dict(
                    p=p,
                    y=y,
                    A=anchor,
                    B=B,
                    C=C,
                    N=torch.zeros_like(p).scatter_(1, top[:, 1:2], 1.0),
                    T=torch.zeros_like(p).scatter_(1, top[:, 2:3], 1.0),
                )
            )
        assert len(frags) == NFRAG
        data[book] = frags
    return data


def pair_counts(frags, case):
    """Agreement counts of the two extra channels, using only their suggestions."""
    out = []
    for f, fr in enumerate(frags):
        u, v = channel_names(case, f)
        a, b = fr[u], fr[v]
        both = (a.sum(1) > 0) & (b.sum(1) > 0)
        same = both & (a.argmax(1) == b.argmax(1))
        out.append((int(same.sum()), int(both.sum())))
    return out


def window_rate(counts, t, w=None):
    w = WINDOW if w is None else w
    lo = max(0, t - w + 1)
    a = sum(c[0] for c in counts[lo : t + 1])
    n = sum(c[1] for c in counts[lo : t + 1])
    return (a / n if n else 0.0), n


def ref_rate(counts):
    a = sum(c[0] for c in counts[REF[0] : REF[1]])
    n = sum(c[1] for c in counts[REF[0] : REF[1]])
    return a / n if n else 0.0


def trace(counts, stat, thr):
    """Online flag per fragment. Only fragments up to t are visible at t."""
    flags, stats = [], []
    ref = ref_rate(counts)
    for t in range(NFRAG):
        rate, n = window_rate(counts, t)
        value = rate if stat == "level" else rate - ref
        ready = t >= WINDOW - 1 and n >= MIN_N and (stat == "level" or t >= REF[1])
        flags.append(bool(ready and value >= thr))
        stats.append((rate, value, n))
    return flags, stats


def detectors():
    return [("level", t) for t in TAUS] + [("drift", g) for g in GATES]


def dname(stat, thr):
    return f"{stat}{thr:g}"


def decide_cached(p, policy, evidence, first, cache, key):
    if key not in cache:
        draft, alt, z = propose(p, sum(evidence))
        candidate = decide(draft, alt, policy(z))
        support = sum(
            (m.gather(1, candidate[:, None]).flatten() > 0).long() for m in evidence
        )
        cache[key] = torch.where(support >= 2, candidate, first)
    return cache[key]


@torch.no_grad()
def run():
    data = extract()
    weights = torch.load(EXP / "s30/reviewers.pt", weights_only=True)
    policies = {}
    for seed in SEEDS:
        policy = network()
        policy.load_state_dict(weights[seed][1])
        policies[seed] = policy.eval()

    det_rows, frag_rows, time_rows = [], [], []
    for book, frags in data.items():
        counts = {c: pair_counts(frags, c) for c in CASES}
        traces = {}
        for case in CASES:
            for stat, thr in detectors():
                flags, stats = trace(counts[case], stat, thr)
                traces[case, stat, thr] = flags
                start = CUT if stat == "level" else REF[1]
                pre = sum(flags[WINDOW - 1 : CUT]) if stat == "level" else 0
                post = [t for t in range(CUT, NFRAG) if flags[t]]
                first = post[0] - CUT if post else ""
                det_rows.append(
                    dict(
                        book=book,
                        case=case,
                        detector=dname(stat, thr),
                        threshold=thr,
                        ref_rate=round(ref_rate(counts[case]), 4),
                        monitored=NFRAG - start,
                        alarm_fragments=sum(flags[start:]),
                        pre_switch_alarms=pre,
                        first_alarm_delay=first,
                        alarm_rate=round(sum(flags[start:]) / (NFRAG - start), 4),
                    )
                )
                for t in range(NFRAG):
                    time_rows.append(
                        dict(
                            book=book,
                            case=case,
                            detector=dname(stat, thr),
                            fragment=t,
                            agree=counts[case][t][0],
                            both=counts[case][t][1],
                            window_rate=round(stats[t][0], 4),
                            value=round(stats[t][1], 4),
                            alarm=int(flags[t]),
                        )
                    )
        for seed, policy in policies.items():
            for f, fr in enumerate(frags):
                p, y = fr["p"], fr["y"]
                first = predict(p, policy, [fr["A"]])
                before = first == y
                known = y != 0
                for case in CASES:
                    u, v = channel_names(case, f)
                    cache = {}
                    outs = {
                        "anchor": first,
                        "id": decide_cached(
                            p, policy, [fr["A"], fr[u], fr[v]], first, cache, "both"
                        ),
                        "single": decide_cached(
                            p, policy, [fr["A"], fr[u]], first, cache, "one"
                        ),
                    }
                    for stat, thr in detectors():
                        flag = traces[case, stat, thr][f]
                        outs[dname(stat, thr)] = outs["single"] if flag else outs["id"]
                    for mode, out in outs.items():
                        hit = out == y
                        frag_rows.append(
                            dict(
                                book=book,
                                fragment=f,
                                seed=seed,
                                case=case,
                                mode=mode,
                                evaluated=int(f >= CUT),
                                known=int(known.sum()),
                                correct=int((known & hit).sum()),
                                changes=int((known & (first != out)).sum()),
                                fixed=int((known & ~before & hit).sum()),
                                broken=int((known & before & ~hit).sum()),
                            )
                        )
        print(book, flush=True)
    save(ROOT / "detection.csv", det_rows)
    save(ROOT / "timeline.csv", time_rows)
    save(ROOT / "fragments.csv", frag_rows)


if __name__ == "__main__":
    run()
