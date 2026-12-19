"""T3 Code thread handoff integration via the documented `t3 thread` CLI.

Uses only documented CLI commands verified from `t3 thread --help`:
- `t3 thread list --project <project> --json`
- `t3 thread show <thread> --messages <n> --json`
- `t3 thread start <project> - --title <title> [--provider <p>] [--model <m>]`
"""

from __future__ import annotations

import json
import shutil
import subprocess
from typing import Any


def _find_t3_exe() -> str:
    exe = shutil.which("t3") or shutil.which("t3.cmd")
    if not exe:
        raise FileNotFoundError("`t3` CLI not found on PATH. Install or add T3 Code CLI to PATH.")
    return exe


def _run_t3_json(args: list[str], *, timeout: int = 30) -> Any:
    exe = _find_t3_exe()
    proc = subprocess.run(
        [exe, *args],
        text=True,
        capture_output=True,
        timeout=timeout,
        check=False,
    )
    if proc.returncode != 0:
        err = proc.stderr.strip() or proc.stdout.strip() or f"exit code {proc.returncode}"
        raise RuntimeError(f"`t3 {' '.join(args)}` failed: {err}")
    raw = proc.stdout.strip()
    if not raw:
        return {}
    return json.loads(raw)


def list_threads(project: str = ".", *, base_dir: str | None = None) -> list[dict[str, Any]]:
    args = ["thread", "list", "--project", project, "--json"]
    if base_dir:
        args.extend(["--base-dir", base_dir])
    data = _run_t3_json(args)
    if isinstance(data, list):
        return [item for item in data if isinstance(item, dict)]
    if isinstance(data, dict):
        for key in ("threads", "items", "data"):
            val = data.get(key)
            if isinstance(val, list):
                return [item for item in val if isinstance(item, dict)]
    return []


def show_thread(thread_id: str, *, messages: int = 40, base_dir: str | None = None) -> dict[str, Any]:
    args = ["thread", "show", thread_id, "--messages", str(messages), "--json"]
    if base_dir:
        args.extend(["--base-dir", base_dir])
    data = _run_t3_json(args)
    return data if isinstance(data, dict) else {"messages": data}


def _extract_message_text(msg: dict[str, Any]) -> str:
    for key in ("content", "text", "message", "body"):
        val = msg.get(key)
        if isinstance(val, str) and val.strip():
            return val.strip()
        if isinstance(val, list):
            parts: list[str] = []
            for item in val:
                if isinstance(item, str) and item.strip():
                    parts.append(item.strip())
                elif isinstance(item, dict) and isinstance(item.get("text"), str):
                    parts.append(item["text"].strip())
            if parts:
                return " ".join(parts)
    return ""


def thread_payload_to_transcript(payload: dict[str, Any]) -> str:
    """Convert `t3 thread show --json` output into normalized `role: text` lines."""
    messages = payload.get("messages")
    if not isinstance(messages, list):
        thread_obj = payload.get("thread")
        if isinstance(thread_obj, dict) and isinstance(thread_obj.get("messages"), list):
            messages = thread_obj["messages"]
        else:
            messages = []

    lines: list[str] = []
    for item in messages:
        if not isinstance(item, dict):
            continue
        role = str(item.get("role") or item.get("sender") or item.get("author") or "entry").lower()
        text = _extract_message_text(item)
        if text:
            lines.append(f"{role}: {text}")
    return "\n".join(lines)


def pick_latest_thread_id(threads: list[dict[str, Any]]) -> str:
    for item in threads:
        tid = item.get("id") or item.get("threadId")
        if isinstance(tid, str) and tid.strip():
            return tid.strip()
    raise ValueError("No T3 Code threads found for the specified project.")


def start_handoff_thread(
    handoff_text: str,
    *,
    project: str = ".",
    title: str = "Clean Handoff",
    provider: str | None = None,
    model: str | None = None,
    base_dir: str | None = None,
    timeout: int = 60,
) -> str:
    exe = _find_t3_exe()
    args = ["thread", "start", project, "-", "--title", title]
    if base_dir:
        args.extend(["--base-dir", base_dir])
    if provider and model:
        args.extend(["--provider", provider, "--model", model])
    elif provider or model:
        raise ValueError("Pass both --target-provider and --target-model together (required by `t3 thread start`).")

    proc = subprocess.run(
        [exe, *args],
        input=handoff_text,
        text=True,
        capture_output=True,
        timeout=timeout,
        check=False,
    )
    if proc.returncode != 0:
        err = proc.stderr.strip() or proc.stdout.strip() or f"exit code {proc.returncode}"
        raise RuntimeError(f"`t3 thread start` failed: {err}")
    return proc.stdout.strip()
