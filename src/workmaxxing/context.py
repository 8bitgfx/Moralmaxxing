"""What fills Claude Code's context, how often each part is used, and switching parts of it off.

Costs come from Claude Code itself: `claude -p /context` is answered locally, without a model call.
Each item is measured by asking again with that item switched off. Tool search loads most MCP tools
only on demand, so the tool sizes /context lists per server are not what a session pays.
Uses are counted in Claude Code's own transcripts, which it keeps for 30 days by default.
Switches go in <folder>/.claude/settings.local.json, or ~/.claude/settings.json for every folder,
using documented settings.
"""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
import json
import os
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
# Built in, always loaded, about 9,000 tokens. A variable in the user settings keeps it out, and nothing
# overrides that, so a skill runs it on demand in a side session that skips the user settings. That session
# has no skills either: with them it would call this one again.
ARTIFACTS = "claude-artifacts"
ARTIFACTS_OFF = "CLAUDE_CODE_DISABLE_ARTIFACT"
ARTIFACTS_SKILL = """---
name: artifacts
description: Publish, update, read or list artifacts, the private web pages on claude.ai. Use when the user wants an artifact, a page or link to share, or gives a claude.ai artifact link.
---

The artifact tools are not loaded here, to save about 9,000 tokens. Run them in a side session, from Bash:

```bash
CLAUDE_CODE_ARTIFACT=1 CLAUDE_CODE_DISABLE_ARTIFACT=0 claude -p "TASK" --setting-sources project --disable-slash-commands --strict-mcp-config --allowedTools "mcp__claude-artifacts,ToolSearch,Read,Edit" < /dev/null
```

- It sees nothing of this chat. Put everything in TASK: what to do, absolute file paths, the title, and the artifact's link when it already exists.
- To publish: write the page to an HTML file first, then use "Read the artifact guide's pages topic, fix FILE where it breaks those rules, publish it with title TITLE, and answer with only the link."
- Give the user the link. If it fails, say what it answered; do not try other flags.
"""
WORTH_CUTTING = 500  # tokens
UUID = re.compile(r"[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}")
TOOL_USE = re.compile(r'"type":"tool_use","id":"[^"]*","name":"([^"]+)"(?:,"input":\{"skill":"([^"]+)")?')


@dataclass(frozen=True)
class Cost:
    name: str
    kind: str  # "mcp", "plugin", "tool", "skills"
    tokens: int
    uses: int = 0
    last: str = ""  # date of the last use


def _number(text: str) -> int:
    text = text.strip().lstrip("~").replace(",", "")
    return round(float(text[:-1]) * 1000) if text.endswith("k") else round(float(text))


def parse_context(markdown: str) -> dict[str, Any]:
    """Tokens in use, MCP servers and user skills from the output of /context."""
    total = re.search(r"\*\*Tokens:\*\*\s*([\d.,]+k?)", markdown)
    if not total:
        raise ValueError("Claude Code did not return a context breakdown.")
    servers: list[str] = []
    tools: dict[str, list[str]] = {}
    skills: list[str] = []
    section = ""
    for line in markdown.splitlines():
        if line.startswith("#"):
            section = line.strip("# ").lower()
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) != 3 or cells[0].startswith("-") or cells[2] == "Tokens":
            continue
        if section == "mcp tools":
            if cells[1] not in servers:
                servers.append(cells[1])
            tools.setdefault(cells[1], []).append(cells[0].split("__", 2)[-1])
        elif section == "skills" and cells[1] == "User":
            skills.append(cells[0])
    return {"total": _number(total.group(1)), "servers": servers, "tools": tools, "skills": skills}


def _server_setting_name(name: str) -> str:
    # Tool names hold claude.ai connectors as claude_ai_Google_Drive; settings call it "claude.ai Google Drive".
    return "claude.ai " + name[len("claude_ai_"):].replace("_", " ") if name.startswith("claude_ai_") else name


