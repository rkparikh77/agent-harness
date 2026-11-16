"""The agent loop: send the conversation, run the tool it asks for, repeat."""
from __future__ import annotations

import json
import time

from .llm import LLM
from .tools import SCHEMAS, ToolError, Workspace

SYSTEM = """You are a coding agent working inside one project folder.
You cannot see or change files yourself. Use the tools: list_files, read_file, edit_file, run_tests.

How to work:
1. Run the tests first to see what fails.
2. Read the failing test and the code it exercises before changing anything.
3. Fix the bug in the source code. The tests are read-only and are correct.
4. Run the tests again. Only stop when they pass.
When the tests pass, reply with a one-paragraph summary of the bug and your fix, and call no tool."""

DIM, CYAN, YELLOW, RED, GREEN, END = "\033[2m", "\033[36m", "\033[33m", "\033[31m", "\033[32m", "\033[0m"


def _short(s: str, n: int = 300) -> str:
    s = s.strip()
    return s if len(s) <= n else s[:n] + f"… [{len(s)} chars]"


def run_agent(llm: LLM, ws: Workspace, task: str, max_turns: int = 20, verbose: bool = True,
              trace_path: str | None = None, verify_on_stop: bool = False, max_rejections: int = 2,
              system_suffix: str = "") -> dict:
    """verify_on_stop: don't take the model's word for it. When it says it is done, the harness
    runs the tests itself, and if they fail the output goes back as a new message and the loop continues."""
    messages = [{"role": "system", "content": SYSTEM + system_suffix}, {"role": "user", "content": task}]
    trace, n_calls, rejections, t0 = [], 0, 0, time.time()
    status, final = "max_turns", ""

    def log(event: dict):
        trace.append({"t": round(time.time() - t0, 2), **event})

    for turn in range(1, max_turns + 1):
        try:
            text, calls = llm.chat(messages, SCHEMAS)
        except Exception as e:                       # endpoint error: stop cleanly, keep the trace
            status, final = "llm_error", repr(e)
            log({"turn": turn, "error": repr(e)})
            break
        log({"turn": turn, "assistant": text, "calls": calls})
        if verbose and text:
            print(f"{DIM}[{turn}] {_short(text, 500)}{END}")

        if not calls and getattr(llm, "truncated", False):
            # The reply hit the token limit (usually mid-reasoning). That is not "done": say so and go on.
            log({"turn": turn, "gate": "truncated"})
            if verbose:
                print(f"{YELLOW}[{turn}] harness: reply was cut off, asking again{END}")
            messages.append({"role": "assistant", "content": text or "(cut off)"})
            messages.append({"role": "user", "content": "Your last reply was cut off before you called a tool. "
                             "Think briefly, then call exactly one tool."})
            continue

        if not calls:                                # no tool requested -> the model says it is done
            if verify_on_stop and rejections < max_rejections:
                result = ws.run_tests()
                if not result.startswith("exit code 0"):
                    rejections += 1
                    log({"turn": turn, "gate": "rejected", "result": result})
                    if verbose:
                        print(f"{YELLOW}[{turn}] harness: tests still fail, sending it back{END}")
                    messages.append({"role": "assistant", "content": text or "Done."})
                    messages.append({"role": "user", "content": "You stopped, but I ran the tests and they do not pass:\n\n"
                                     + result + "\n\nKeep going. Re-run the tests yourself before you finish."})
                    continue
            status, final = "done", text
            break

        messages.append({"role": "assistant", "content": text or None, "tool_calls": [
            {"id": c["id"], "type": "function", "function": {
                "name": c["name"], "arguments": c["arguments"] if isinstance(c["arguments"], str)
                else json.dumps(c["arguments"])}} for c in calls]})
        for c in calls:
            n_calls += 1
            try:
                if not isinstance(c["arguments"], dict):
                    raise ToolError("arguments were not valid JSON. Send a JSON object.")
                result, ok = ws.call(c["name"], c["arguments"]), True
            except ToolError as e:
                result, ok = f"ERROR: {e}", False
            log({"turn": turn, "tool": c["name"], "args": c["arguments"], "ok": ok, "result": result})
            if verbose:
                a = c["arguments"] if isinstance(c["arguments"], dict) else {}
                shown = ", ".join(f"{k}={_short(repr(v), 60)}" for k, v in a.items())
                print(f"{CYAN}[{turn}] → {c['name']}({shown}){END}")
                print(f"{GREEN if ok else RED}      {_short(result).replace(chr(10), chr(10) + '      ')}{END}")
            messages.append({"role": "tool", "tool_call_id": c["id"], "content": result})
    else:
        if verbose:
            print(f"{YELLOW}stopped: hit the {max_turns}-turn limit{END}")

    out = {"status": status, "final": final, "turns": turn, "tool_calls": n_calls,
           "blocked": list(ws.blocked), "repaired_edits": getattr(ws, "repaired", 0), "rejected_stops": rejections, "seconds": round(time.time() - t0, 1),
           "prompt_tokens": llm.prompt_tokens, "completion_tokens": llm.completion_tokens}
    if trace_path:
        with open(trace_path, "w") as f:
            for e in trace:
                f.write(json.dumps(e) + "\n")
            f.write(json.dumps({"summary": out}) + "\n")
    return out
