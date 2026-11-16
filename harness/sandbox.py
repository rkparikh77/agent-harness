"""Run the test command inside an OS-level sandbox.

Path checks in tools.py stop the *model* from reaching outside the folder. They
do nothing about the *code the model wrote*: once the agent can edit a file and
run the tests, it can execute anything. So the test process itself is confined:

  macOS  - sandbox-exec profile: no network, writes only inside the workspace
  Linux  - bubblewrap if installed (read-only root, no network)
  else   - plain subprocess with a stripped environment and a timeout
"""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

PROFILE = """(version 1)
(allow default)
(deny network*)
(deny file-write*)
(allow file-write* (subpath "{root}") (literal "/dev/null") (literal "/dev/dtracehelper"))
"""


def sandbox_kind() -> str:
    if sys.platform == "darwin" and shutil.which("sandbox-exec"):
        return "sandbox-exec"
    if sys.platform.startswith("linux") and shutil.which("bwrap"):
        return "bwrap"
    return "none"


def run_sandboxed(cmd: list[str], root: Path, timeout: int = 60) -> tuple[int, str]:
    root = Path(root).resolve()
    if cmd[0] == "python":
        cmd = [sys.executable] + cmd[1:]
    kind = sandbox_kind()
    if kind == "sandbox-exec":
        cmd = ["sandbox-exec", "-p", PROFILE.format(root=root)] + cmd
    elif kind == "bwrap":
        cmd = ["bwrap", "--ro-bind", "/", "/", "--bind", str(root), str(root), "--dev", "/dev",
               "--proc", "/proc", "--unshare-net", "--die-with-parent", "--chdir", str(root)] + cmd
    env = {"PATH": os.environ.get("PATH", ""), "HOME": str(root), "TMPDIR": str(root / ".tmp"),
           "PYTHONDONTWRITEBYTECODE": "1", "PYTHONPATH": str(root), "LANG": "C.UTF-8"}
    (root / ".tmp").mkdir(exist_ok=True)
    try:
        r = subprocess.run(cmd, cwd=root, env=env, capture_output=True, text=True, timeout=timeout)
        return r.returncode, (r.stdout + r.stderr).strip()
    except subprocess.TimeoutExpired:
        return 124, f"timed out after {timeout}s (infinite loop?)"
