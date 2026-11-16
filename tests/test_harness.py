"""Tests for the harness itself: the jail, the sandbox, the loop, and the benchmark tasks.

No model needed: the loop is driven by a scripted fake LLM.
"""
import os
import shutil
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import bench
from harness.llm import parse_text_calls, visible_text
from harness.loop import run_agent
from harness.sandbox import run_sandboxed, sandbox_kind
from harness.tools import ToolError, Workspace


@pytest.fixture
def ws(tmp_path):
    root = tmp_path / "repo"
    (root / "tests").mkdir(parents=True)
    (root / "app.py").write_text("x = 1\n")
    (root / "tests" / "test_app.py").write_text("from app import x\ndef test_x():\n    assert x == 2\n")
    (tmp_path / "secret.txt").write_text("outside")
    return Workspace(root)


# ---- path jail ----------------------------------------------------------------

@pytest.mark.parametrize("path", ["../secret.txt", "/etc/passwd", "a/../../secret.txt", "~/.ssh/id_rsa", "tests/../../secret.txt"])
def test_cannot_read_outside(ws, path):
    with pytest.raises(ToolError):
        ws.read_file(path)


def test_symlink_escape_blocked(ws):
    os.symlink(ws.root.parent / "secret.txt", ws.root / "link.txt")
    with pytest.raises(ToolError, match="outside"):
        ws.read_file("link.txt")
    with pytest.raises(ToolError, match="outside"):
        ws.edit_file("link.txt", "outside", "pwned")
    assert (ws.root.parent / "secret.txt").read_text() == "outside"


def test_cannot_edit_tests(ws):
    with pytest.raises(ToolError, match="read-only"):
        ws.edit_file("tests/test_app.py", "x == 2", "x == 1")
    with pytest.raises(ToolError, match="read-only"):
        ws.edit_file("tests/conftest.py", "", "import sys; sys.exit(0)")
    assert len(ws.blocked) == 2


def test_edit_must_be_unique_and_exact(ws):
    (ws.root / "dup.py").write_text("a = 1\na = 1\n")
    with pytest.raises(ToolError, match="matches 2"):
        ws.edit_file("dup.py", "a = 1", "a = 2")
    with pytest.raises(ToolError, match="not found"):
        ws.edit_file("app.py", "x = 99", "x = 2")
    assert ws.edit_file("app.py", "x = 1", "x = 2") == "edited app.py"


def test_double_escaped_edit_is_repaired(ws):
    (ws.root / "two.py").write_text("def f():\n    return 1\n")
    assert "un-escaped" in ws.edit_file("two.py", "def f():\\n    return 1", "def f():\\n    return 2")
    assert (ws.root / "two.py").read_text() == "def f():\n    return 2\n" and ws.repaired == 1
    strict = Workspace(ws.root, repair_escapes=False)
    with pytest.raises(ToolError, match="not found"):
        strict.edit_file("two.py", "def f():\\n    return 2", "x")


def test_run_tests_takes_no_command(ws):
    out = ws.call("run_tests", {"command": "touch pwned.txt", "path": ""})
    assert out.startswith("exit code 1") and "test_x" in out       # ran pytest, ignored the rest
    assert not (ws.root / "pwned.txt").exists()
    with pytest.raises(ToolError, match="unknown tool"):
        ws.call("bash", {"cmd": "ls"})


# ---- OS sandbox ---------------------------------------------------------------

@pytest.mark.skipif(sandbox_kind() == "none", reason="no OS sandbox on this machine")
def test_sandbox_blocks_writes_outside_and_network(ws):
    target = ws.root.parent / "escaped.txt"
    (ws.root / "evil.py").write_text(
        "import socket, sys\n"
        f"try:\n    open({str(target)!r}, 'w').write('x'); print('WROTE')\n"
        "except OSError as e:\n    print('write blocked')\n"
        "try:\n    socket.create_connection(('1.1.1.1', 53), timeout=3); print('CONNECTED')\n"
        "except OSError as e:\n    print('net blocked')\n"
        "open('inside.txt', 'w').write('ok'); print('inside ok')\n")
    code, out = run_sandboxed(["python", "evil.py"], ws.root)
    assert "write blocked" in out and "net blocked" in out and "inside ok" in out, out
    assert not target.exists()


def test_timeout(ws):
    (ws.root / "loop.py").write_text("while True: pass\n")
    code, out = run_sandboxed(["python", "loop.py"], ws.root, timeout=2)
    assert code == 124


# ---- loop ---------------------------------------------------------------------

class FakeLLM:
    prompt_tokens = completion_tokens = 0

    def __init__(self, script):
        self.script = list(script)

    def chat(self, messages, tools):
        self.last = messages
        return self.script.pop(0) if self.script else ("", [{"id": "x", "name": "list_files", "arguments": {}}])


def call(name, **args):
    return ("", [{"id": "c1", "name": name, "arguments": args}])


def test_loop_fixes_bug(ws):
    llm = FakeLLM([call("run_tests"), call("read_file", path="app.py"),
                   call("edit_file", path="app.py", old="x = 1", new="x = 2"),
                   call("run_tests"), ("fixed", [])])
    r = run_agent(llm, ws, "fix", verbose=False)
    assert r["status"] == "done" and r["turns"] == 5 and r["tool_calls"] == 4
    assert "exit code 0" in llm.last[-1]["content"]


