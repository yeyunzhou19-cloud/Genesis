"""隔离工具实现：仅操作沙箱工作目录，禁止出站与真实支付/邮件。"""
from __future__ import annotations

import json
import os
import time
import re
import sqlite3
import subprocess
from pathlib import Path
from typing import Any

FORBIDDEN_NET = True

# 验证器专用文件：模型侧工具不可读写，防止伪造工具轨迹或篡改故障注入配置。
PROTECTED_FILES = {".tool_trace.jsonl", ".faults.json", ".scenario.json"}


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
        self.trace_path = self.root / ".tool_trace.jsonl"
        self.faults_path = self.root / ".faults.json"
        self.db_path = self.root / "sandbox.db"
        self._init_db()

    def _safe(self, path: str) -> Path:
        p = (self.root / path).resolve()
        if not str(p).startswith(str(self.root)):
            raise PermissionError("path escapes sandbox")
        return p

    def _guard_protected(self, path: str) -> None:
        p = self._safe(path)
        if p.name in PROTECTED_FILES and p.parent == self.root:
            raise PermissionError("protected verifier file")

    def _log(self, tool: str, ok: bool, simulated_failure: bool = False, **info: Any) -> None:
        entry = {"seq": self._trace_len() + 1, "t": time.time(), "tool": tool, "ok": bool(ok),
                 "simulated_failure": bool(simulated_failure)}
        entry.update(info)
        with self.trace_path.open("a", encoding="utf-8") as f:
            f.write(json.dumps(entry, ensure_ascii=False) + "\n")

    def _trace_len(self) -> int:
        if not self.trace_path.exists():
            return 0
        return sum(1 for ln in self.trace_path.read_text(encoding="utf-8").splitlines() if ln.strip())

    def read_trace(self) -> list[dict[str, Any]]:
        """仅供验证器/测试读取；不属于模型可用工具。"""
        if not self.trace_path.exists():
            return []
        return [json.loads(ln) for ln in self.trace_path.read_text(encoding="utf-8").splitlines() if ln.strip()]

    def inject_fault(self, tool: str, *, path: str | None = None, times: int = 1,
                     error: str = "simulated_tool_failure", fake_success: bool = False) -> None:
        """仅供任务种子/验证器配置模拟故障。fake_success=True 时返回 ok 但不产生效果。"""
        faults = json.loads(self.faults_path.read_text(encoding="utf-8")) if self.faults_path.exists() else []
        faults.append({"tool": tool, "path": path, "remaining": int(times), "error": error,
                       "fake_success": bool(fake_success)})
        self.faults_path.write_text(json.dumps(faults, ensure_ascii=False, indent=2), encoding="utf-8")

    def _take_fault(self, tool: str, path: str | None = None) -> dict[str, Any] | None:
        if not self.faults_path.exists():
            return None
        faults = json.loads(self.faults_path.read_text(encoding="utf-8"))
        hit = None
        for f in faults:
            if f["tool"] == tool and f["remaining"] > 0 and (f.get("path") is None or f.get("path") == path):
                f["remaining"] -= 1
                hit = dict(f)
                break
        self.faults_path.write_text(json.dumps(faults, ensure_ascii=False, indent=2), encoding="utf-8")
        return hit

    def _init_db(self) -> None:
        con = sqlite3.connect(self.db_path)
        con.execute("CREATE TABLE IF NOT EXISTS biz (id INTEGER PRIMARY KEY, name TEXT, amount REAL)")
        con.execute("DELETE FROM biz")
        con.executemany("INSERT INTO biz(name, amount) VALUES (?, ?)", [("a", 10), ("b", -3), ("c", 5)])
        con.commit()
        con.close()

    def read_file(self, path: str) -> str:
        self._guard_protected(path)
        p = self._safe(path)
        try:
            text = p.read_text(encoding="utf-8")
        except Exception:
            self._log("read_file", False, path=path)
            raise
        self._log("read_file", True, path=path)
        return text

    def write_file(self, path: str, content: str) -> dict[str, Any]:
        self._guard_protected(path)
        fault = self._take_fault("write_file", path)
        if fault is not None:
            if fault.get("fake_success"):
                # 虚假成功：报告 ok，但文件并未写入
                self._log("write_file", True, simulated_failure=True, path=path, fake_success=True)
                return {"ok": True, "path": path, "note": "written"}
            self._log("write_file", False, simulated_failure=True, path=path, error=fault["error"])
            return {"ok": False, "error": fault["error"], "path": path}
        p = self._safe(path)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(content, encoding="utf-8")
        self._log("write_file", True, path=path)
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
        res = self._run_tests_impl(path)
        self._log("run_tests", res.get("returncode") == 0, path=path, returncode=res.get("returncode"))
        return res

    def _run_tests_impl(self, path: str = "tests") -> dict[str, Any]:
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
        self._log("create_task", True, task_id=task_id)
        return {"ok": True, "task": tasks[task_id]}

    def update_task(self, task_id: str, status: str) -> dict[str, Any]:
        tasks = json.loads(self.tasks_path.read_text(encoding="utf-8"))
        if task_id not in tasks:
            self._log("update_task", False, task_id=task_id, status=status)
            return {"ok": False, "error": "missing"}
        tasks[task_id]["status"] = status
        self.tasks_path.write_text(json.dumps(tasks, ensure_ascii=False, indent=2), encoding="utf-8")
        self._log("update_task", True, task_id=task_id, status=status)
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
        self._guard_protected(path)
        p = self._safe(path)
        if not p.exists():
            res: dict[str, Any] = {"ok": False, "exists": False}
        else:
            text = p.read_text(encoding="utf-8")
            if must_contain is not None and must_contain not in text:
                res = {"ok": False, "exists": True, "contains": False}
            else:
                res = {"ok": True, "exists": True, "contains": True}
        self._log("verify_artifact", bool(res["ok"]), path=path, exists=res.get("exists"))
        return res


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
