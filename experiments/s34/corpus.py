"""Download the Project Gutenberg Chinese text catalogue and build a deduplicated corpus.

Raw files and the cleaned corpus stay in experiments/s34/corpus/ (git-ignored).
The committed outputs are manifests with sources, licences, hashes and counts.
"""

import csv
import hashlib
import json
import re
import urllib.request
from pathlib import Path

from opencc import OpenCC

from .common import (
    EXP,
    NEW_TEST,
    OLD_S18_TEST,
    OLD_TEST,
    OLD_VALIDATION,
    ROOT,
    TRAIN_POOL,
    clean,
)

CORPUS = ROOT / "corpus"
RAW = CORPUS / "raw"
CATALOG_URL = "https://www.gutenberg.org/cache/epub/feeds/pg_catalog.csv"
LICENSE = "Project Gutenberg License (US public domain)"

# Evaluation and validation books, plus other Gutenberg editions of the same works.
HELD_OUT = {
    25124: "old test (S19-S29)",
    23850: "old test, other edition of 老残游记",
    25248: "old test (S19-S29)",
    57227: "old test, 40-chapter edition containing much of 平妖传 (S19 edition)",
    23950: "old test (S16-S18, S30-S33)",
    25327: "old test (S18, S30-S33)",
    24032: "old validation (S18, S30-S33)",
    25128: "new test (S34)",
    26161: "new test (S34)",
    26872: "new test (S34)",
}

# Works by authors born in 1881 or later, written in modern vernacular or modern prose.
MODERN = {23983, 24042, 24110, 25242, 25259, 25260, 25271, 25297, 25332, 25346,
          25423, 25521, 25559, 25716, 27166, 27636, 67976}

K = 12
CONTAINED = 0.5  # drop a book if this share of its shingles is already covered
LEAK = 0.10  # flag overlap with a held-out book above this share
CC = OpenCC("t2s")


def fetch(url, path):
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(urllib.request.urlopen(url, timeout=120).read())
    return path.read_bytes()


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def body(text):
    start = text.index("*** START OF")
    start = text.index("\n", start) + 1
    end = text.index("*** END OF THE PROJECT")
    return "".join(text[start:end].split())


def shingles(text):
    s = "".join(ch for ch in CC.convert(text) if ch.isalnum())
    return {hash(s[i : i + K]) for i in range(len(s) - K + 1)}, len(s)


def han_count(text):
    return sum("\u4e00" <= ch <= "\u9fff" for ch in text)


def write_csv(path, rows):
    with path.open("w", newline="", encoding="utf-8") as f:
        out = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
        out.writeheader()
        out.writerows(rows)


