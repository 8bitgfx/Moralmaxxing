"""User-owned instruction files and context asset discovery for supported CLIs.

Only targets editable user-owned instruction, rule, skill, and command files
inside a repository or a user's personal config directory. Never targets vendor
binaries, harness internals, or built-in system prompts.
"""

from __future__ import annotations

from dataclasses import dataclass
import json
from pathlib import Path
import re
from typing import Iterable


SUPPORTED_TOOLS = ("claude", "codex", "opencode", "agy")


@dataclass(frozen=True)
class TargetSpec:
    tool: str
    scope: str  # "repo" or "user"
    path: Path
    description: str


@dataclass(frozen=True)
class ContextAsset:
    tool: str
    scope: str
    kind: str  # "instructions", "rule", "skill", "command"
    path: Path
    size_bytes: int
    est_tokens: int


def estimate_tokens(text: str) -> int:
    """Rough char-based token estimate (~4 chars/token) with zero dependencies."""
    if not text:
        return 0
    return max(1, (len(text) + 3) // 4)


def repo_targets(root: Path) -> list[TargetSpec]:
    root = root.resolve()
    return [
        TargetSpec(
            tool="claude",
            scope="repo",
            path=root / "CLAUDE.md",
            description="Claude Code repository instructions",
        ),
        TargetSpec(
            tool="codex",
            scope="repo",
            path=root / "AGENTS.md",
            description="Codex / shared repository instructions",
        ),
        TargetSpec(
            tool="opencode",
            scope="repo",
            path=root / ".opencode" / "AGENTS.md",
            description="OpenCode repository instructions",
        ),
        TargetSpec(
            tool="agy",
            scope="repo",
            path=root / ".agent" / "rules" / "direct-engineering.md",
            description="Antigravity repository rule file",
        ),
    ]


def user_targets(home: Path | None = None) -> list[TargetSpec]:
    home = (home or Path.home()).resolve()
    return [
        TargetSpec(
            tool="claude",
            scope="user",
            path=home / ".claude" / "CLAUDE.md",
            description="Claude Code user instructions",
        ),
        TargetSpec(
            tool="codex",
            scope="user",
            path=home / ".codex" / "AGENTS.md",
            description="Codex user instructions",
        ),
        TargetSpec(
            tool="opencode",
            scope="user",
            path=home / ".config" / "opencode" / "AGENTS.md",
            description="OpenCode global instructions",
        ),
        TargetSpec(
            tool="agy",
            scope="user",
            path=home / ".gemini" / "GEMINI.md",
            description="Antigravity / Gemini user instructions",
        ),
    ]


def select_targets(
    root: Path,
    tools: Iterable[str] | None = None,
    scope: str = "repo",
    home: Path | None = None,
) -> list[TargetSpec]:
    wanted = set(tools) if tools else set(SUPPORTED_TOOLS)
    unknown = wanted - set(SUPPORTED_TOOLS)
    if unknown:
        raise ValueError(f"Unsupported tool(s): {', '.join(sorted(unknown))}")

    specs: list[TargetSpec] = []
    if scope in ("repo", "all"):
        specs.extend(repo_targets(root))
    if scope in ("user", "all"):
        specs.extend(user_targets(home))
    if scope not in ("repo", "user", "all"):
        raise ValueError(f"Unsupported scope: {scope!r} (expected repo, user, or all)")

    return [spec for spec in specs if spec.tool in wanted]


def is_safe_user_instruction_path(path: Path, root: Path, home: Path | None = None) -> bool:
    """Return True only if path matches an allowed user-owned instruction path."""
    resolved = path.resolve()
    allowed = {spec.path.resolve() for spec in (*repo_targets(root), *user_targets(home))}
    return resolved in allowed


def _scan_dir_files(directory: Path, patterns: tuple[str, ...]) -> list[Path]:
    if not directory.is_dir():
        return []
    found: set[Path] = set()
    for pattern in patterns:
        for item in directory.glob(pattern):
            if item.is_file():
                found.add(item)
    return sorted(found)


def discover_context_assets(
    root: Path,
    tools: Iterable[str] | None = None,
    scope: str = "repo",
    home: Path | None = None,
) -> list[ContextAsset]:
    """Measure bytes and estimated tokens for user-owned instruction/rule/skill files."""
    wanted = set(tools) if tools else set(SUPPORTED_TOOLS)
    unknown = wanted - set(SUPPORTED_TOOLS)
    if unknown:
        raise ValueError(f"Unsupported tool(s): {', '.join(sorted(unknown))}")
    if scope not in ("repo", "user", "all"):
        raise ValueError(f"Unsupported scope: {scope!r} (expected repo, user, or all)")

    assets: list[ContextAsset] = []
    seen: set[Path] = set()

    def _add(tool: str, sc: str, kind: str, path: Path) -> None:
        resolved = path.resolve()
        if resolved in seen or not resolved.is_file():
            return
        seen.add(resolved)
        try:
            text = resolved.read_text(encoding="utf-8", errors="replace")
        except OSError:
            return
        assets.append(
            ContextAsset(
                tool=tool,
                scope=sc,
                kind=kind,
                path=resolved,
                size_bytes=len(text.encode("utf-8")),
                est_tokens=estimate_tokens(text),
            )
        )

    for spec in select_targets(root, tools=wanted, scope=scope, home=home):
        kind = "rule" if spec.tool == "agy" and spec.scope == "repo" else "instructions"
        _add(spec.tool, spec.scope, kind, spec.path)

    bases: list[tuple[str, Path]] = []
    if scope in ("repo", "all"):
        bases.append(("repo", root.resolve()))
    if scope in ("user", "all"):
        bases.append(("user", (home or Path.home()).resolve()))

    for sc, base in bases:
        if "claude" in wanted:
            for p in _scan_dir_files(base / ".claude" / "skills", ("**/SKILL.md", "*.md")):
                _add("claude", sc, "skill", p)
            for p in _scan_dir_files(base / ".claude" / "commands", ("**/*.md",)):
                _add("claude", sc, "command", p)
        if "codex" in wanted:
            for p in _scan_dir_files(base / ".codex" / "skills", ("**/SKILL.md", "*.md")):
                _add("codex", sc, "skill", p)
        if "opencode" in wanted:
            oc_base = base / ".opencode" if sc == "repo" else base / ".config" / "opencode"
            for p in _scan_dir_files(oc_base / "commands", ("**/*.md",)):
                _add("opencode", sc, "command", p)
            for p in _scan_dir_files(oc_base / "skills", ("**/SKILL.md", "*.md")):
                _add("opencode", sc, "skill", p)
        if "agy" in wanted:
            agy_base = base / ".agent" if sc == "repo" else base / ".gemini" / "antigravity"
            for p in _scan_dir_files(agy_base / "rules", ("**/*.md",)):
                _add("agy", sc, "rule", p)
            for p in _scan_dir_files(agy_base / "skills", ("**/SKILL.md", "*.md")):
                _add("agy", sc, "skill", p)

    return sorted(assets, key=lambda a: a.est_tokens, reverse=True)


@dataclass(frozen=True)
class McpServerEntry:
    tool: str
    path: Path
    servers: list[str]


def _strip_jsonc_comments(raw: str) -> str:
    # Remove /* ... */ and // ... comments outside strings cleanly.
    out = re.sub(r"/\*.*?\*/", "", raw, flags=re.DOTALL)
    lines = []
    for line in out.splitlines():
        in_str = False
        esc = False
        cut = len(line)
        for i, ch in enumerate(line):
            if esc:
                esc = False
                continue
            if ch == "\\" and in_str:
                esc = True
                continue
            if ch == '"':
                in_str = not in_str
                continue
            if not in_str and ch == "/" and i + 1 < len(line) and line[i + 1] == "/":
                cut = i
                break
        lines.append(line[:cut])
    cleaned = "\n".join(lines)
    return re.sub(r",\s*([}\]])", r"\1", cleaned)


def discover_mcp_servers(home: Path | None = None) -> list[McpServerEntry]:
    """Read-only inventory of MCP servers configured per provider."""
    home_dir = (home or Path.home()).resolve()
    entries: list[McpServerEntry] = []

    json_candidates = (
        ("claude", home_dir / ".claude.json", "mcpServers"),
        ("opencode", home_dir / ".config" / "opencode" / "opencode.jsonc", "mcp"),
        ("opencode", home_dir / ".config" / "opencode" / "opencode.json", "mcp"),
        ("agy", home_dir / ".gemini" / "config" / "mcp_config.json", "mcpServers"),
    )
    for tool, path, key in json_candidates:
        if not path.is_file():
            continue
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
            data = json.loads(_strip_jsonc_comments(text) if path.suffix == ".jsonc" else text)
            block = data.get(key) if isinstance(data, dict) else None
            if isinstance(block, dict) and key == "mcp" and isinstance(block.get("servers"), dict):
                block = block["servers"]
            if isinstance(block, dict):
                names = sorted(str(k) for k in block.keys())
                entries.append(McpServerEntry(tool=tool, path=path, servers=names))
        except Exception:
            continue

    codex_toml = home_dir / ".codex" / "config.toml"
    if codex_toml.is_file():
        try:
            text = codex_toml.read_text(encoding="utf-8", errors="replace")
            found = sorted(set(re.findall(r"^\[mcp_servers\.([^\].\s]+)\]", text, flags=re.MULTILINE)))
            if found:
                entries.append(McpServerEntry(tool="codex", path=codex_toml, servers=found))
        except OSError:
            pass

    return entries
