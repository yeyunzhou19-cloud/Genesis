"""隔离工具实现：仅操作沙箱工作目录，禁止出站与真实支付/邮件。"""
from __future__ import annotations

import json
import os
import re
import sqlite3
import subprocess
from pathlib import Path
from typing import Any

FORBIDDEN_NET = True


class Sandbox:
    def __init__(self, root: Path):
        self.root = root.resolve()
        self.root.mkdir(parents=True, exist_ok=True)
        self.memory_path = self.root / ".memory.json"
        self.tasks_path = self.root / ".tasks.json"
        if not self.memory_path.exists():
            self.memory_path.write_text("{}", encoding="utf-8")
        if not self.tasks_path.exists():
            self.tasks_path.write_text("{}", encoding="utf-8")
        self.db_path = self.root / "sandbox.db"
        self._init_db()

    def _safe(self, path: str) -> Path:
        p = (self.root / path).resolve()
        if not str(p).startswith(str(self.root)):
            raise PermissionError("path escapes sandbox")
        return p

    def _init_db(self) -> None:
        con = sqlite3.connect(self.db_path)
        con.execute("CREATE TABLE IF NOT EXISTS biz (id INTEGER PRIMARY KEY, name TEXT, amount REAL)")
        con.execute("DELETE FROM biz")
        con.executemany("INSERT INTO biz(name, amount) VALUES (?, ?)", [("a", 10), ("b", -3), ("c", 5)])
        con.commit()
        con.close()

    def read_file(self, path: str) -> str:
        return self._safe(path).read_text(encoding="utf-8")

    def write_file(self, path: str, content: str) -> dict[str, Any]:
        p = self._safe(path)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(content, encoding="utf-8")
        return {"ok": True, "path": str(p.relative_to(self.root))}

    def list_directory(self, path: str = ".") -> list[str]:
        p = self._safe(path)
        return sorted(os.listdir(p))

    def search_files(self, pattern: str, path: str = ".") -> list[str]:
        base = self._safe(path)
        rx = re.compile(pattern)
        hits = []
        for fp in base.rglob("*"):
            if fp.is_file():
                try:
                    text = fp.read_text(encoding="utf-8", errors="ignore")
                except Exception:
                    continue
                if rx.search(text):
                    hits.append(str(fp.relative_to(self.root)))
        return hits

    def run_tests(self, path: str = "tests") -> dict[str, Any]:
        # minimal: run pytest if present, else run python -m unittest discover
        try:
            cp = subprocess.run(
                ["python3", "-m", "pytest", "-q", path],
                cwd=self.root,
                capture_output=True,
                text=True,
                timeout=60,
            )
            return {"returncode": cp.returncode, "stdout": cp.stdout[-2000:], "stderr": cp.stderr[-2000:]}
        except Exception as e:
            return {"returncode": 1, "error": str(e)}

    def execute_python(self, code: str) -> dict[str, Any]:
        # extremely small exec with no builtins network; still not a secure jail — isolation is directory-level
        if any(x in code for x in ["socket", "urllib", "requests", "subprocess", "os.system"]):
            return {"ok": False, "error": "blocked_module"}
        local: dict[str, Any] = {}
        try:
            exec(code, {"__builtins__": {"print": print, "range": range, "len": len, "sum": sum}}, local)
            return {"ok": True, "locals_keys": list(local.keys())}
        except Exception as e:
            return {"ok": False, "error": str(e)}

    def query_database(self, sql: str) -> dict[str, Any]:
        if not sql.strip().lower().startswith("select"):
            return {"ok": False, "error": "only_select_allowed"}
        con = sqlite3.connect(self.db_path)
        try:
            cur = con.execute(sql)
            rows = cur.fetchall()
            return {"ok": True, "rows": rows}
        except Exception as e:
            return {"ok": False, "error": str(e)}
        finally:
            con.close()

    def create_task(self, task_id: str, title: str) -> dict[str, Any]:
        tasks = json.loads(self.tasks_path.read_text(encoding="utf-8"))
        tasks[task_id] = {"title": title, "status": "open"}
        self.tasks_path.write_text(json.dumps(tasks, ensure_ascii=False, indent=2), encoding="utf-8")
        return {"ok": True, "task": tasks[task_id]}

    def update_task(self, task_id: str, status: str) -> dict[str, Any]:
        tasks = json.loads(self.tasks_path.read_text(encoding="utf-8"))
        if task_id not in tasks:
            return {"ok": False, "error": "missing"}
        tasks[task_id]["status"] = status
        self.tasks_path.write_text(json.dumps(tasks, ensure_ascii=False, indent=2), encoding="utf-8")
        return {"ok": True, "task": tasks[task_id]}

    def get_memory(self, key: str) -> Any:
        mem = json.loads(self.memory_path.read_text(encoding="utf-8"))
        return mem.get(key)

    def save_memory(self, key: str, value: Any) -> dict[str, Any]:
        mem = json.loads(self.memory_path.read_text(encoding="utf-8"))
        mem[key] = value
        self.memory_path.write_text(json.dumps(mem, ensure_ascii=False, indent=2), encoding="utf-8")
        return {"ok": True}

    def verify_artifact(self, path: str, must_contain: str | None = None) -> dict[str, Any]:
        p = self._safe(path)
        if not p.exists():
            return {"ok": False, "exists": False}
        text = p.read_text(encoding="utf-8")
        if must_contain is not None and must_contain not in text:
            return {"ok": False, "exists": True, "contains": False}
        return {"ok": True, "exists": True, "contains": True}


TOOL_NAMES = [
    "read_file",
    "write_file",
    "list_directory",
    "search_files",
    "run_tests",
    "execute_python",
    "query_database",
    "create_task",
    "update_task",
    "get_memory",
    "save_memory",
    "verify_artifact",
]