def main():
    catalog_raw = fetch(CATALOG_URL, CORPUS / "pg_catalog.csv")
    with (CORPUS / "pg_catalog.csv").open(encoding="utf-8") as f:
        catalog = [r for r in csv.DictReader(f) if r["Language"] == "zh" and r["Type"] == "Text"]
    books = {}
    for row in sorted(catalog, key=lambda r: int(r["Text#"])):
        n = int(row["Text#"])
        raw = fetch(f"https://www.gutenberg.org/cache/epub/{n}/pg{n}.txt", RAW / f"{n}.txt")
        text = raw.decode("utf-8-sig")
        cleaned = body(text)
        grams, norm_len = shingles(cleaned)
        books[n] = dict(
            id=n,
            title=row["Title"].replace("\n", " ").strip(),
            authors=row["Authors"].replace("\n", " ").strip(),
            issued=row["Issued"],
            raw_sha256=sha(raw),
            raw_bytes=len(raw),
            text=cleaned,
            chars=len(cleaned),
            han=han_count(cleaned),
            grams=grams,
            norm_chars=norm_len,
            period="modern" if n in MODERN else "classical",
        )

    # 1. Hold out evaluation books.
    for n, b in books.items():
        b["status"] = "held_out" if n in HELD_OUT else "candidate"
        b["reason"] = HELD_OUT.get(n, "")

    # 2. Deduplicate: longest first; drop books mostly covered by already kept books.
    covered = set()
    kept = []
    order = sorted((b for b in books.values() if b["status"] == "candidate"),
                   key=lambda b: (-b["norm_chars"], b["id"]))
    for b in order:
        g = b["grams"]
        share = len(g & covered) / len(g) if g else 0.0
        b["covered_share"] = round(share, 4)
        if share >= CONTAINED:
            best = max(kept, key=lambda k: len(g & k["grams"]) / len(g) if g else 0)
            b["status"] = "duplicate"
            b["reason"] = f"{share:.1%} of shingles already in kept books; closest kept #{best['id']} {best['title']}"
        else:
            b["status"] = "kept"
            kept.append(b)
            covered |= g

    # 3. Leak checks against held-out books and the old training pool.
    held_grams = {h: books[h]["grams"] for h in HELD_OUT}
    pool = {}
    for n in TRAIN_POOL:
        raw = (EXP / "s18/data" / f"{n}.txt").read_bytes()
        pool[n] = clean(raw.decode("utf-8-sig"))
    pool_grams = set().union(*(shingles(t)[0] for t in pool.values()))
    pool_chars = sum(len(t) for t in pool.values())
    leak_rows = []
    for b in books.values():
        g = b["grams"]
        worst = max(held_grams, key=lambda h: len(g & held_grams[h]) / len(g) if g else 0)
        b["max_heldout_share"] = round(len(g & held_grams[worst]) / len(g), 4) if g else 0.0
        b["max_heldout_book"] = worst
        b["in_old_pool_share"] = round(len(g & pool_grams) / len(g), 4) if g else 0.0
        if b["status"] == "kept" and b["max_heldout_share"] >= LEAK:
            leak_rows.append(b)

    kept_sorted = sorted(kept, key=lambda b: b["id"])
    CORPUS.mkdir(exist_ok=True)
    corpus_text = "\n".join(b["text"] for b in kept_sorted)
    (CORPUS / "corpus.txt").write_text(corpus_text, encoding="utf-8")

    manifest = []
    for n in sorted(books):
        b = books[n]
        manifest.append(dict(
            id=n, title=b["title"], authors=b["authors"], issued=b["issued"],
            period=b["period"], status=b["status"], reason=b["reason"],
            chars=b["chars"], han_chars=b["han"], raw_bytes=b["raw_bytes"],
            raw_sha256=b["raw_sha256"],
            covered_share=b.get("covered_share", ""),
            max_heldout_share=b["max_heldout_share"], max_heldout_book=b["max_heldout_book"],
            in_old_pool_share=b["in_old_pool_share"],
            source=f"https://www.gutenberg.org/ebooks/{n}", license=LICENSE,
            in_old_training_pool=int(n in TRAIN_POOL),
        ))
    write_csv(ROOT / "corpus_manifest.csv", manifest)

    def total(rows, key="chars"):
        return sum(r[key] for r in rows)

    old_ids = set(TRAIN_POOL) | set(OLD_VALIDATION) | set(OLD_TEST) | set(OLD_S18_TEST)
    summary = dict(
        catalog_url=CATALOG_URL,
        catalog_sha256=sha(catalog_raw),
        license=LICENSE,
        downloaded_books=len(books),
        downloaded_chars=total(books.values()),
        held_out_books=sum(b["status"] == "held_out" for b in books.values()),
        held_out_chars=total([b for b in books.values() if b["status"] == "held_out"]),
        duplicate_books=sum(b["status"] == "duplicate" for b in books.values()),
        duplicate_chars=total([b for b in books.values() if b["status"] == "duplicate"]),
        kept_books=len(kept),
        kept_chars=total(kept),
        kept_han_chars=total(kept, "han"),
        kept_modern_books=sum(b["period"] == "modern" for b in kept),
        kept_modern_chars=total([b for b in kept if b["period"] == "modern"]),
        kept_classical_books=sum(b["period"] == "classical" for b in kept),
        kept_classical_chars=total([b for b in kept if b["period"] == "classical"]),
        kept_from_old_training_pool_books=sum(b["id"] in TRAIN_POOL for b in kept),
        kept_from_old_training_pool_chars=total([b for b in kept if b["id"] in TRAIN_POOL]),
        kept_not_used_before_books=sum(b["id"] not in old_ids for b in kept),
        old_training_pool_chars_s18_cleaning=pool_chars,
        dedup_shingle=K,
        dedup_threshold=CONTAINED,
        kept_books_with_heldout_share_ge_10pct=[
            dict(id=b["id"], title=b["title"], share=b["max_heldout_share"], heldout=b["max_heldout_book"])
            for b in leak_rows
        ],
        corpus_txt_sha256=sha((CORPUS / "corpus.txt").read_bytes()),
        corpus_txt_chars_including_newlines=len(corpus_text),
    )
    (ROOT / "corpus_summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
