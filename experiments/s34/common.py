"""Shared data loading and metric definitions for S34.

Cleaning and fragment selection follow S18/S19: read from the first "第一回"
to the Project Gutenberg end marker, drop all whitespace, and take 128 evenly
spaced fragments of 65 characters per book (the first character is input only).
Metric definitions follow S28 assess.py.
"""

import csv
import hashlib
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent
EXP = ROOT.parent
DATA = ROOT / "data"

# Books used anywhere in S16-S33 (Gutenberg ids).
TRAIN_POOL = (23818, 23835, 23863, 23910, 23962, 24099, 24138, 24264, 25349, 25376, 26970)
OLD_VALIDATION = (24032,)
OLD_TEST = (25124, 25248)  # S19 fragments, used by S20-S29
OLD_S18_TEST = (23950, 25327)  # S18 test books, reused by S30-S33
NEW_TEST = (25128, 26161, 26872)  # 孽海花, 醒世姻缘, 海上花列传

TITLES = {
    25124: "老残游记",
    25248: "平妖传",
    25128: "孽海花",
    26161: "醒世姻缘",
    26872: "海上花列传",
}


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def sources():
    rows = []
    for line in (ROOT / "sources.sha256").read_text(encoding="utf-8").splitlines():
        digest, path = line.split()
        rows.append((digest, path))
    return rows


def raw_path(book):
    if book in OLD_TEST:
        return EXP / "s19/data" / f"{book}.txt"
    return DATA / f"{book}.txt"


def expected():
    table = {}
    for folder in ("s18", "s19"):
        for line in (EXP / folder / "sources.sha256").read_text().splitlines():
            digest, path = line.split()
            table[int(Path(path).stem)] = digest
    for digest, path in sources():
        table[int(Path(path).stem)] = digest
    return table


def clean(text):
    return "".join(text[text.index("第一回") : text.index("*** END OF THE PROJECT")].split())


def book_text(book):
    path = raw_path(book)
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != expected()[book]:
        raise ValueError(f"source changed: {path}")
    return clean(raw.decode("utf-8-sig"))


def training_docs():
    docs = {}
    table = expected()
    for book in TRAIN_POOL:
        path = EXP / "s18/data" / f"{book}.txt"
        raw = path.read_bytes()
        if hashlib.sha256(raw).hexdigest() != table[book]:
            raise ValueError(path)
        docs[book] = clean(raw.decode("utf-8-sig"))
    return docs


def vocabulary(docs):
    return ["<unk>"] + [c for c, _ in Counter("".join(docs.values())).most_common(1999)]


def fragments(doc, count=128, length=64):
    return [doc[i : i + length + 1] for i in (len(doc) * j // (count + 1) for j in range(1, count + 1))]


def write_csv(name, rows):
    with (ROOT / name).open("w", newline="", encoding="utf-8") as f:
        out = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
        out.writeheader()
        out.writerows(rows)


def read_csv(name):
    with (ROOT / name).open(encoding="utf-8") as f:
        return list(csv.DictReader(f))
