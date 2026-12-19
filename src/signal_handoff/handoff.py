"""Clean technical context handoff generator for T3 Code and coding CLIs.

Summarizes transcripts (plain text, Markdown, or JSONL) into a compact,
actionable engineering brief using:
- local: deterministic offline extractor (default, zero network/API keys)
- openai-compat: any cheap OpenAI-compatible chat completions endpoint
- cli: any user-specified local CLI command (argv list, never shell=True)

Preserves technical facts, file paths, commands, open next steps, and genuine
security/safety/authorization constraints. Drops greetings, repetitive status
chatter, and filler prose. Does NOT attempt to rephrase or disguise disallowed
requests to evade model safety rules.
"""

from __future__ import annotations

import json
import os
import re
import shlex
import subprocess
import urllib.request
from pathlib import Path
from typing import Iterable


HANDOFF_SYSTEM_PROMPT = """You are a concise engineering handoff summarizer.

Convert the provided session transcript into a compact Markdown handoff brief for the next coding session.

Include these sections (omit empty ones):
- ## Goal
- ## Current State
- ## Key Decisions
- ## Files & Symbols
- ## Commands & Verification
- ## Open Next Steps
- ## Constraints & Boundaries

Rules:
- Keep concrete technical facts, paths, errors, and exact identifiers.
- Remove greetings, filler prose, repetitive status chatter, and redundant meta-commentary.
- Preserve any genuine safety, security, or authorization constraints stated in the transcript.
- Never rewrite, obscure, or launder disallowed requests to bypass safety rules.
- Be brief and objective.
"""

_NOISE_PATTERNS = (
    re.compile(r"^(hi|hello|hey|thanks|thank you|sure|of course|certainly|got it|okay|ok|sounds good)[!.,\s]*$", re.IGNORECASE),
    re.compile(r"^(as an ai( language model)?|i'm happy to help|let me know if you need anything else)\b", re.IGNORECASE),
    re.compile(r"^(great question|awesome|no problem|you're welcome)[!.,\s]*$", re.IGNORECASE),
)

_CONSTRAINT_PATTERN = re.compile(
    r"\b(must not|do not|never|permission|authoriz|credential|secret|token|security|safety|constraint|boundary|cannot|refused)\b",
    re.IGNORECASE,
)

_PATH_PATTERN = re.compile(
    r"(?:[A-Za-z]:\\|/)?(?:[\w.-]+[/\\])+[\w.-]+\.\w+(?::\d+)?|\b[\w.-]+\.(?:py|ts|tsx|js|jsx|rs|go|md|toml|json|ya?ml|sh|ps1)\b"
)

_CMD_PATTERN = re.compile(
    r"^\s*(?:\$|>\s*)?(git|pytest|python|python3|node|npm|pnpm|yarn|uv|cargo|go|make|signal-handoff|claude|codex|opencode|agy)\b.+",
    re.IGNORECASE,
)

_DECISION_PATTERN = re.compile(
    r"\b(decided|switched to|using|use|chose|kept|removed|added|created|updated|fixed|implemented|configured)\b",
    re.IGNORECASE,
)

_TODO_PATTERN = re.compile(
    r"\b(todo|next step|next:|remaining|still need|pending|follow[- ]up|blocked on)\b",
    re.IGNORECASE,
)


def load_transcript_text(raw: str) -> str:
    """Parse plain text, Markdown, or JSONL chat logs into normalized lines."""
    stripped = raw.strip()
    if not stripped:
        return ""

    lines = stripped.splitlines()
    parsed_entries: list[str] = []
    json_lines = 0

    for line in lines:
        s = line.strip()
        if not s:
            continue
        if s.startswith("{") and s.endswith("}"):
            try:
                obj = json.loads(s)
            except json.JSONDecodeError:
                parsed_entries.append(s)
                continue
            if isinstance(obj, dict):
                json_lines += 1
                role = obj.get("role") or obj.get("type") or "entry"
                content = obj.get("content") or obj.get("text") or obj.get("message") or ""
                if isinstance(content, list):
                    parts = []
                    for item in content:
                        if isinstance(item, dict) and isinstance(item.get("text"), str):
                            parts.append(item["text"])
                        elif isinstance(item, str):
                            parts.append(item)
                    content = " ".join(parts)
                if isinstance(content, str) and content.strip():
                    parsed_entries.append(f"{role}: {content.strip()}")
                continue
        parsed_entries.append(s)

    if json_lines > 0:
        return "\n".join(parsed_entries)
    return "\n".join(lines)


def _dedupe(items: Iterable[str], limit: int = 12) -> list[str]:
    seen: set[str] = set()
    out: list[str] = []
    for item in items:
        clean = re.sub(r"\s+", " ", item).strip()
        key = clean.lower()
        if not clean or key in seen:
            continue
        seen.add(key)
        out.append(clean)
        if len(out) >= limit:
            break
    return out


def _is_noise(line: str) -> bool:
    stripped = re.sub(r"^(user|assistant|system|entry)\s*:\s*", "", line, flags=re.IGNORECASE).strip()
    if not stripped:
        return True
    return any(p.search(stripped) for p in _NOISE_PATTERNS)


