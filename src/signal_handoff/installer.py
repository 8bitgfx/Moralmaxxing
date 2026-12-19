"""Install portable signal-handoff skills/commands for supported coding CLIs."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

from .targets import SUPPORTED_TOOLS


@dataclass(frozen=True)
class SkillInstallPlan:
    tool: str
    source: Path
    destination: Path
    description: str


def _skills_root() -> Path:
    # Works both from source checkout (repo/src/signal_handoff/installer.py)
    # and editable installs.
    return Path(__file__).resolve().parents[2] / "skills"


def build_install_plan(
    root: Path,
    tools: Iterable[str] | None = None,
    *,
    scope: str = "repo",
    home: Path | None = None,
    skills_dir: Path | None = None,
) -> list[SkillInstallPlan]:
    wanted = set(tools) if tools else set(SUPPORTED_TOOLS)
    unknown = wanted - set(SUPPORTED_TOOLS)
    if unknown:
        raise ValueError(f"Unsupported tool(s): {', '.join(sorted(unknown))}")

    if scope not in ("repo", "user"):
        raise ValueError(f"Unsupported scope: {scope!r} (expected repo or user)")

    base_root = root.resolve() if scope == "repo" else (home or Path.home()).resolve()
    src_root = (skills_dir or _skills_root()).resolve()
    portable_skill = src_root / "signal-handoff" / "SKILL.md"
    opencode_cmd = src_root / "opencode" / "signal-handoff.md"
    claude_cmd = src_root / "claude" / "signal-handoff.md"

    plans: list[SkillInstallPlan] = []
    if "claude" in wanted:
        plans.append(
            SkillInstallPlan(
                tool="claude",
                source=portable_skill,
                destination=base_root / ".claude" / "skills" / "signal-handoff" / "SKILL.md",
                description="Claude Code skill",
            )
        )
        plans.append(
            SkillInstallPlan(
                tool="claude",
                source=claude_cmd,
                destination=base_root / ".claude" / "commands" / "signal-handoff.md",
                description="Claude Code slash command",
            )
        )
    if "codex" in wanted:
        plans.append(
            SkillInstallPlan(
                tool="codex",
                source=portable_skill,
                destination=base_root / ".codex" / "skills" / "signal-handoff" / "SKILL.md",
                description="Codex skill",
            )
        )
    if "opencode" in wanted:
        dest_base = base_root / ".opencode" if scope == "repo" else base_root / ".config" / "opencode"
        plans.append(
            SkillInstallPlan(
                tool="opencode",
                source=opencode_cmd,
                destination=dest_base / "commands" / "signal-handoff.md",
                description="OpenCode command",
            )
        )
    if "agy" in wanted:
        dest_base = base_root / ".agent" if scope == "repo" else base_root / ".gemini" / "antigravity"
        plans.append(
            SkillInstallPlan(
                tool="agy",
                source=portable_skill,
                destination=dest_base / "skills" / "signal-handoff" / "SKILL.md",
                description="Antigravity skill",
            )
        )

    return plans


def execute_install_plan(
    plans: Iterable[SkillInstallPlan],
    *,
    dry_run: bool = True,
    backup: bool = True,
) -> list[tuple[SkillInstallPlan, str]]:
    """Apply skill install plan; returns (plan, status) pairs."""
    results: list[tuple[SkillInstallPlan, str]] = []
    for plan in plans:
        if not plan.source.exists():
            results.append((plan, f"missing-source:{plan.source}"))
            continue
        content = plan.source.read_text(encoding="utf-8")
        if plan.destination.exists():
            existing = plan.destination.read_text(encoding="utf-8")
            if existing == content:
                results.append((plan, "unchanged"))
                continue
            status = "would-update" if dry_run else "updated"
        else:
            status = "would-create" if dry_run else "created"

        if not dry_run:
            plan.destination.parent.mkdir(parents=True, exist_ok=True)
            if backup and plan.destination.exists():
                plan.destination.with_suffix(plan.destination.suffix + ".bak").write_text(
                    plan.destination.read_text(encoding="utf-8"),
                    encoding="utf-8",
                )
            plan.destination.write_text(content, encoding="utf-8")

        results.append((plan, status))
    return results
