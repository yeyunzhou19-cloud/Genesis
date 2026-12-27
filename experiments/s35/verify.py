"""Check S35 outputs against archived CTM results, S34 references and internal consistency."""

import csv
import hashlib
import json

from .common import ARCHIVED, CORPUS_SHA, CORPUS_TXT, EXP, NEW_TEST, OLD_TEST, ROOT, read_csv

TOL = 0.00000051


def archived(path):
    with path.open(encoding="utf-8") as f:
        return list(csv.DictReader(f))


def verify():
    summary = read_csv("summary.csv")
    rows = read_csv("existing.csv") + read_csv("trained.csv")
    index = {(r["model"], r["split"], r["book"]): r for r in summary}

    def old(model, key):
        return float(index[(model, "old", "pooled")][key])

    # Old books reproduce archived one-step CTM results.
    s22 = {(r["kind"], r["arm"]): r for r in archived(EXP / "s22/pooled.csv")}
    assert abs(old("s20_once_full", "known_han_top1") - float(s22[("ctm", "single")]["han_pct"])) < TOL
    # S22 stores BPC rounded to 6 decimals; summary stores 6 decimals too, so allow 1e-6.
    assert abs(old("s20_once_full", "bpc") - float(s22[("ctm", "single")]["bpc"])) < 1.5e-6
    assert abs(old("s22_two_step_full", "known_han_top1") - float(s22[("ctm", "shorten")]["han_pct"])) < TOL
    for src, model in (("s23", "s23_mixed_full"), ("s24", "s24_mixed_full")):
        p = [r for r in archived(EXP / f"{src}/pooled.csv")
             if r["kind"] == "ctm" and int(r["targets"]) == 6439616 and r["mode"] == "one"
             and r.get("source", src) == src][0]
        assert abs(old(model, "known_han_top1") - float(p["han_pct"])) < TOL, model
        assert abs(old(model, "bpc") - float(p["bpc"])) < TOL, model
    s20 = [r for r in archived(EXP / "s20/fragments.csv")
           if r.get("kind", "ctm") == "ctm"]
    # S20 early checkpoint (20,000 windows, full traversal, CTM).
    early = [r for r in s20 if r["blocks"] == "20000" and r["mode"] == "once"] \
        if s20 and "blocks" in s20[0] else []
    if early:
        h = sum(int(r["han"]) for r in early)
        k = sum(int(r["hits"]) for r in early)
        assert abs(old("s20_once_early", "known_han_top1") - 100 * k / h) < TOL

    # S34 references are copied unchanged.
    s34 = {(r["model"], r["split"], r["book"]): r for r in archived(EXP / "s34/summary.csv")}
    for key, r in s34.items():
        for m in ("known_han_top1", "known_top1", "bpc", "all_han_top1"):
            assert abs(float(r[m]) - float(index[key][m])) < TOL, (key, m)

    # Fragment rows add up to the summary rows; all models share known positions.
    for r in summary:
        if r["model"] in ("s28_gru10m", "count5"):
            continue
        if r["book"] == "pooled":
            g = [x for x in rows if x["model"] == r["model"] and x["split"] == r["split"]]
        else:
            g = [x for x in rows if x["model"] == r["model"] and x["book"] == r["book"]]
        assert len(g) == int(r["fragments"]), (r["model"], r["book"])
        tot = {k: sum(float(x[k]) for x in g) for k in
               ("targets", "known", "correct", "han", "hits", "bits", "unknown", "han_all")}
        assert abs(100 * tot["hits"] / tot["han"] - float(r["known_han_top1"])) < TOL
        assert abs(100 * tot["correct"] / tot["known"] - float(r["known_top1"])) < TOL
        assert abs(tot["bits"] / tot["known"] - float(r["bpc"])) < 1e-5
        assert tot["known"] + tot["unknown"] == tot["targets"]
        ref = index[("s28_gru10m", r["split"], r["book"])]
        for k in ("targets", "known", "han", "unknown", "han_all"):
            assert int(tot[k]) == int(ref[k]), (r["model"], r["book"], k)

    assert hashlib.sha256(CORPUS_TXT.read_bytes()).hexdigest() == CORPUS_SHA

    # Archived S35 weights reassemble to the recorded hash.
    parts = sorted((ROOT / "weights").glob("ctm1275-big-42.pt.*"))
    if parts:
        digest = hashlib.sha256(b"".join(q.read_bytes() for q in parts)).hexdigest()
        assert f"{digest}  ctm1275-big-42.pt" in (ROOT / "weights.sha256").read_text().splitlines()
        meta = json.loads((ROOT / "train-ctm1275-big-42.json").read_text())
        assert meta["weights_sha256"] == digest and meta["steps_done"] == 8819
        trace = archived(ROOT / "train-ctm1275-big-42.csv")
        assert len(trace) == 8819 and sum(int(t["targets"]) for t in trace) == 45_141_834
    trained = [m for m in {r["model"] for r in rows} if m.startswith("s35_")]
    assert trained, "no trained CTM evaluated"
    print("S35 verification passed:", len(summary), "summary rows; trained:", sorted(trained))


if __name__ == "__main__":
    verify()