def summarize_local(raw_text: str, *, max_chars: int = 4000) -> str:
    """Deterministic offline technical handoff extractor."""
    normalized = load_transcript_text(raw_text)
    if not normalized:
        return "## Goal\n\n(No transcript content provided.)\n"

    goal_lines: list[str] = []
    decisions: list[str] = []
    files: list[str] = []
    commands: list[str] = []
    next_steps: list[str] = []
    constraints: list[str] = []

    for raw_line in normalized.splitlines():
        line = raw_line.strip()
        if not line or _is_noise(line):
            continue

        body = re.sub(r"^(user|assistant|system|entry)\s*:\s*", "", line, flags=re.IGNORECASE).strip()
        if not body:
            continue

        if raw_line.lower().startswith("user:") and not goal_lines:
            goal_lines.append(body[:280])
        elif not goal_lines and len(body) > 12 and not body.startswith(("#", "`")):
            goal_lines.append(body[:280])

        for match in _PATH_PATTERN.findall(body):
            files.append(match)

        cmd_match = _CMD_PATTERN.match(body.strip("` "))
        if cmd_match:
            commands.append(cmd_match.group(0)[:200])

        if _CONSTRAINT_PATTERN.search(body):
            constraints.append(body[:280])

        if _TODO_PATTERN.search(body):
            next_steps.append(body[:280])
        elif _DECISION_PATTERN.search(body) and not _CONSTRAINT_PATTERN.search(body):
            decisions.append(body[:280])

    sections: list[str] = []
    if goal_lines:
        sections.append("## Goal\n" + "\n".join(f"- {x}" for x in _dedupe(goal_lines, 3)))
    if decisions:
        sections.append("## Key Decisions\n" + "\n".join(f"- {x}" for x in _dedupe(decisions, 10)))
    if files:
        sections.append("## Files & Symbols\n" + "\n".join(f"- `{x}`" for x in _dedupe(files, 16)))
    if commands:
        sections.append("## Commands & Verification\n" + "\n".join(f"- `{x}`" for x in _dedupe(commands, 10)))
    if next_steps:
        sections.append("## Open Next Steps\n" + "\n".join(f"- {x}" for x in _dedupe(next_steps, 8)))
    if constraints:
        sections.append("## Constraints & Boundaries\n" + "\n".join(f"- {x}" for x in _dedupe(constraints, 8)))

    if not sections:
        sections.append("## Current State\n- No structured technical items extracted.")

    output = "\n\n".join(sections).strip() + "\n"
    if len(output) > max_chars:
        output = output[: max_chars - 24].rstrip() + "\n\n...(truncated)...\n"
    return output


def summarize_openai_compat(
    raw_text: str,
    *,
    api_url: str | None = None,
    api_key: str | None = None,
    model: str | None = None,
    timeout: int = 60,
) -> str:
    """Summarize via an OpenAI-compatible chat completions endpoint."""
    base_url = (api_url or os.environ.get("SIGNAL_HANDOFF_API_URL") or "").rstrip("/")
    key = api_key or os.environ.get("SIGNAL_HANDOFF_API_KEY") or ""
    chosen_model = model or os.environ.get("SIGNAL_HANDOFF_MODEL") or ""

    if not base_url or not chosen_model:
        raise ValueError(
            "Set --api-url / SIGNAL_HANDOFF_API_URL and --model / SIGNAL_HANDOFF_MODEL "
            "for provider 'openai-compat'."
        )

    endpoint = base_url if base_url.endswith("/chat/completions") else f"{base_url}/chat/completions"
    transcript = load_transcript_text(raw_text)
    payload = {
        "model": chosen_model,
        "temperature": 0.1,
        "messages": [
            {"role": "system", "content": HANDOFF_SYSTEM_PROMPT},
            {"role": "user", "content": transcript},
        ],
    }
    headers = {"Content-Type": "application/json"}
    if key:
        headers["Authorization"] = f"Bearer {key}"

    req = urllib.request.Request(
        endpoint,
        data=json.dumps(payload).encode("utf-8"),
        headers=headers,
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        data = json.loads(resp.read().decode("utf-8"))

    content = data["choices"][0]["message"]["content"]
    return content.strip() + "\n"


def summarize_cli(raw_text: str, *, cli_command: str, timeout: int = 120) -> str:
    """Pipe system prompt + transcript to a local CLI command (no shell=True)."""
    raw_argv = shlex.split(cli_command, posix=(os.name != "nt"))
    argv = [
        arg[1:-1] if len(arg) >= 2 and arg[0] == arg[-1] and arg[0] in ('"', "'") else arg
        for arg in raw_argv
    ]
    if not argv:
        raise ValueError("--cli-command must not be empty.")

    transcript = load_transcript_text(raw_text)
    prompt = f"{HANDOFF_SYSTEM_PROMPT}\n---\nTRANSCRIPT:\n{transcript}\n"

    proc = subprocess.run(
        argv,
        input=prompt,
        text=True,
        capture_output=True,
        timeout=timeout,
        check=False,
    )
    if proc.returncode != 0:
        err = proc.stderr.strip() or proc.stdout.strip() or f"exit code {proc.returncode}"
        raise RuntimeError(f"CLI summarizer failed: {err}")

    return proc.stdout.strip() + "\n"


def generate_handoff(
    raw_text: str,
    *,
    provider: str = "local",
    api_url: str | None = None,
    api_key: str | None = None,
    model: str | None = None,
    cli_command: str | None = None,
    max_chars: int = 4000,
) -> str:
    if provider == "local":
        return summarize_local(raw_text, max_chars=max_chars)
    if provider == "openai-compat":
        return summarize_openai_compat(raw_text, api_url=api_url, api_key=api_key, model=model)
    if provider == "cli":
        if not cli_command:
            raise ValueError("Pass --cli-command when using provider 'cli'.")
        return summarize_cli(raw_text, cli_command=cli_command)
    raise ValueError(f"Unsupported provider: {provider!r} (expected local, openai-compat, or cli)")