def off_settings(name: str, *, plugins: list[str], skills: list[str]) -> dict[str, Any]:
    if name == ALL_SKILLS:
        return {"skillOverrides": {skill: "user-invocable-only" for skill in skills}}
    if name in TOOLS:
        return {"permissions": {"deny": [name]}}
    if name == ARTIFACTS:
        return {"env": {ARTIFACTS_OFF: "1"}}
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
        env={**os.environ, "CLAUDE_CODE_ARTIFACT": "1"},  # print mode leaves artifacts out, normal sessions do not
    )
    return parse_context(proc.stdout)


def enabled_plugins(home: Path) -> list[str]:
    try:
        data = json.loads((home / ".claude" / "settings.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    return [name for name, on in (data.get("enabledPlugins") or {}).items() if on]


def transcripts(home: Path) -> Path:
    folder = (home / ".claude" / "projects").resolve()
    return Path("\\\\?\\" + str(folder)) if os.name == "nt" else folder  # paths in it can pass 260 characters


def count_uses(home: Path) -> dict[str, tuple[int, str]]:
    """Uses and last date per MCP server, built-in tool and plugin, from the local transcripts."""
    folder = transcripts(home)
    uses: dict[str, tuple[int, str]] = {}
    for path in folder.rglob("*.jsonl"):
        try:
            with path.open(encoding="utf-8", errors="replace") as lines:
                for line in lines:
                    if '"tool_use"' not in line:
                        continue
                    date = re.search(r'"timestamp":"(\d{4}-\d\d-\d\d)', line)
                    for tool, skill in TOOL_USE.findall(line):
                        key = tool.split("__")[1] if tool.startswith("mcp__") else tool
                        if key == "Artifact":
                            key = ARTIFACTS
                        elif UUID.fullmatch(key):  # the desktop app names claude.ai connectors by ID
                            key = "tool:" + tool.split("__", 2)[2]
                        elif key.startswith("plugin_"):
                            key = "plugin:" + key.split("_")[1]
                        elif ":" in skill:
                            key = "plugin:" + skill.split(":")[0]
                        n, last = uses.get(key, (0, ""))
                        uses[key] = (n + 1, max(last, date.group(1) if date else ""))
        except OSError:
            continue
    return uses


def uses_of(name: str, kind: str, uses: dict[str, tuple[int, str]], tools: dict[str, list[str]]) -> tuple[int, str]:
    keys = ["plugin:" + name.split("@")[0] if kind == "plugin" else name]
    if name.startswith("claude_ai_"):
        # A tool name two connectors share counts for both: better a use too many than cutting one in use.
        keys += ["tool:" + tool for tool in tools.get(name, [])]
    found = [uses[k] for k in keys if k in uses]
    return sum(n for n, _ in found), max((last for _, last in found), default="")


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
        n, last = uses_of(name, kind, uses.result(), now["tools"])
        return Cost(name, kind, max(0, now["total"] - without["total"]), n, last)

    with ThreadPoolExecutor(max_workers=4) as pool:  # each run starts the user's MCP servers
        uses = pool.submit(count_uses, Path.home())
        costs = list(pool.map(cost, items))
    return now["total"], sorted(costs, key=lambda c: -c.tokens)


def format_costs(result: tuple[int, list[Cost]]) -> str:
    total, costs = result
    lines = [f"A new Claude session in this folder starts at {total:,} tokens.", ""]
    for c in costs:
        if c.tokens:
            used = "" if c.kind == "skills" else f"used {c.uses}x, last {c.last}" if c.uses else "never used"
            loses = f"  (you lose {TOOLS[c.name]})" if c.name in TOOLS else ""
            lines.append(f"{c.tokens:>8,}  {c.kind:<7} {c.name:<28} {used}{loses}")
    lines += ["", "Uses come from the transcripts on this computer, 30 days by default."]
    unused = [c for c in costs if not c.uses and c.tokens >= WORTH_CUTTING and c.kind in ("mcp", "tool")]
    if unused:
        lines += [
            f"Never used, {sum(c.tokens for c in unused):,} tokens. Switch off in every folder:",
            f"  workmaxxing budget --everywhere --off {','.join(c.name for c in unused)}",
        ]
    lines += [
        "Switch off in this folder only: workmaxxing budget --off name,name    Back on: --on name,name",
        "Keep a server but load its tools only when needed: workmaxxing budget --lazy name",
    ]
    if any(c.name == ALL_SKILLS and c.tokens for c in costs):
        lines.append(f'"{ALL_SKILLS}" hides your own skills from Claude; typing /name still works.')
    return "\n".join(lines)


def make_lazy(names: list[str], home: Path) -> Path:
    """Put all tools of the user's own MCP servers behind tool search, also those the server loads upfront."""
    path = home / ".claude.json"
    data = json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}
    servers = data.get("mcpServers") or {}
    unknown = [n for n in names if n not in servers]
    if unknown:
        raise ValueError(f"Not in {path}: {', '.join(unknown)}. Only servers you added for your user can be lazy.")
    for name in names:
        servers[name]["alwaysLoad"] = False
    return _write_user_config(path, data)


def unmake_lazy(names: list[str], home: Path) -> None:
    path = home / ".claude.json"
    data = json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}
    ours = [s for n, s in (data.get("mcpServers") or {}).items() if n in names and s.get("alwaysLoad") is False]
    for server in ours:
        del server["alwaysLoad"]
    if ours:
        _write_user_config(path, data)


