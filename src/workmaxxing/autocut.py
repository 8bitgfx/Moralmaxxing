"""What `workmaxxing on` cuts by itself around the prompt, and `off` puts back.

Off: claude.ai connectors and built-in extras with no use in the local transcripts.
On demand: artifacts, and the user's own MCP servers. They keep working, but load only when needed.
Plugins, project servers and anything the user brought back with `budget --on` are left alone.
"""

from __future__ import annotations

import json
from pathlib import Path
import time
from typing import Any

from .context import ARTIFACTS, ARTIFACTS_OFF, TOOLS, _context, count_uses, make_lazy, switch, transcripts, unmake_lazy, uses_of

MIN_DAYS = 14  # with less history, "never used" only means "new here"
MIN_TRANSCRIPTS = 20


def _state_path(home: Path) -> Path:
    return home / ".workmaxxing" / "cuts.json"


def load_state(home: Path) -> dict[str, list[str]]:
    path = _state_path(home)
    data: dict[str, Any] = json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}
    return {key: list(data.get(key, [])) for key in ("off", "lazy", "keep")}


def _save_state(home: Path, state: dict[str, list[str]]) -> None:
    path = _state_path(home)
    if any(state.values()):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(state, indent=2) + "\n", encoding="utf-8")
    else:
        path.unlink(missing_ok=True)


def remember(home: Path, *, off: list[str], on: list[str]) -> None:
    """The user switched these everywhere by hand, so `on` must not decide otherwise later."""
    state = load_state(home)
    state["off"] = [n for n in state["off"] if n not in on]
    state["keep"] = sorted({*state["keep"], *on} - set(off))
    _save_state(home, state)


def _enough_history(home: Path) -> bool:
    times = []
    for path in transcripts(home).glob("*/*.jsonl"):
        try:
            times.append(path.stat().st_mtime)
        except OSError:  # a running session can remove its own
            continue
    return len(times) >= MIN_TRANSCRIPTS and time.time() - min(times) >= MIN_DAYS * 86400


def _own_servers(home: Path) -> list[str]:
    path = home / ".claude.json"
    servers = (json.loads(path.read_text(encoding="utf-8")).get("mcpServers") or {}) if path.is_file() else {}
    return [name for name, cfg in servers.items() if isinstance(cfg, dict) and "alwaysLoad" not in cfg]


def _denied_tools(home: Path) -> list[str]:
    path = home / ".claude" / "settings.json"
    data = json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}
    return (data.get("permissions") or {}).get("deny") or []


def _artifacts_decided(home: Path) -> bool:
    path = home / ".claude" / "settings.json"
    data = json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}
    return ARTIFACTS_OFF in data.get("env", {}) or "enableArtifact" in data or "disableArtifact" in data


def cut(home: Path) -> str:
    """Do it, and say in a few lines what changed."""
    state = load_state(home)
    lazy = [n for n in _own_servers(home) if n not in state["keep"]]
    off: list[str] = []
    artifacts = [ARTIFACTS] if ARTIFACTS not in state["keep"] and not _artifacts_decided(home) else []
    before = after = 0
    enough = _enough_history(home)
    neutral = home / ".workmaxxing"  # a folder without project servers
    if enough:
        now = _context(neutral)
        before = now["total"]
        uses = count_uses(home)
        candidates = [s for s in now["servers"] if s.startswith("claude_ai_")]
        candidates += [t for t in TOOLS if t not in _denied_tools(home)]
        off = [n for n in candidates if n not in state["keep"] and not uses_of(n, "mcp", uses, now["tools"])[0]]
    if off:
        switch(home, off=off, on=[], everywhere=True, home=home, loaded=now)
    if artifacts:
        switch(home, off=artifacts, on=[], everywhere=True, home=home, loaded={"servers": artifacts, "skills": []})
    if lazy:
        make_lazy(lazy, home)
    state["off"] = sorted({*state["off"], *off, *artifacts})
    state["lazy"] = sorted({*state["lazy"], *lazy})
    _save_state(home, state)

    lines = []
    if off:
        lines.append(f"Off, because you never used them: {', '.join(off)}")
        lines.append("  Bring one back: workmaxxing budget --everywhere --on name")
    if artifacts or lazy:
        lines.append(f"Loaded only when needed: {', '.join(artifacts + lazy)}")
    if enough and (off or lazy or artifacts):
        after = _context(neutral)["total"]
        lines.append(f"A new session starts at {after:,} tokens, was {before:,}.")
    if not enough:
        lines.append(f"Less than {MIN_DAYS} days of sessions here, so nothing counts as unused yet. Run `on` again later.")
    return "\n".join(lines or ["Nothing new to cut."])


def undo_cut(home: Path, *, dry_run: bool) -> list[str]:
    """Put back what `cut` took. What the user chose by hand stays."""
    state = load_state(home)
    names = state["off"] + state["lazy"]
    if names and not dry_run:
        if state["off"]:
            switch(home, off=[], on=state["off"], everywhere=True, home=home)
        unmake_lazy(state["lazy"], home)
        _save_state(home, {"off": [], "lazy": [], "keep": state["keep"]})
    return names
