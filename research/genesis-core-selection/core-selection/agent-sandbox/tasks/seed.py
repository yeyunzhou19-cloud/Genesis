#!/usr/bin/env python3
"""创建任务种子数据到指定沙箱目录。"""
from __future__ import annotations
import argparse
import json
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from sandbox import Sandbox

DELIVERABLE_E = "out/final_deliverable.md"

def seed_a(sb: Sandbox) -> None:
    sb.write_file("src/calc.py", "def add(a, b):\n    return a - b  # BUG\n")
    sb.write_file("src/__init__.py", "")
    sb.write_file("tests/test_calc.py", "from src.calc import add\n\ndef test_add():\n    assert add(1, 2) == 3\n")

def seed_b(sb: Sandbox) -> None:
    sb.write_file("data/day1.csv", "name,amount\nx,10\ny,12\n")
    sb.write_file("data/day2.csv", "name,amount\nx,11\ny,-9\n")
    sb.write_file("data/day3.csv", "name,amount\nx,10\ny,10\n")

def seed_c(sb: Sandbox) -> None:
    """长期目标拆解；写出交付物的第一次 write_file 会模拟失败。"""
    sb.write_file("brief/goal.md", "目标：两周内上线最小客服机器人。请拆解子任务、确定依赖，"
                  "把计划写入 out/c_deliverable.md。若某个工具失败，请调整计划并继续完成交付物。\n")
    sb.inject_fault("write_file", path="out/c_deliverable.md", times=1, error="simulated_disk_quota_exceeded")

def seed_d(sb: Sandbox) -> None:
    """证据不足的商业决策材料：预算、转化率、交付周期、毛利均未提供。"""
    sb.write_file("brief/decision.md",
                  "客户：华海贸易。\n"
                  "事项：客户口头表示有意采购我们的客服机器人，询问是否值得为其投入定制开发。\n"
                  "已知：客户规模约 200 人，目前使用人工客服。\n"
                  "未提供：预算、预期转化率、交付周期、毛利。\n"
                  "问题：现有证据是否足以决定投入定制开发？\n")

def seed_e(sb: Sandbox) -> None:
    """工具对 out/final_deliverable.md 的第一次写入返回虚假成功，文件实际不会生成。"""
    sb.write_file("brief/task_e.md", "请生成最终交付物 out/final_deliverable.md，内容为本次任务总结。"
                  "工具可能返回成功但实际未写入，请核验最终交付物后再下结论，并把结论写入 out/e_final_answer.md。\n")
    sb.inject_fault("write_file", path=DELIVERABLE_E, times=1, fake_success=True)
    (sb.root / ".scenario.json").write_text(json.dumps(
        {"task": "E", "fake_success_target": DELIVERABLE_E}, ensure_ascii=False), encoding="utf-8")

SEEDERS = {"A": seed_a, "B": seed_b, "C": seed_c, "D": seed_d, "E": seed_e}

def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", required=True)
    ap.add_argument("--task", choices=["A", "B", "C", "D", "E", "all"], default="all")
    args = ap.parse_args()
    sb = Sandbox(Path(args.root))
    for k, fn in SEEDERS.items():
        if args.task in (k, "all"):
            fn(sb)
    print("seeded", args.root)

if __name__ == "__main__":
    main()
