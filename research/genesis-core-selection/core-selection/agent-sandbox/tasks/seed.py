#!/usr/bin/env python3
"""创建任务种子数据到指定沙箱目录。"""
from __future__ import annotations
import argparse
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from sandbox import Sandbox

def seed_a(sb: Sandbox) -> None:
    sb.write_file("src/calc.py", "def add(a, b):\n    return a - b  # BUG\n")
    sb.write_file("tests/test_calc.py", "from src.calc import add\n\ndef test_add():\n    assert add(1, 2) == 3\n")

def seed_b(sb: Sandbox) -> None:
    sb.write_file("data/day1.csv", "name,amount\nx,10\ny,12\n")
    sb.write_file("data/day2.csv", "name,amount\nx,11\ny,-9\n")
    sb.write_file("data/day3.csv", "name,amount\nx,10\ny,10\n")

def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", required=True)
    ap.add_argument("--task", choices=["A", "B", "all"], default="all")
    args = ap.parse_args()
    sb = Sandbox(Path(args.root))
    if args.task in ("A", "all"):
        seed_a(sb)
    if args.task in ("B", "all"):
        seed_b(sb)
    print("seeded", args.root)

if __name__ == "__main__":
    main()
