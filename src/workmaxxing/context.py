"""What fills Claude Code's context in a folder, and switching parts of it off there.

Costs come from Claude Code itself: `claude -p /context` is answered locally, without a model call.
Each item is measured by asking again with that item switched off. Tool search loads most MCP tools
only on demand, so the tool sizes /context lists per server are not what a session pays.
Switches go in <folder>/.claude/settings.local.json, using documented settings.
"""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
import json
from pathlib import Path
import re
import shutil
import subprocess
from typing import Any

ALL_SKILLS = "skills"
# Built-in tools that are always loaded and that plain coding does not need, with what goes away.
TOOLS = {
    "Workflow": "multi-agent workflows",
    "ScheduleWakeup": "/loop without an interval",
    "ReportFindings": "the findings list of /code-review",
}


@dataclass(frozen=True)
class Cost:
    name: str
    kind: str  # "mcp", "plugin", "tool", "skills"
    tokens: int


def _number(text: str) -> int:
    text = text.strip().lstrip("~").replace(",", "")
    return round(float(text[:-1]) * 1000) if text.endswith("k") else round(float(text))


def parse_context(markdown: str) -> dict[str, Any]:
    """Tokens in use, MCP servers and user skills from the output of /context."""
    total = re.search(r"\*\*Tokens:\*\*\s*([\d.,]+k?)", markdown)
    if not total:
        raise ValueError("Claude Code did not return a context breakdown.")
    servers: list[str] = []
    skills: list[str] = []
    section = ""
    for line in markdown.splitlines():
        if line.startswith("#"):
            section = line.strip("# ").lower()
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) != 3 or cells[0].startswith("-") or cells[2] == "Tokens":
            continue
        if section == "mcp tools" and cells[1] not in servers:
            servers.append(cells[1])
        elif section == "skills" and cells[1] == "User":
            skills.append(cells[0])
    return {"total": _number(total.group(1)), "servers": servers, "skills": skills}


def _server_setting_name(name: str) -> str:
    # Tool names hold claude.ai connectors as claude_ai_Google_Drive; settings call it "claude.ai Google Drive".
    return "claude.ai " + name[len("claude_ai_"):].replace("_", " ") if name.startswith("claude_ai_") else name


def off_settings(name: str, *, plugins: list[str], skills: list[str]) -> dict[str, Any]:
    if name == ALL_SKILLS:
        return {"skillOverrides": {skill: "user-invocable-only" for skill in skills}}
    if name in TOOLS:
        return {"permissions": {"deny": [name]}}
    if name in plugins:
        return {"enabledPlugins": {name: False}}
    return {"deniedMcpServers": [{"serverName": _server_setting_name(name)}]}


def _context(root: Path, settings: dict[str, Any] | None = None) -> dict[str, Any]:
    exe = shutil.which("claude")
    if not exe:
        raise FileNotFoundError("`claude` is not on PATH.")
    argv = [exe, "-p", "/context"] + (["--settings", json.dumps(settings)] if settings else [])
    proc = subprocess.run(
        argv, cwd=root, capture_output=True, text=True, encoding="utf-8", errors="replace",
        stdin=subprocess.DEVNULL, timeout=120, check=False,
    )
    return parse_context(proc.stdout)


def enabled_plugins(home: Path) -> list[str]:
    try:
        data = json.loads((home / ".claude" / "settings.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    return [name for name, on in (data.get("enabledPlugins") or {}).items() if on]


def measure(root: Path) -> tuple[int, list[Cost]]:
    now = _context(root)
    plugins = enabled_plugins(Path.home())
    items = [("mcp", s) for s in now["servers"] if not s.startswith("plugin_")]
    items += [("plugin", p) for p in plugins]
    items += [("tool", t) for t in TOOLS]
    if now["skills"]:
        items.append(("skills", ALL_SKILLS))

    def cost(item: tuple[str, str]) -> Cost:
        kind, name = item
        without = _context(root, off_settings(name, plugins=plugins, skills=now["skills"]))
        return Cost(name, kind, max(0, now["total"] - without["total"]))

    with ThreadPoolExecutor(max_workers=3) as pool:  # each run starts the user's MCP servers
        costs = list(pool.map(cost, items))
    return now["total"], sorted(costs, key=lambda c: -c.tokens)


def format_costs(result: tuple[int, list[Cost]]) -> str:
    total, costs = result
    lines = [f"A new Claude session in this folder starts at {total:,} tokens.", ""]
    lines += [f"{c.tokens:>8,}  {c.kind:<7} {c.name}" + (f"  (you lose {TOOLS[c.name]})" if c.name in TOOLS else "") for c in costs if c.tokens]
    lines += ["", "Switch off here: workmaxxing budget --off name,name    Back on: --on name,name"]
    if any(c.name == ALL_SKILLS and c.tokens for c in costs):
        lines.append(f'"{ALL_SKILLS}" hides your own skills from Claude; typing /name still works.')
    return "\n".join(lines)


def switch(root: Path, *, off: list[str], on: list[str]) -> Path:
    path = root / ".claude" / "settings.local.json"
    data = json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}
    if not isinstance(data, dict):
        raise ValueError(f"Expected JSON object in {path}")
    plugins = enabled_plugins(Path.home())
    now = _context(root) if off else {"servers": [], "skills": []}
    unknown = [n for n in off if n != ALL_SKILLS and n not in TOOLS and n not in plugins and n not in now["servers"]]
    if unknown:
        raise ValueError(f"Not loaded in this folder: {', '.join(unknown)}. Names: workmaxxing budget --live")

    for name in off:
        for key, value in off_settings(name, plugins=plugins, skills=now["skills"]).items():
            if key == "permissions":
                rules = data.setdefault("permissions", {}).setdefault("deny", [])
                rules += [r for r in value["deny"] if r not in rules]
            elif isinstance(value, list):
                data[key] = data.get(key, []) + [v for v in value if v not in data.get(key, [])]
            else:
                data[key] = {**data.get(key, {}), **value}
    for name in on:
        if name == ALL_SKILLS:
            data["skillOverrides"] = {
                k: v for k, v in data.get("skillOverrides", {}).items() if v != "user-invocable-only"
            }
        if name in TOOLS and name in data.get("permissions", {}).get("deny", []):
            data["permissions"]["deny"].remove(name)
            if not data["permissions"]["deny"]:
                del data["permissions"]["deny"]
        data.get("enabledPlugins", {}).pop(name, None)
        entry = {"serverName": _server_setting_name(name)}
        data["deniedMcpServers"] = [e for e in data.get("deniedMcpServers", []) if e != entry]
    data = {k: v for k, v in data.items() if v or k not in ("skillOverrides", "enabledPlugins", "deniedMcpServers", "permissions")}
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return path
