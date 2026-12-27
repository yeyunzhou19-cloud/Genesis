"""Recheck every completed series manifest and export an inventory and loss curve."""

import csv
import statistics
import subprocess
from pathlib import Path

from genesis.evaluation import save

ROOT = Path(__file__).resolve().parent


def audit():
    lines = []
    stages = []
    for i in range(1, 42):
        d = ROOT.parent / f"s{i}"
        subprocess.run(["sha256sum", "--quiet", "-c", "SHA256SUMS"], cwd=d, check=True)
        n = len((d / "SHA256SUMS").read_text(encoding="utf8").splitlines())
        lines.append(f"{i} OK {n}")
        stages.append(
            {
                "stage": i,
                "report": str(d.relative_to(ROOT.parents[1]) / "README.md"),
                "topic": (d / "README.md")
                .read_text(encoding="utf8")
                .splitlines()[0]
                .strip("# "),
                "files": n,
                "entry_points": " ".join(sorted(p.name for p in d.glob("*.py"))),
                "evidence": " ".join(sorted(p.name for p in d.glob("*.csv"))),
            }
        )
    (ROOT / "checks.txt").write_text("\n".join(lines) + "\n", encoding="utf8")
    save(ROOT / "inventory.csv", stages)
    curve = []
    for model, path in [("gru", "s28/train-1000.csv"), ("ctm", "s40/train.csv")]:
        with (ROOT.parent / path).open(encoding="utf8") as f:
            losses = [float(r["loss"]) for r in csv.DictReader(f)]
        for i in range(0, len(losses), 50):
            curve.append(
                {
                    "model": model,
                    "from": i + 1,
                    "to": min(i + 50, len(losses)),
                    "mean_loss": round(statistics.mean(losses[i : i + 50]), 6),
                }
            )
    save(ROOT / "curve.csv", curve)


if __name__ == "__main__":
    audit()