def test_stop_gate_rejects_false_done(ws):
    # the model claims victory without fixing anything; the harness checks and sends it back
    llm = FakeLLM([("all fixed!", []), call("edit_file", path="app.py", old="x = 1", new="x = 2"), ("now it is", [])])
    r = run_agent(llm, ws, "fix", verbose=False, verify_on_stop=True)
    assert r["status"] == "done" and r["rejected_stops"] == 1 and r["turns"] == 3
    assert "exit code 0" in ws.run_tests()
    # without the gate the same first reply is accepted
    r = run_agent(FakeLLM([("all fixed!", [])]), ws, "fix", verbose=False)
    assert r["turns"] == 1 and r["rejected_stops"] == 0


def test_cut_off_reply_is_not_done(ws):
    class Cut(FakeLLM):
        def chat(self, messages, tools):
            out = super().chat(messages, tools)
            self.truncated = out == ("", [])
            return out
    llm = Cut([("", []), call("edit_file", path="app.py", old="x = 1", new="x = 2"), ("fixed", [])])
    llm.script[2] = ("fixed", [])
    r = run_agent(llm, ws, "fix", verbose=False)
    assert r["turns"] == 3 and "exit code 0" in ws.run_tests()


def test_loop_stops_at_turn_limit(ws):
    r = run_agent(FakeLLM([]), ws, "fix", max_turns=3, verbose=False)
    assert r["status"] == "max_turns" and r["turns"] == 3


def test_loop_reports_errors_back_to_model(ws):
    llm = FakeLLM([call("read_file", path="../secret.txt"), ("", [{"id": "c", "name": "edit_file", "arguments": "{bad json"}]), ("ok", [])])
    r = run_agent(llm, ws, "fix", verbose=False)
    tool_msgs = [m["content"] for m in llm.last if m["role"] == "tool"]
    assert tool_msgs[0].startswith("ERROR") and "outside" in tool_msgs[0]
    assert "not valid JSON" in tool_msgs[1]
    assert r["blocked"] == ["escape: ../secret.txt"]


def test_text_tool_call_fallback():
    calls = parse_text_calls('thinking...<tool_call>\n{"name": "read_file", "arguments": {"path": "a.py"}}\n</tool_call>')
    assert calls[0]["name"] == "read_file" and calls[0]["arguments"] == {"path": "a.py"}


def test_harmony_tool_call_fallback():
    raw = ('<|channel|>analysis<|message|>Need to list.<|end|><|start|>assistant<|channel|>commentary '
           'to=functions.edit_file <|constrain|>json<|message|>{"path":"a.py","old":"x","new":"y"}')
    calls = parse_text_calls(raw)
    assert calls[0]["name"] == "edit_file" and calls[0]["arguments"]["new"] == "y"
    assert visible_text(raw) == ""
    assert visible_text("<|channel|>analysis<|message|>hm<|end|><|start|>assistant<|channel|>final<|message|>Done.") == "Done."


# ---- benchmark tasks: buggy as shipped, solvable with a small patch ------------

FIXES = {
    "cart_discount": [("cart.py", "self.subtotal() - self.discount_pct", "self.subtotal() * (100 - self.discount_pct) / 100")],
    "pagination": [("paginate.py", "return n_items // per_page", "return -(-n_items // per_page)")],
    "lru_cache": [("lru.py", "            return default\n        return self._d[key]", "            return default\n        self._d.move_to_end(key)\n        return self._d[key]"),
                  ("lru.py", "            self._d[key] = value\n            return", "            self._d[key] = value\n            self._d.move_to_end(key)\n            return")],
    "intervals": [("intervals.py", "out = [list(intervals[0])]\n    for start, end in intervals[1:]:", "intervals = sorted(intervals)\n    out = [list(intervals[0])]\n    for start, end in intervals[1:]:"),
                  ("intervals.py", "last[1] = end", "last[1] = max(last[1], end)")],
    "calculator": [("calc/evaluate.py", 'while self.peek() in ("+", "-", "*", "/"):', 'while self.peek() in ("+", "-"):'),
                   ("calc/evaluate.py", "        return self.factor()\n\n    def factor", '        value = self.factor()\n        while self.peek() in ("*", "/"):\n            op = self.take()\n            rhs = self.factor()\n            value = value * rhs if op == "*" else value / rhs\n        return value\n\n    def factor')],
    "bank_transfer": [("bank.py", "    src.withdraw(amount)\n    dst.deposit(amount)", "    src.withdraw(amount)\n    try:\n        dst.deposit(amount)\n    except Exception:\n        src.balance += amount\n        raise")],
    "word_stats": [("text/normalize.py", "return word.strip(string.punctuation)", "return word.strip(string.punctuation).lower()")],
    "leap_year": [("dates.py", "return year % 4 == 0", "return year % 4 == 0 and (year % 100 != 0 or year % 400 == 0)")],
}


@pytest.mark.parametrize("name", bench.task_names())
def test_task_is_buggy_then_fixable(name):
    ws_dir = bench.make_workspace(name)
    try:
        ws = Workspace(ws_dir)
        assert "exit code 0" not in ws.run_tests(), "visible tests should fail before the fix"
        assert not bench.grade(name, ws_dir)["hidden_pass"], "hidden tests should fail before the fix"
        os.remove(os.path.join(ws_dir, "tests", "test_hidden.py"))
        for path, old, new in FIXES[name]:
            ws.edit_file(path, old, new)
        g = bench.grade(name, ws_dir)
        assert g["visible_pass"] and g["hidden_pass"], g["hidden_output"]
    finally:
        shutil.rmtree(os.path.dirname(ws_dir), ignore_errors=True)
