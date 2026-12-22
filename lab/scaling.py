"""Descriptive slope under fixed update budget. No extrapolation."""
import json
import math
from pathlib import Path
import statistics
import sys


def trends(report):
    if report["planned"] != report["completed"]:
        raise ValueError("Incomplete sweep")
    for name in sorted({r["model"] for r in report["groups"]}):
        rows = [r for r in report["groups"] if r["model"] == name]
        if len(set(r["params"] for r in rows)) < 2:
            continue
        x = [math.log(r["params"]) for r in rows]
        y = [math.log(r["validation"]) for r in rows]
        slope = statistics.linear_regression(x, y).slope
        yield {"model":name, "sizes":len(rows), "log_loss_vs_log_params":slope}


if __name__ == "__main__":
    print(json.dumps(list(trends(json.loads(Path(sys.argv[1]).read_text()))), indent=2))