def _write_user_config(path: Path, data: dict[str, Any]) -> Path:
    new = path.with_name(".claude.json.workmaxxing")
    new.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    os.replace(new, path)  # running sessions read this file, so it is never half written
    return path


def switch(root: Path, *, off: list[str], on: list[str], everywhere: bool = False, home: Path | None = None,
           loaded: dict[str, Any] | None = None) -> Path:
    home = home or Path.home()
    path = home / ".claude" / "settings.json" if everywhere else root / ".claude" / "settings.local.json"
    data = json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}
    if not isinstance(data, dict):
        raise ValueError(f"Expected JSON object in {path}")
    plugins = enabled_plugins(home)
    now = (loaded or _context(root)) if off else {"servers": [], "skills": []}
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
        if name == ARTIFACTS:
            env = data.get("env", {})
            if env.pop(ARTIFACTS_OFF, None) and not env:
                del data["env"]
        if name in TOOLS and name in data.get("permissions", {}).get("deny", []):
            data["permissions"]["deny"].remove(name)
            if not data["permissions"]["deny"]:
                del data["permissions"]["deny"]
        if data.get("enabledPlugins", {}).get(name) is False:
            if everywhere:
                data["enabledPlugins"][name] = True  # this file is also where a plugin is installed
            else:
                del data["enabledPlugins"][name]
        entry = {"serverName": _server_setting_name(name)}
        data["deniedMcpServers"] = [e for e in data.get("deniedMcpServers", []) if e != entry]
    data = {k: v for k, v in data.items() if v or k not in ("skillOverrides", "enabledPlugins", "deniedMcpServers", "permissions")}
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    if everywhere and ARTIFACTS in off + on:
        _artifacts_skill(home, wanted=ARTIFACTS in off)
    return path


def _artifacts_skill(home: Path, *, wanted: bool) -> None:
    path = home / ".claude" / "skills" / "artifacts" / "SKILL.md"
    ours = path.is_file() and ARTIFACTS_OFF in path.read_text(encoding="utf-8")
    if wanted and (ours or not path.exists()):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(ARTIFACTS_SKILL, encoding="utf-8")
    elif ours and not wanted:
        path.unlink()
        if not any(path.parent.iterdir()):
            path.parent.rmdir()
