"""User-owned instruction file targets for supported coding CLIs.

Only targets editable user-owned instruction/rule files inside a repository
or a user's personal config directory. Never targets vendor binaries, harness
internals, or built-in system prompts.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Iterable


SUPPORTED_TOOLS = ("claude", "codex", "opencode", "agy")


@dataclass(frozen=True)
class TargetSpec:
    tool: str
    scope: str  # "repo" or "user"
    path: Path
    description: str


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
            path=root / ".opencode" / "instructions.md",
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
            path=home / ".config" / "opencode" / "instructions.md",
            description="OpenCode user instructions",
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
    allowed = {
        spec.path.resolve()
        for spec in (*repo_targets(root), *user_targets(home))
    }
    return resolved in allowed
