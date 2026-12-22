"""Summarize S33 detection, downstream revision and post-hoc sensitivity."""

import csv
from collections import Counter, defaultdict
from pathlib import Path
from genesis.evaluation import save
from experiments.s33 import study

ROOT = Path(__file__).resolve().parent
FIELDS = ("known", "correct", "changes", "fixed", "broken")
WINDOWS = (4, 8, 16)
LEVELS = (0.5, 0.6, 0.75, 0.9, 0.95)
DRIFTS = (0.1, 0.2, 0.35, 0.5)


def read(name):
    with (ROOT / name).open(encoding="utf-8") as f:
        return list(csv.DictReader(f))


def summarize():
    frags = read("fragments.csv")
    totals = Counter()
    for r in frags:
        if r["evaluated"] != "1":
            continue
        for f in FIELDS:
            totals[r["case"], r["mode"], r["seed"], f] += int(r[f])
    rows = []
    for case, mode, seed in sorted({k[:3] for k in totals}):
        d = {f: totals[case, mode, seed, f] for f in FIELDS}
        delta = d["fixed"] - d["broken"]
        assert delta == d["correct"] - totals[case, "anchor", seed, "correct"]
        rows.append(dict(case=case, mode=mode, seed=seed, **d, delta=delta))
    save(ROOT / "summary.csv", rows)

    # Match the S32 baselines on the same evaluated fragments.
    ref = Counter()
    with (study.EXP / "s32/fragments.csv").open(encoding="utf-8") as f:
        for r in csv.DictReader(f):
            ref[r["case"], r["mode"], r["seed"]] += int(r["correct"])
    for r in rows:
        if r["mode"] in ("anchor", "id"):
            assert r["correct"] == ref[r["case"], r["mode"], r["seed"]], r
        if r["case"] == "copy" and r["mode"] == "single":
            assert r["correct"] == ref[r["case"], "origin", r["seed"]], r

    det = read("detection.csv")
    groups = defaultdict(list)
    for r in det:
        groups[r["case"], r["detector"]].append(r)
    out = []
    for (case, detector), g in sorted(groups.items()):
        delays = [int(r["first_alarm_delay"]) for r in g if r["first_alarm_delay"] != ""]
        monitored = sum(int(r["monitored"]) for r in g)
        alarms = sum(int(r["alarm_fragments"]) for r in g)
        out.append(
            dict(
                case=case,
                detector=detector,
                books=len(g),
                books_alarmed=len(delays),
                delay_min=min(delays) if delays else "",
                delay_max=max(delays) if delays else "",
                monitored_fragments=monitored,
                alarm_fragments=alarms,
                alarm_rate=round(alarms / monitored, 4),
                pre_switch_alarms=sum(int(r["pre_switch_alarms"]) for r in g),
            )
        )
    save(ROOT / "detection_summary.csv", out)

    # Post-hoc sensitivity: other windows and thresholds, computed from stored counts.
    timeline = read("timeline.csv")
    counts = defaultdict(dict)
    for r in timeline:
        counts[r["book"], r["case"]][int(r["fragment"])] = (
            int(r["agree"]),
            int(r["both"]),
        )
    books = sorted({b for b, _ in counts})
    sens = []
    for w in WINDOWS:
        study.WINDOW = w
        for stat, thrs in (("level", LEVELS), ("drift", DRIFTS)):
            for thr in thrs:
                for case in study.CASES:
                    alarmed, delays, fa, mon, pre = 0, [], 0, 0, 0
                    for b in books:
                        c = [counts[b, case][t] for t in range(study.NFRAG)]
                        flags, _ = study.trace(c, stat, thr)
                        start = study.CUT if stat == "level" else study.REF[1]
                        post = [t for t in range(study.CUT, study.NFRAG) if flags[t]]
                        if post:
                            alarmed += 1
                            delays.append(post[0] - study.CUT)
                        fa += sum(flags[start:])
                        mon += study.NFRAG - start
                        pre += sum(flags[w - 1 : study.CUT]) if stat == "level" else 0
                    sens.append(
                        dict(
                            window=w,
                            detector=study.dname(stat, thr),
                            case=case,
                            books_alarmed=alarmed,
                            delay_min=min(delays) if delays else "",
                            delay_max=max(delays) if delays else "",
                            alarm_rate=round(fa / mon, 4),
                            pre_switch_alarms=pre,
                        )
                    )
    save(ROOT / "sensitivity.csv", sens)


if __name__ == "__main__":
    summarize()
