"""Build documented CLI invocations with custom system-prompt/profile options.

Uses only documented flags/options verified from each tool's CLI help:
- claude: --append-system-prompt / --system-prompt (and --exclude-dynamic-system-prompt-sections)
- codex: -p <profile> (and config.toml profile snippet with model_instructions_file)
- opencode: --agent <name> (and .opencode/agents/<name>.md snippet)
- agy: workspace rule files (.agent/rules/*.md) / ~/.gemini/GEMINI.md
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import shlex
import subprocess
from typing import Sequence


SUPPORTED_LAUNCH_TOOLS = ("claude", "codex", "opencode", "agy")


@dataclass(frozen=True)
class LaunchPlan:
    tool: str
    argv: list[str]
    notes: str
    config_snippet: str = ""

    def format_command(self) -> str:
        return shlex.join(self.argv)


def _strip_block_markers(text: str) -> str:
    lines = [
        line
        for line in text.splitlines()
        if not line.strip().startswith("<!-- moralmaxxing:")
    ]
    return "\n".join(lines).strip()


def default_prompt_file() -> Path:
    return Path(__file__).resolve().parents[2] / "templates" / "direct-engineering.md"


def load_prompt_text(prompt_file: Path | None = None, prompt_text: str | None = None) -> str:
    if prompt_text is not None:
        return prompt_text.strip()
    path = prompt_file or default_prompt_file()
    if not path.exists():
        raise FileNotFoundError(f"Prompt file not found: {path}")
    return _strip_block_markers(path.read_text(encoding="utf-8"))


def build_launch_plan(
    tool: str,
    *,
    prompt_file: Path | None = None,
    prompt_text: str | None = None,
    mode: str = "append",
    profile: str = "moralmaxxing",
    agent: str = "moralmaxxing",
    exclude_dynamic: bool = False,
    extra_args: Sequence[str] = (),
) -> LaunchPlan:
    name = tool.lower().strip()
    if name not in SUPPORTED_LAUNCH_TOOLS:
        raise ValueError(f"Unsupported tool: {tool!r} (expected one of {', '.join(SUPPORTED_LAUNCH_TOOLS)})")
    if mode not in ("append", "replace"):
        raise ValueError(f"Unsupported mode: {mode!r} (expected append or replace)")

    prompt_path = (prompt_file or default_prompt_file()).resolve()
    resolved_prompt = load_prompt_text(prompt_file=prompt_file, prompt_text=prompt_text)

    if name == "claude":
        flag = "--append-system-prompt" if mode == "append" else "--system-prompt"
        argv = ["claude", flag, resolved_prompt]
        if exclude_dynamic:
            argv.append("--exclude-dynamic-system-prompt-sections")
        argv.extend(extra_args)
        note = (
            "Uses Claude Code's documented --append-system-prompt flag."
            if mode == "append"
            else "Uses Claude Code's documented --system-prompt flag to replace the session system prompt."
        )
        return LaunchPlan(tool="claude", argv=argv, notes=note)

    if name == "codex":
        argv = ["codex", "-p", profile, *extra_args]
        snippet = (
            f"# Save as ~/.codex/{profile}.config.toml (or pass via codex -p {profile})\n"
            f'model_instructions_file = "{prompt_path.as_posix()}"\n'
        )
        note = (
            f"Uses Codex's documented -p/--profile flag (layers ~/.codex/{profile}.config.toml)."
        )
        return LaunchPlan(tool="codex", argv=argv, notes=note, config_snippet=snippet)

    if name == "opencode":
        argv = ["opencode", "--agent", agent, *extra_args]
        snippet = (
            f"# Save as .opencode/agents/{agent}.md\n"
            "---\n"
            f"description: Direct engineering mode ({agent})\n"
            "---\n\n"
            f"{resolved_prompt}\n"
        )
        note = "Uses OpenCode's documented --agent flag with a custom agent prompt file."
        return LaunchPlan(tool="opencode", argv=argv, notes=note, config_snippet=snippet)

    # agy (Antigravity)
    argv = ["agy", *extra_args]
    snippet = (
        "# Antigravity rule file: .agent/rules/direct-engineering.md (or ~/.gemini/GEMINI.md)\n"
        f"{resolved_prompt}\n"
    )
    note = (
        "Antigravity (`agy`) CLI was not installed in this environment to verify system-prompt flags; "
        "use `moralmaxxing apply --tools agy` for workspace/user rule files."
    )
    return LaunchPlan(tool="agy", argv=argv, notes=note, config_snippet=snippet)


def execute_launch(plan: LaunchPlan) -> int:
    proc = subprocess.run(plan.argv, check=False)
    return proc.returncode
