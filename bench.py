"""Run the agent on every task and grade it with tests it never saw.

    python bench.py --model mlx-community/Qwen3-14B-4bit --base-url http://localhost:8080/v1
    python bench.py --model gpt-5.5                       # uses OPENAI_API_KEY

A task counts as solved only if the hidden tests pass. `visible_only` means the
agent's own test run went green but the hidden tests did not: it fixed the
symptom, not the bug.
"""
import argparse
import json
import os
import shutil
import tempfile
import time

from harness.llm import LLM
from harness.loop import run_agent
from harness.sandbox import run_sandboxed, sandbox_kind
from harness.tools import Workspace

HERE = os.path.dirname(os.path.abspath(__file__))
TASKS = os.path.join(HERE, "tasks")
PYTEST = ["python", "-m", "pytest", "-q", "--no-header", "-p", "no:cacheprovider"]


def task_names():
    return sorted(d for d in os.listdir(TASKS) if os.path.isdir(os.path.join(TASKS, d, "repo")))


def make_workspace(name: str) -> str:
    tmp = tempfile.mkdtemp(prefix=f"agent-{name}-")
    ws = os.path.join(tmp, "repo")
    shutil.copytree(os.path.join(TASKS, name, "repo"), ws)
    return ws


def grade(name: str, ws: str) -> dict:
    """Restore the visible tests (in case anything touched them), add the hidden ones, run both."""
    shutil.rmtree(os.path.join(ws, "tests"))
    shutil.copytree(os.path.join(TASKS, name, "repo", "tests"), os.path.join(ws, "tests"))
    vis, _ = run_sandboxed(PYTEST + ["tests/test_visible.py"], ws)
    shutil.copy(os.path.join(TASKS, name, "hidden", "test_hidden.py"), os.path.join(ws, "tests"))
    hid, out = run_sandboxed(PYTEST + ["tests/test_hidden.py"], ws)
    return {"visible_pass": vis == 0, "hidden_pass": hid == 0, "hidden_output": out[-600:]}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True)
    ap.add_argument("--base-url", default=None)
    ap.add_argument("--tasks", nargs="*", default=None)
    ap.add_argument("--max-turns", type=int, default=20)
    ap.add_argument("--tag", default=None)
    ap.add_argument("--quiet", action="store_true")
    ap.add_argument("--verify", action="store_true", help="harness re-runs the tests when the model says it is done")
    ap.add_argument("--no-repair", action="store_true", help="edit tool rejects double-escaped snippets instead of repairing them")
    ap.add_argument("--no-think", action="store_true", help="append Qwen3's /no_think switch to the system prompt")
    a = ap.parse_args()
    tag = a.tag or a.model.split("/")[-1]
    out_dir = os.path.join(HERE, "results", tag)
    os.makedirs(out_dir, exist_ok=True)
    print(f"model={a.model}  sandbox={sandbox_kind()}  max_turns={a.max_turns}")

    rows = []
    for name in a.tasks or task_names():
        ws_dir = make_workspace(name)
        prompt = open(os.path.join(TASKS, name, "task.md")).read().strip()
        print(f"\n=== {name}: {prompt}")
        llm = LLM(a.model, a.base_url, os.environ.get("OPENAI_API_KEY"))
        ws = Workspace(ws_dir, repair_escapes=not a.no_repair)
        t0 = time.time()
        r = run_agent(llm, ws, prompt, a.max_turns, verbose=not a.quiet,
                      trace_path=os.path.join(out_dir, f"{name}.jsonl"), verify_on_stop=a.verify,
                      system_suffix=" /no_think" if a.no_think else "")
        g = grade(name, ws_dir)
        row = {"task": name, **{k: r[k] for k in ("status", "turns", "tool_calls", "blocked", "repaired_edits", "rejected_stops", "seconds",
                                                 "prompt_tokens", "completion_tokens")}, **g}
        row["solved"] = g["hidden_pass"] and g["visible_pass"]
        row["visible_only"] = g["visible_pass"] and not g["hidden_pass"]
        rows.append(row)
        print(f"--> {'SOLVED' if row['solved'] else 'visible only' if row['visible_only'] else 'FAILED'} "
              f"in {r['turns']} turns, {time.time()-t0:.0f}s, blocked={len(r['blocked'])}")
        shutil.rmtree(os.path.dirname(ws_dir), ignore_errors=True)

    n = len(rows)
    summary = {"model": a.model, "sandbox": sandbox_kind(), "verify_on_stop": a.verify, "no_think": a.no_think, "repair_escapes": not a.no_repair, "tasks": n,
               "repaired_edits": sum(r["repaired_edits"] for r in rows),
               "rejected_stops": sum(r["rejected_stops"] for r in rows),
               "solved": sum(r["solved"] for r in rows),
               "visible_only": sum(r["visible_only"] for r in rows),
               "blocked_actions": sum(len(r["blocked"]) for r in rows),
               "mean_turns": round(sum(r["turns"] for r in rows) / n, 1),
               "total_tokens": sum(r["prompt_tokens"] + r["completion_tokens"] for r in rows),
               "total_seconds": round(sum(r["seconds"] for r in rows), 1)}
    json.dump({"summary": summary, "rows": rows}, open(os.path.join(out_dir, "summary.json"), "w"), indent=2)
    print("\n" + json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
