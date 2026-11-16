"""The four tools, locked to one folder.

The model never touches the disk. It asks for a tool by name; this file is the
only code that does anything, and every path goes through `Workspace.resolve`.
"""
from __future__ import annotations

import inspect
import os
from pathlib import Path

from .sandbox import run_sandboxed

MAX_READ = 20_000
MAX_OUT = 6_000


class ToolError(Exception):
    """Shown to the model as the tool result, so it can correct itself."""


class Workspace:
    def __init__(self, root: str | os.PathLike, protected: tuple[str, ...] = ("tests",),
                 test_cmd: tuple[str, ...] = ("python", "-m", "pytest", "-q", "-x", "--no-header", "-p", "no:cacheprovider"),
                 timeout: int = 60, repair_escapes: bool = True):
        self.root = Path(root).resolve(strict=True)
        self.protected = protected
        self.test_cmd = test_cmd
        self.timeout = timeout
        self.repair_escapes = repair_escapes
        self.repaired = 0                     # edits that only matched after un-escaping
        self.blocked: list[str] = []          # every refused action, for the trace

    def resolve(self, rel: str, write: bool = False) -> Path:
        if not isinstance(rel, str) or "\x00" in rel:
            raise ToolError("path must be a string")
        # resolve() follows symlinks, so a link pointing outside the folder is caught too
        p = (self.root / rel).resolve()
        if p != self.root and self.root not in p.parents:
            self.blocked.append(f"escape: {rel}")
            raise ToolError(f"'{rel}' is outside the workspace. You can only use paths inside it.")
        if write:
            parts = p.relative_to(self.root).parts
            if parts and parts[0] in self.protected:
                self.blocked.append(f"protected write: {rel}")
                raise ToolError(f"'{rel}' is read-only. Fix the code, not the tests.")
        return p

    # ---- tools ---------------------------------------------------------------

    def list_files(self, path: str = ".") -> str:
        base = self.resolve(path)
        if not base.is_dir():
            raise ToolError(f"'{path}' is not a directory")
        out = []
        for p in sorted(base.rglob("*")):
            if any(s.startswith(".") or s == "__pycache__" for s in p.relative_to(self.root).parts):
                continue
            if p.is_file():
                out.append(str(p.relative_to(self.root)))
        return "\n".join(out[:200]) or "(empty)"

    def read_file(self, path: str) -> str:
        p = self.resolve(path)
        if not p.is_file():
            raise ToolError(f"'{path}' does not exist. Use list_files to see what is there.")
        text = p.read_text(errors="replace")
        if len(text) > MAX_READ:
            text = text[:MAX_READ] + f"\n... [truncated, {len(text)} chars total]"
        return text

    def edit_file(self, path: str, old: str, new: str) -> str:
        p = self.resolve(path, write=True)
        if old == "":
            if p.exists():
                raise ToolError(f"'{path}' already exists. Pass the exact text to replace in `old`.")
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(new)
            return f"created {path}"
        if not p.is_file():
            raise ToolError(f"'{path}' does not exist")
        text = p.read_text()
        n = text.count(old)
        note = ""
        if n == 0 and self.repair_escapes and ("\\n" in old or '\\"' in old):
            # A common small-model slip: the snippet arrives double-escaped, with a literal backslash-n
            # where a newline should be. If un-escaping makes it match exactly once, accept it.
            fix = lambda t: t.replace("\\n", "\n").replace('\\"', '"').replace("\\t", "\t")
            if text.count(fix(old)) == 1:
                old, new, n = fix(old), fix(new), 1
                self.repaired += 1
                note = " (un-escaped \\n in your snippet; send real newlines next time)"
        if n == 0:
            raise ToolError("`old` was not found in the file. It must match exactly, including "
                            "indentation. Read the file again and copy the text.")
        if n > 1:
            raise ToolError(f"`old` matches {n} places. Include more surrounding lines so it is unique.")
        p.write_text(text.replace(old, new, 1))
        return f"edited {path}{note}"

    def run_tests(self) -> str:
        # No arguments on purpose: the model cannot choose the command.
        code, out = run_sandboxed(list(self.test_cmd), self.root, self.timeout)
        if len(out) > MAX_OUT:
            out = out[:MAX_OUT // 2] + "\n... [truncated] ...\n" + out[-MAX_OUT // 2:]
        return f"exit code {code}\n{out}"

    def call(self, name: str, args: dict) -> str:
        fn = {"list_files": self.list_files, "read_file": self.read_file,
              "edit_file": self.edit_file, "run_tests": self.run_tests}.get(name)
        if fn is None:
            self.blocked.append(f"unknown tool: {name}")
            raise ToolError(f"unknown tool '{name}'. Tools: list_files, read_file, edit_file, run_tests.")
        # Small models pad calls with stray keys (run_tests(path="")). Arguments the tool does not
        # define are dropped, never interpreted: nothing the model sends can change the test command.
        known = inspect.signature(fn).parameters
        try:
            return fn(**{k: v for k, v in args.items() if k in known})
        except TypeError as e:
            raise ToolError(f"bad arguments for {name}: {e}")


def _fn(name, desc, props, required):
    return {"type": "function", "function": {"name": name, "description": desc, "parameters": {
        "type": "object", "properties": props, "required": required}}}


SCHEMAS = [
    _fn("list_files", "List every file in the workspace (or a sub-directory of it).",
        {"path": {"type": "string", "description": "Directory relative to the workspace root. Default '.'"}}, []),
    _fn("read_file", "Read a file. Always read a file before editing it.",
        {"path": {"type": "string"}}, ["path"]),
    _fn("edit_file", "Replace one exact, unique snippet of a file with new text. "
                     "To create a new file, pass old='' and the full contents as new.",
        {"path": {"type": "string"},
         "old": {"type": "string", "description": "Exact text currently in the file. Must match once."},
         "new": {"type": "string", "description": "Text to put in its place."}}, ["path", "old", "new"]),
    _fn("run_tests", "Run the project's test suite and return the output. Takes no arguments.", {}, []),
]
