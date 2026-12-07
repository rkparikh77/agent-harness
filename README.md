# agent-harness: Sandboxed LLM Coding-Agent Harness with Verification Gate

**Agentic AI infrastructure in about 375 lines of Python: a tool-calling agent loop for local open-weight LLMs, OS-level sandboxing, and a hidden-test evaluation benchmark that measures whether the agent actually fixed the bug.**

A coding agent in about 375 lines of Python: a model, four tools and a loop, plus the parts a real harness needs and a toy one skips. It runs on local open-weight models, sandboxes the code the agent writes, and is graded on tests the agent never sees.

```text
The task: "A failed transfer still takes money out of the sender's account. Fix it."   (gpt-oss-20b)

[1] → run_tests()                      exit code 1   ..F   test_failed_deposit_refunds_sender
[2] → list_files()                     bank.py, tests/test_visible.py
[3] → read_file(path='bank.py')        class InsufficientFunds(Exception): ...
[4] → edit_file(path='bank.py', ...)   edited bank.py
[5] model: (stops without re-running the tests)
    harness: tests still fail, sending it back
[6] → edit_file(path='bank.py', ...)   edited bank.py
[7] → run_tests()                      exit code 0   ...
[8] model: "now catches InsufficientFunds separately to avoid unintended refunds ... All tests pass."
```

That is a real trace (`results/gpt-oss-20b-verify/bank_transfer.jsonl`). At step 5 the model declared victory with a fix that broke a different test. The harness checked for itself and sent it back.

## Highlights

- **Verification gate:** re-runs the tests when the model claims success, lifting gpt-oss-20b from 6/8 to 7/8 tasks solved on hidden-test bug-fix tasks.
- **Security:** path jail plus OS-level sandbox for every command the agent writes.
- **Evaluation harness:** tasks graded by tests the agent never sees, with full JSONL traces.

## Results

Eight small repos, each with one real bug and a failing test. A task counts as **solved** only if a second set of hidden tests passes too. **Visible only** means the agent got its own test run green but the hidden tests still fail: it fixed the symptom, not the bug.

| Model (local, open weights) | Stop gate | Escape repair | Solved | Visible only | Mean turns | Time for all 8 |
|---|---|---|---|---|---|---|
| gpt-oss-20b | off | on | 6 / 8 | 1 | 5.4 | 50 s |
| **gpt-oss-20b** | **on** | on | **7 / 8** | 1 | 5.6 | 50 s |
| Qwen3-14B (4-bit, no thinking) | on | off | 3 / 8 | 2 | 10.9 | 342 s |
| Qwen3-14B (4-bit, no thinking) | on | on | 4 / 8 | 3 | 8.5 | 245 s |
| Qwen3-0.6B | on | on | 0 / 8 | 0 | 3.0 | 18 s |

What the harness features did:

- **Stop gate (6 to 7 of 8).** When the model says it is done, the harness runs the tests itself. If they fail, the output goes back as a new message and the loop continues. It caught one false "done" for gpt-oss-20b and turned a failure into a solve.
- **Hidden tests caught what the gate cannot.** On `lru_cache` every model that produced a fix made reads refresh an entry but not writes. The visible test passes. The hidden test for writes fails. Without hidden tests gpt-oss-20b would have scored 8 of 8.
- **Escape repair (3 to 4 of 8 for Qwen3-14B).** Qwen kept sending edits with a literal `\n` where a newline belonged, so the exact-match edit tool rejected the same edit six times in one task. The edit tool now accepts a snippet if un-escaping it produces exactly one match, and tells the model what it did. That cut tokens by a third as well.
- **Qwen3-0.6B never called a tool.** It restated the task as its answer on every problem. The gate rejected it twice per task and then let the run end. A harness cannot make up for a model that does not act.

Per task:

| Task | gpt-oss-20b | gpt-oss-20b + gate | Qwen3-14B + gate | Qwen3-14B + gate + repair |
|---|---|---|---|---|
| bank_transfer | failed | solved | failed | visible only |
| calculator | solved | solved | failed | failed |
| cart_discount | solved | solved | solved | solved |
| intervals | solved | solved | visible only | visible only |
| leap_year | solved | solved | solved | solved |
| lru_cache | visible only | visible only | visible only | visible only |
| pagination | solved | solved | failed | solved |
| word_stats | solved | solved | solved | solved |

## How it works

The model cannot touch files. It asks for a tool by name, the harness runs it and returns the result, and that repeats until the model answers without asking for a tool.

Four tools (`harness/tools.py`):

