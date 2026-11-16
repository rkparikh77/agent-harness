"""Point the agent at a folder with a failing test and watch it work.

    python run.py --model mlx-community/Qwen3-14B-4bit --base-url http://localhost:8080/v1 \\
                  --repo tasks/cart_discount/repo --task "The cart total is wrong with a discount."

The folder is copied first, so the original is never modified. Pass --in-place to edit it directly.
"""
import argparse
import os
import shutil
import tempfile

from harness.llm import LLM
from harness.loop import run_agent
from harness.tools import Workspace

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True)
    ap.add_argument("--base-url", default=None)
    ap.add_argument("--repo", required=True)
    ap.add_argument("--task", default="The tests are failing. Find the bug and fix it.")
    ap.add_argument("--max-turns", type=int, default=20)
    ap.add_argument("--in-place", action="store_true")
    ap.add_argument("--trace", default=None)
    ap.add_argument("--verify", action="store_true", help="harness re-runs the tests when the model says it is done")
    ap.add_argument("--no-think", action="store_true", help="append Qwen3's /no_think switch to the system prompt")
    a = ap.parse_args()

    repo = a.repo
    if not a.in_place:
        repo = os.path.join(tempfile.mkdtemp(prefix="agent-"), "repo")
        shutil.copytree(a.repo, repo)
        print(f"working on a copy: {repo}")
    r = run_agent(LLM(a.model, a.base_url, os.environ.get("OPENAI_API_KEY")), Workspace(repo),
                  a.task, a.max_turns, trace_path=a.trace, verify_on_stop=a.verify,
                      system_suffix=" /no_think" if a.no_think else "")
    print(f"\n{r['status']} after {r['turns']} turns, {r['tool_calls']} tool calls, "
          f"{r['prompt_tokens'] + r['completion_tokens']} tokens, {len(r['blocked'])} blocked actions")
    if r["final"]:
        print(r["final"])
