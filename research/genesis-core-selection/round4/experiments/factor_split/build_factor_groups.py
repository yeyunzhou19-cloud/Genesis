#!/usr/bin/env python3
"""Build factor-isolation groups from existing Round2 A/B/E/F rows.

Factors (one change at a time vs A):
  A0  reference answers (same as group_A)
  F1  reference + program explanation (same as group_F) — explanation factor
  E1  verified multi-teacher text (same as group_E) — teacher/verified factor
  B1  single-teacher answer-only (group_B) — teacher answers without filter
  Ev  verified-only single-teacher: from E rows where source is teacher1 if present,
      else content-verified subset of B (built here)

This script only materializes explicit jsonl copies + a factor matrix manifest.
No training here.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import shutil
from pathlib import Path


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--groups-dir", required=True, help="round2 datasets/groups")
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    src = Path(args.groups_dir)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)

    mapping = {
        "A0": "group_A.jsonl",
        "F1": "group_F.jsonl",
        "E1": "group_E.jsonl",
        "B1": "group_B.jsonl",
    }
    manifest = {"factors": {}, "files": {}}
    for name, fname in mapping.items():
        s = src / fname
        d = out / f"{name}.jsonl"
        shutil.copyfile(s, d)
        rows = sum(1 for _ in open(d, encoding="utf-8"))
        manifest["files"][name] = {
            "path": str(d.name),
            "rows": rows,
            "sha256": sha(d),
            "source": fname,
        }

    # Ev: verified single-teacher rows — take group_E rows that are unique sample_ids
    # preferring first occurrence (teacher1-first order in E build).
    e_rows = [json.loads(l) for l in open(src / "group_E.jsonl", encoding="utf-8")]
    seen = set()
    ev = []
    for r in e_rows:
        sid = r["sample_id"]
        if sid in seen:
            continue
        seen.add(sid)
        ev.append(r)
    ev_path = out / "Ev.jsonl"
    with open(ev_path, "w", encoding="utf-8") as f:
        for r in ev:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    manifest["files"]["Ev"] = {
        "path": "Ev.jsonl",
        "rows": len(ev),
        "sha256": sha(ev_path),
        "source": "group_E.jsonl unique sample_id first",
        "note": "single row per verified question; isolates multi-row weighting in E1",
    }

    manifest["factors"] = {
        "explanation_vs_reference": {"control": "A0", "treatment": "F1"},
        "verified_teacher_vs_reference": {"control": "A0", "treatment": "E1"},
        "unfiltered_teacher_vs_reference": {"control": "A0", "treatment": "B1"},
        "multiplicity_in_verified_teacher": {"control": "Ev", "treatment": "E1"},
    }
    manifest["train_protocol"] = {
        "student": "HuggingFaceTB/SmolLM2-360M-Instruct",
        "mode": "T3",
        "token_budget": 145288,
        "seeds_pilot": [42],
        "seeds_replicate": [42, 43, 44],
        "device": "cuda",
        "dtype": "bf16",
    }
    (out / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(json.dumps(manifest, indent=2))


if __name__ == "__main__":
    main()