| Tool | What it does |
|---|---|
| `list_files` | List files in the workspace |
| `read_file` | Read one file |
| `edit_file` | Replace one exact, unique snippet (or create a file) |
| `run_tests` | Run the test suite. Takes no arguments. |

## What keeps it safe

1. **Path jail.** Every path is resolved (symlinks included) and must stay inside the workspace. `../secret.txt`, `/etc/passwd`, `~/.ssh/id_rsa` and a symlink pointing outside are all refused.
2. **No command of the model's choosing.** `run_tests` has no parameters. There is no shell tool. Extra arguments a model invents are dropped, never interpreted.
3. **Read-only tests.** Writes under `tests/` are refused, so the agent cannot make a test pass by editing it or by adding a `conftest.py`.
4. **OS sandbox for the test process.** The three rules above constrain the model. They do nothing about the code the model wrote: once it can edit a file and run the tests, it can execute anything. So the test process runs under `sandbox-exec` on macOS (or `bubblewrap` on Linux) with no network and no writes outside the workspace. A test in this repo writes a malicious file, runs it, and checks that the write and the network connection both fail.
5. **Limits.** A turn cap, a test timeout, truncated tool output, and a stripped environment for the test process.

Two more things that came from watching it fail:

- **A cut-off reply is not "done".** Qwen3 with thinking on sometimes spends its whole token budget reasoning and returns nothing. The loop used to read the empty reply as "finished". It now checks the finish reason and asks again.
- **Tool calls arrive in different dialects.** gpt-oss emits "harmony" channels and Qwen emits `<tool_call>` tags; the local server passed both through as plain text. `harness/llm.py` parses both, so the loop only ever sees `{name, arguments}`.

## Run it

```bash
pip install -r requirements.txt
python -m pytest tests -q          # 27 tests of the harness itself; no model needed

# serve a local model (Apple silicon), or point --base-url at any OpenAI-compatible endpoint
pip install mlx-lm
python -m mlx_lm server --port 8080 --chat-template-args '{"reasoning_effort":"low"}'

python run.py --model mlx-community/gpt-oss-20b-MXFP4-Q8 --base-url http://localhost:8080/v1 \
              --repo tasks/cart_discount/repo --verify \
              --task "The shopping cart total is wrong when a discount code is used. Fix it."

sh run_bench_all.sh                # every row in the table above
python report.py
```

`run.py` works on a copy of the folder unless you pass `--in-place`. For a hosted model, set `OPENAI_API_KEY` and drop `--base-url`.

## Caveats

- **Eight tasks is a small benchmark.** One task is 12.5 points. The differences here are single tasks, each explained above by its trace, not statistics.
- **One run per configuration**, at temperature 0. Local inference is not perfectly deterministic, so a rerun can flip a borderline task.
- **I wrote the tasks**, so they reflect bugs I thought of. They are short, single-bug Python files, nothing like a real codebase.
- **No hosted model was tested.** I had no API key for one. The client is OpenAI-compatible, so it should work, but I have not run it.
- The sandbox profile blocks network and outside writes. It does not hide the rest of the disk from reads; `sandbox-exec` is also deprecated by Apple, though it still ships with macOS.
- Qwen3-14B was run with thinking off (`/no_think`), because with thinking on it took minutes per turn on my laptop. It may do better with it on.

## Files

| Path | What it is |
|---|---|
| `harness/tools.py` | The four tools and the path jail |
| `harness/sandbox.py` | OS-level sandbox for the test process |
| `harness/loop.py` | The agent loop, stop gate, trace logging |
| `harness/llm.py` | OpenAI-compatible client and tool-call parsing |
| `bench.py`, `report.py` | Benchmark runner and results table |
| `tasks/` | The 8 buggy repos with visible and hidden tests (`make_tasks.py` regenerates them) |
| `tests/test_harness.py` | Tests for the jail, the sandbox, the loop, and that every task is buggy as shipped and fixable |
| `results/` | Full JSONL traces of every run |

## Resume line

Built a sandboxed coding-agent harness in Python (tool loop, path jail, OS-level sandbox, hidden-test grading) and benchmarked local LLMs on 8 bug-fix tasks; a harness-side verification gate raised gpt-oss-20b from 6/8 to 7/8 solved.

Project idea from Volkan's "5 ML Projects I'd Build If I Was Actually Cracked". Further reading: [How to Build an Agent](https://ampcode.com/how-to-build-an-agent) (Thorsten Ball) and Anthropic's [Building Effective Agents](https://www.anthropic.com/engineering/building-effective-agents).
