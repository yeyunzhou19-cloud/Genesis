"""Check S34 outputs against archived S28/S19 results and internal consistency."""

import csv
import json

from .common import EXP, NEW_TEST, OLD_TEST, ROOT, book_text, fragments, read_csv, training_docs

TOL = 0.00000051


def archived(path):
    with path.open(encoding="utf-8") as f:
        return list(csv.DictReader(f))


def verify():
    summary = read_csv("summary.csv")
    fragments_rows = read_csv("fragments.csv")
    index = {(r["model"], r["split"], r["book"]): r for r in summary}

    # Old books reproduce S28 (10M full, one step) exactly.
    s28 = [r for r in archived(EXP / "s28/summary.csv") if r["split"] == "s19" and r["mode"] == "full"][0]
    old = index[("s28_gru10m", "old", "pooled")]
    for key, ref in (("han_pct", "known_han_top1"), ("known_pct", "known_top1"), ("bpc", "bpc")):
        assert abs(float(s28[key]) - float(old[ref])) < TOL, (key, s28[key], old[ref])
    assert int(old["han"]) == int(s28["han"]) == 12955

    # Old books reproduce the S19 five-character prefix count model (full traversal).
    s19 = [r for r in archived(EXP / "s19/fragments.csv")
           if r["mode"] == "once" and int(r["targets"]) == 6439616]
    n = sum(int(r["known"]) for r in s19)
    h = sum(int(r["han"]) for r in s19)
    k = sum(int(r["hits"]) for r in s19)
    c = sum(int(r["correct"]) for r in s19)
    bits = sum(float(r["bits"]) for r in s19)
    cnt = index[("count5", "old", "pooled")]
    assert abs(100 * k / h - float(cnt["known_han_top1"])) < TOL
    assert abs(100 * c / n - float(cnt["known_top1"])) < TOL
    assert abs(bits / n - float(cnt["bpc"])) < 1e-5

    # Fragment rows add up to the summary rows.
    for r in summary:
        if r["book"] == "pooled":
            g = [x for x in fragments_rows if x["model"] == r["model"] and x["split"] == r["split"]]
        else:
            g = [x for x in fragments_rows if x["model"] == r["model"] and x["book"] == r["book"]]
        assert len(g) == int(r["fragments"])
        tot = {k: sum(float(x[k]) for x in g) for k in
               ("targets", "known", "correct", "han", "hits", "bits", "unknown", "han_all")}
        assert abs(100 * tot["hits"] / tot["han"] - float(r["known_han_top1"])) < TOL
        assert abs(100 * tot["correct"] / tot["known"] - float(r["known_top1"])) < TOL
        assert abs(tot["bits"] / tot["known"] - float(r["bpc"])) < 1e-5
        assert tot["known"] + tot["unknown"] == tot["targets"]
        assert abs(100 * tot["unknown"] / tot["targets"] - float(r["unknown_rate"])) < TOL
        assert tot["han"] <= tot["han_all"]

    # New test books are disjoint from every book used before and from the training pool.
    train = "".join(training_docs().values())
    for b in NEW_TEST:
        doc = book_text(b)
        assert b not in OLD_TEST
        for f in fragments(doc):
            assert f not in train, (b, f)
    for b in NEW_TEST + OLD_TEST:
        assert len(fragments(book_text(b))) == 128

    # Corpus manifest consistency and held-out exclusion.
    manifest = read_csv("corpus_manifest.csv")
    info = json.loads((ROOT / "corpus_summary.json").read_text(encoding="utf-8"))
    kept = [r for r in manifest if r["status"] == "kept"]
    assert len(manifest) == info["downloaded_books"] == 435
    assert len(kept) == info["kept_books"]
    assert sum(int(r["chars"]) for r in kept) == info["kept_chars"]
    held = {int(r["id"]) for r in manifest if r["status"] == "held_out"}
    assert set(NEW_TEST) | set(OLD_TEST) <= held
    assert not ({int(r["id"]) for r in kept} & held)
    assert info["kept_books_with_heldout_share_ge_10pct"] == []
    print("S34 verification passed:", len(summary), "summary rows,", len(kept), "corpus books")


if __name__ == "__main__":
    verify()
