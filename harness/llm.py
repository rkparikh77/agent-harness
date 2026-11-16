"""Talk to any OpenAI-compatible chat endpoint (OpenAI, mlx_lm.server, Ollama, vLLM...).

Local models don't always return clean `tool_calls`. Sometimes the call comes
back as text, e.g. <tool_call>{"name": ..., "arguments": {...}}</tool_call>.
`parse_text_calls` recovers those so a small model isn't failed on formatting.
"""
from __future__ import annotations

import json
import re
import uuid

from openai import OpenAI

_TAG = re.compile(r"<tool_call>\s*(\{.*?\})\s*</tool_call>", re.S)
_THINK = re.compile(r"<think>.*?</think>", re.S)
_HARMONY_CALL = re.compile(r"to=functions\.([\w-]+)[^<]*(?:<\|constrain\|>\w+)?<\|message\|>(.*?)(?=<\|call\|>|<\|end\|>|<\|start\|>|$)", re.S)
_HARMONY_FINAL = re.compile(r"<\|channel\|>final<\|message\|>(.*?)(?=<\|end\|>|<\|return\|>|<\|start\|>|$)", re.S)


def parse_text_calls(text: str) -> list[dict]:
    calls = []
    for m in _TAG.finditer(text or ""):                      # Qwen / Hermes style
        try:
            d = json.loads(m.group(1))
            calls.append({"id": "call_" + uuid.uuid4().hex[:8], "name": d["name"],
                          "arguments": d.get("arguments") or d.get("parameters") or {}})
        except (json.JSONDecodeError, KeyError):
            continue
    for m in _HARMONY_CALL.finditer(text or ""):             # gpt-oss "harmony" style
        body = m.group(2).strip()
        try:
            args = json.loads(body) if body else {}
        except json.JSONDecodeError:
            args = body                                      # reported back to the model as invalid JSON
        calls.append({"id": "call_" + uuid.uuid4().hex[:8], "name": m.group(1), "arguments": args})
    return calls


def visible_text(text: str) -> str:
    """Drop hidden reasoning: <think> blocks and every harmony channel except `final`."""
    text = _THINK.sub("", text or "")
    if "<|channel|>" in text:
        text = "\n".join(m.group(1) for m in _HARMONY_FINAL.finditer(text))
    return text.strip()


class LLM:
    def __init__(self, model: str, base_url: str | None = None, api_key: str | None = None,
                 temperature: float = 0.0, max_tokens: int = 4096):
        self.client = OpenAI(base_url=base_url, api_key=api_key or "not-needed", timeout=600)
        self.model, self.temperature, self.max_tokens = model, temperature, max_tokens
        self.prompt_tokens = self.completion_tokens = 0
        self.truncated = False        # did the last reply hit the token limit?

    def chat(self, messages: list[dict], tools: list[dict]) -> tuple[str, list[dict]]:
        """Returns (text, tool_calls) where each call is {id, name, arguments: dict | str}."""
        r = self.client.chat.completions.create(model=self.model, messages=messages, tools=tools,
                                                temperature=self.temperature, max_tokens=self.max_tokens)
        if r.usage:
            self.prompt_tokens += r.usage.prompt_tokens or 0
            self.completion_tokens += r.usage.completion_tokens or 0
        msg = r.choices[0].message
        self.truncated = r.choices[0].finish_reason == "length"
        text = msg.content or ""
        calls = []
        for tc in msg.tool_calls or []:
            args = tc.function.arguments
            if isinstance(args, str):
                try:
                    args = json.loads(args) if args.strip() else {}
                except json.JSONDecodeError:
                    pass                      # left as a string; the loop reports it to the model
            calls.append({"id": tc.id or "call_" + uuid.uuid4().hex[:8], "name": tc.function.name, "arguments": args})
        if not calls:
            calls = parse_text_calls(text)
        return visible_text(text), calls
