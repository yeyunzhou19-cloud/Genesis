"""Shared data loading, archived checkpoints and helpers for S35 (CTM).

Evaluation fragments are exactly those of S34 (imported from experiments.s34.common):
old test books 《老残游记》《平妖传》 (S19 fragments) and new test books
《孽海花》《醒世姻缘》《海上花列传》.

Vocabulary: S18 training pool, 1,999 most frequent characters plus <unk>
(the S20–S28 and S34 vocabulary). The newly trained CTM uses the same vocabulary,
so known positions are identical for every model in this experiment.
"""

import csv
import hashlib
import io
from pathlib import Path

import torch

from experiments.s34.common import (  # noqa: F401
    NEW_TEST,
    OLD_TEST,
    TITLES,
    book_text,
    fragments,
    sha,
    training_docs,
    vocabulary,
)

ROOT = Path(__file__).resolve().parent
EXP = ROOT.parent
REPO = ROOT.parents[1]
LOCAL = ROOT / "runs"
CORPUS_TXT = EXP / "s34" / "corpus" / "corpus.txt"
CORPUS_SHA = "a80d7f5a5724216b0889b2ef2720b84646c52704eccf342252b4ff30730d85c0"

L = 64  # targets per fragment, as in S28/S34
BATCH = 80
SEED = 42
WIDTH_SMALL = 216  # existing ~1M CTM
WIDTH_BIG = 1275  # ~10M CTM, 10,005,650 parameters
PARAMS = {WIDTH_SMALL: 1_010_504, WIDTH_BIG: 10_005_650}

# Archived CTM checkpoints considered as "existing trained CTM".
ARCHIVED = {
    "s20_once_early": ("s20", "ctm-once-20000.pt"),
    "s20_once_full": ("s20", "ctm-once-100625.pt"),
    "s20_replacement_full": ("s20", "ctm-replacement-100625.pt"),
    "s21_once_full_seed43": ("s21", "ctm-once-100625.pt"),
    "s22_two_step_full": ("s22", "ctm-6439616.pt"),
    "s23_mixed_full": ("s23", "ctm-6439616.pt"),
    "s24_mixed_full": ("s24", "ctm-6439616.pt"),
}


def old_pool():
    """The 11 S18 training books, S18 cleaning."""
    return training_docs()


def big_corpus():
    """S34 deduplicated corpus: 334 books separated by newlines, ordered by Gutenberg id."""
    raw = CORPUS_TXT.read_bytes()
    if hashlib.sha256(raw).hexdigest() != CORPUS_SHA:
        raise ValueError("S34 corpus.txt changed")
    docs = raw.decode("utf-8").split("\n")
    assert len(docs) == 334 and sum(map(len, docs)) == 45_142_168
    kept = [r for r in csv.DictReader((EXP / "s34" / "corpus_manifest.csv").open(encoding="utf-8"))
            if r["status"] == "kept"]
    kept.sort(key=lambda r: int(r["id"]))
    assert [int(r["chars"]) for r in kept] == [len(d) for d in docs]
    return {int(r["id"]): d for r, d in zip(kept, docs)}


def vocab_old():
    return vocabulary(old_pool())


def is_han(c):
    return len(c) == 1 and "\u4e00" <= c <= "\u9fff"


def archived_bytes(folder, name):
    base = EXP / folder
    raw = b"".join(p.read_bytes() for p in sorted((base / "weights").glob(name + ".*")))
    digest = hashlib.sha256(raw).hexdigest()
    if f"{digest}  {name}" not in (base / "weights.sha256").read_text().splitlines():
        raise ValueError(f"checkpoint hash mismatch: {folder}/{name}")
    return raw, digest


def load_archived(key):
    from genesis.models import CTM

    folder, name = ARCHIVED[key]
    raw, digest = archived_bytes(folder, name)
    model = CTM(width=WIDTH_SMALL)
    model.load_state_dict(torch.load(io.BytesIO(raw), weights_only=True))
    assert sum(p.numel() for p in model.parameters()) == PARAMS[WIDTH_SMALL]
    return model.eval(), digest


def write_csv(name, rows):
    with (ROOT / name).open("w", newline="", encoding="utf-8") as f:
        out = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
        out.writeheader()
        out.writerows(rows)


def read_csv(name):
    with (ROOT / name).open(encoding="utf-8") as f:
        return list(csv.DictReader(f))


def samples():
    return {b: fragments(book_text(b)) for b in OLD_TEST + NEW_TEST}
