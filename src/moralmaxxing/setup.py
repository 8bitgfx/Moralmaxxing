"""One-shot reversible setup and uninstall for Moralmaxxing.

Uses each provider's documented, persistent customization mechanism:
- Centralized editable config: <base>/.moralmaxxing/config.json
- Shared + provider-specific prompts: <base>/.moralmaxxing/prompts/<tool>.md
- Claude Code: ~/.claude/output-styles/<style>.md (keep-coding-instructions: true)
  + outputStyle in ~/.claude/settings.json + launcher wrapper + CLAUDE.md
- Codex: ~/.codex/<profile>.config.toml (developer_instructions or model_instructions_file)
  + AGENTS.md
- OpenCode: ~/.config/opencode/agents/<agent>.md (mode: primary) + AGENTS.md
- Antigravity (agy): ~/.gemini/GEMINI.md / .agent/rules/direct-engineering.md
- Portable skills & slash commands for each selected tool
- Reversible manifest: <base>/.moralmaxxing/manifest.json (used by `moralmaxxing uninstall`)
"""

from __future__ import annotations

from dataclasses import dataclass
import json
import os
from pathlib import Path
from typing import Any, Iterable

from .config import (
    CLAUDE_AGENT,
    DEFAULT_CONFIG,
    codex_default_line,
    config_path,
    detect_providers,
    load_config,
    load_manifest,
    manifest_path,
    record_created_file,
    record_json_setting,
    record_modified_file,
    render_provider_prompt,
    save_manifest,
    top_level_toml_line,
    upgrade_old_rules,
)
from .installer import build_install_plan, execute_install_plan
from .launcher import load_prompt_text
from .rules import BLOCK_END, BLOCK_START, apply_to_file, remove_preferences_block, transform_text
from .targets import SUPPORTED_TOOLS, select_targets


@dataclass(frozen=True)
class SetupAction:
    kind: str  # "config", "prompt", "output-style", "settings", "wrapper", "instructions", "skill", "manifest"
    tool: str
    path: Path
    status: str  # "would-create", "created", "would-update", "updated", "unchanged", "would-remove", "removed", "would-restore", "restored"
    detail: str = ""


def _toml_multiline(text: str) -> str:
    escaped = text.replace("\\", "\\\\").replace('"""', '\\"\\"\\"')
    return f'"""\n{escaped.strip()}\n"""'


def _write_managed_file(
    path: Path,
    content: str,
    *,
    dry_run: bool,
    backup: bool,
    manifest: dict[str, Any] | None = None,
) -> str:
    existed = path.exists()
    if existed:
        existing = path.read_text(encoding="utf-8")
        if existing == content:
            return "unchanged"
        status = "would-update" if dry_run else "updated"
    else:
        status = "would-create" if dry_run else "created"

    if not dry_run:
        path.parent.mkdir(parents=True, exist_ok=True)
        bak_path: Path | None = None
        if backup and existed:
            bak_path = path.with_suffix(path.suffix + ".bak")
            if not bak_path.exists():
                bak_path.write_text(path.read_text(encoding="utf-8"), encoding="utf-8")
        path.write_text(content, encoding="utf-8")
        if manifest is not None:
            if existed:
                record_modified_file(manifest, path, bak_path)
            else:
                record_created_file(manifest, path)
    return status


def _update_json_setting(
    path: Path,
    key: str,
    value: Any,
    *,
    dry_run: bool,
    backup: bool,
    manifest: dict[str, Any] | None = None,
) -> str:
    existed = path.exists()
    data: dict[str, Any] = {}
    if existed:
        raw = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(raw, dict):
            raise ValueError(f"Expected JSON object in {path}")
        data = raw
        if data.get(key) == value:
            return "unchanged"
        status = "would-update" if dry_run else "updated"
    else:
        status = "would-create" if dry_run else "created"

    if not dry_run:
        had_key = key in data
        previous_value = data.get(key)
        path.parent.mkdir(parents=True, exist_ok=True)
        if backup and existed:
            bak_path = path.with_suffix(path.suffix + ".bak")
            if not bak_path.exists():
                bak_path.write_text(path.read_text(encoding="utf-8"), encoding="utf-8")
        data[key] = value
        path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
        if manifest is not None:
            if existed:
                record_json_setting(manifest, path, key, had_key=had_key, previous_value=previous_value)
            else:
                record_created_file(manifest, path)
    return status


def _swap_codex_default(text: str, new_line: str | None) -> str:
    """Set, replace or (None) remove the top-level model_instructions_file line; nothing else changes."""
    old_line = top_level_toml_line(text, "model_instructions_file")
    if old_line is None:
        return f"{new_line}\n{text}" if new_line else text
    lines = text.splitlines(keepends=True)
    index = next(i for i, line in enumerate(lines) if line.strip() == old_line)
    lines[index : index + 1] = [new_line + "\n"] if new_line else []
    return "".join(lines)


def _claude_wrapper_content(prompt_path: Path, *, mode: str, exclude_dynamic: bool, windows: bool) -> str:
    flag = "--append-system-prompt-file" if mode == "append" else "--system-prompt-file"
    extra = " --exclude-dynamic-system-prompt-sections" if exclude_dynamic else ""
    if windows:
        # .cmd, not .ps1: Windows blocks unsigned PowerShell scripts by default. The path is relative
        # to the script so that no character in the user's folder name needs escaping.
        return (
            "@echo off\n"
            "rem Generated by Moralmaxxing - runs Claude Code with your managed system prompt file.\n"
            f'claude {flag} "%~dp0..\\prompts\\{prompt_path.name}"{extra} %*\n'
        )
    escaped = str(prompt_path).replace("'", "'\"'\"'")
    return (
        "#!/usr/bin/env sh\n"
        "# Generated by Moralmaxxing — runs Claude Code with your managed system prompt file.\n"
        f"exec claude {flag} '{escaped}'{extra} \"$@\"\n"
    )


def _resolve_tools(tools: Iterable[str] | None, home_dir: Path, cfg: dict[str, Any]) -> tuple[str, ...]:
    if tools:
        unknown = set(tools) - set(SUPPORTED_TOOLS)
        if unknown:
            raise ValueError(f"Unsupported tool(s): {', '.join(sorted(unknown))}")
        return tuple(t for t in SUPPORTED_TOOLS if t in set(tools))

    detected = {
        p.name
        for p in detect_providers(home_dir)
        if p.available and p.name in SUPPORTED_TOOLS
    }
    enabled = {
        name
        for name in SUPPORTED_TOOLS
        if ((cfg.get("providers") or {}).get(name) or {}).get("enabled", True)
    }
    chosen = tuple(t for t in SUPPORTED_TOOLS if t in (detected & enabled))
    return chosen if chosen else tuple(t for t in SUPPORTED_TOOLS if t in enabled)


def _wrap_block(body: str) -> str:
    return f"{BLOCK_START}\n{body.strip()}\n{BLOCK_END}\n"


def run_setup(
    root: Path,
    *,
    tools: Iterable[str] | None = None,
    scope: str = "user",
    home: Path | None = None,
    prompt_file: Path | None = None,
    prompt_text: str | None = None,
    mode: str | None = None,
    profile: str | None = None,
    agent: str | None = None,
    voice: str | None = None,
    exclude_dynamic: bool | None = None,
    remove_flagged: bool = True,
    dry_run: bool = True,
    backup: bool = True,
) -> list[SetupAction]:
    """Configure centralized behavior config, provider configs, wrappers, rules, and skills."""
    if scope not in ("repo", "user", "all"):
        raise ValueError(f"Unsupported scope: {scope!r} (expected repo, user, or all)")
    if mode is not None and mode not in ("append", "replace"):
        raise ValueError(f"Unsupported mode: {mode!r} (expected append or replace)")

    root_dir = root.resolve()
    home_dir = (home or Path.home()).resolve()
    explicit_prompt = (
        load_prompt_text(prompt_file=prompt_file, prompt_text=prompt_text)
        if (prompt_file is not None or prompt_text is not None)
        else None
    )

    actions: list[SetupAction] = []
    config_scopes = ("repo", "user") if scope == "all" else (scope,)

    for sc in config_scopes:
        base = root_dir if sc == "repo" else home_dir
        cfg = load_config(base)
        new_voice = voice is not None and voice != cfg.get("voice")
        if new_voice:
            cfg["voice"] = voice
        manifest = load_manifest(base)
        wanted = _resolve_tools(tools, home_dir, cfg)

        # Ensure centralized editable config exists without overwriting user edits.
        cfg_file = config_path(base)
        if not cfg_file.exists():
            cfg_status = _write_managed_file(
                cfg_file,
                json.dumps(cfg, indent=2) + "\n",
                dry_run=dry_run,
                backup=backup,
                manifest=manifest,
            )
            actions.append(SetupAction("config", "all", cfg_file, cfg_status, "Centralized behavior config"))

        elif new_voice or upgrade_old_rules(json.loads(cfg_file.read_text(encoding="utf-8"))):
            cfg_status = _write_managed_file(
                cfg_file, json.dumps(cfg, indent=2) + "\n", dry_run=dry_run, backup=False
            )
            actions.append(SetupAction("config", "all", cfg_file, cfg_status, f"Voice: {cfg['voice']}" if new_voice else "New default rules"))

        # Shared system prompt file
        shared_body = explicit_prompt if explicit_prompt is not None else render_provider_prompt(cfg, None)
        managed_prompt = base / ".moralmaxxing" / "system-prompt.md"
        actions.append(
            SetupAction(
                "prompt",
                "all",
                managed_prompt,
                _write_managed_file(managed_prompt, shared_body.strip() + "\n", dry_run=dry_run, backup=backup, manifest=manifest),
                "Shared managed system prompt",
            )
        )

        providers_cfg = cfg.get("providers") or {}
        replaced: set[str] = set()  # tools whose default prompt is ours

        for tool in wanted:
            p_cfg = providers_cfg.get(tool) or {}
            tool_body = (
                explicit_prompt
                if explicit_prompt is not None
                else render_provider_prompt(cfg, tool)
            ).strip() + "\n"
            tool_prompt_path = base / ".moralmaxxing" / "prompts" / f"{tool}.md"
            actions.append(
                SetupAction(
                    "prompt",
                    tool,
                    tool_prompt_path,
                    _write_managed_file(tool_prompt_path, tool_body, dry_run=dry_run, backup=backup, manifest=manifest),
                    f"{tool} provider-specific prompt",
                )
            )

            if tool == "claude":
                c_mode = mode or str(p_cfg.get("mode", "append"))
                c_excl = bool(p_cfg.get("exclude_dynamic", False)) if exclude_dynamic is None else exclude_dynamic
                style_name = str(p_cfg.get("output_style", "moralmaxxing"))
                persist_style = bool(p_cfg.get("persist_output_style", True))

                # Claude output style (always generated; only persisted in settings.json when persist_output_style is True)
                claude_dir = (root_dir / ".claude") if sc == "repo" else (home_dir / ".claude")
                style_path = claude_dir / "output-styles" / f"{style_name}.md"
                keep_coding = "false" if c_mode == "replace" else "true"
                style_text = (
                    "---\n"
                    f"name: {style_name}\n"
                    "description: Lean direct engineering output style managed by Moralmaxxing\n"
                    f"keep-coding-instructions: {keep_coding}\n"
                    "---\n\n"
                    f"{tool_body}"
                )
                actions.append(
                    SetupAction(
                        "output-style",
                        "claude",
                        style_path,
                        _write_managed_file(style_path, style_text, dry_run=dry_run, backup=backup, manifest=manifest),
                        f"Claude Code output style ({style_name})",
                    )
                )
                if persist_style:
                    settings_path = claude_dir / ("settings.local.json" if sc == "repo" else "settings.json")
                    actions.append(
                        SetupAction(
                            "settings",
                            "claude",
                            settings_path,
                            _update_json_setting(
                                settings_path,
                                "outputStyle",
                                style_name,
                                dry_run=dry_run,
                                backup=backup,
                                manifest=manifest,
                            ),
                            f'Set outputStyle="{style_name}"',
                        )
                    )

                # The default for every session. `agent` runs the main thread with that agent's own prompt
                # in place of the built-in one; an output style only adds to it.
                if c_mode == "replace" and p_cfg.get("default", True):
                    replaced.add("claude")
                    agent_path = claude_dir / "agents" / f"{CLAUDE_AGENT}.md"
                    agent_text = (
                        "---\n"
                        f"name: {CLAUDE_AGENT}\n"
                        "description: The main session's system prompt, managed by Moralmaxxing. Not for delegation.\n"
                        "---\n\n"
                        f"{tool_body}"
                    )
                    actions.append(
                        SetupAction(
                            "system-prompt",
                            "claude",
                            agent_path,
                            _write_managed_file(agent_path, agent_text, dry_run=dry_run, backup=backup, manifest=manifest),
                            "Replaces Claude's built-in system prompt",
                        )
                    )
                    agent_settings = claude_dir / ("settings.local.json" if sc == "repo" else "settings.json")
                    actions.append(
                        SetupAction(
                            "settings",
                            "claude",
                            agent_settings,
                            _update_json_setting(
                                agent_settings, "agent", CLAUDE_AGENT, dry_run=dry_run, backup=backup, manifest=manifest
                            ),
                            "Default for new sessions: CLI, T3 Code, app",
                        )
                    )

                # Launcher wrapper script for explicit CLI flag usage
                is_win = os.name == "nt"
                wrapper_name = "claude-direct.cmd" if is_win else "claude-direct"
                wrapper_path = base / ".moralmaxxing" / "bin" / wrapper_name
                wrapper_text = _claude_wrapper_content(
                    tool_prompt_path,
                    mode=c_mode,
                    exclude_dynamic=c_excl,
                    windows=is_win,
                )
                w_status = _write_managed_file(wrapper_path, wrapper_text, dry_run=dry_run, backup=backup, manifest=manifest)
                if not dry_run and not is_win and wrapper_path.exists():
                    wrapper_path.chmod(wrapper_path.stat().st_mode | 0o111)
                actions.append(
                    SetupAction(
                        "wrapper",
                        "claude",
                        wrapper_path,
                        w_status,
                        f"Claude wrapper ({c_mode} mode)",
                    )
                )

            elif tool == "codex":
                c_profile = profile or str(p_cfg.get("profile", "moralmaxxing"))
                c_cfg_mode = str(p_cfg.get("config_mode", "developer_instructions"))
                codex_dir = (root_dir / ".codex") if sc == "repo" else (home_dir / ".codex")
                codex_profile_path = codex_dir / f"{c_profile}.config.toml"
                if c_cfg_mode == "model_instructions_file":
                    toml_text = (
                        f"# Generated by Moralmaxxing — load with: codex -p {c_profile}\n"
                        f'model_instructions_file = "{tool_prompt_path.as_posix()}"\n'
                    )
                else:
                    toml_text = (
                        f"# Generated by Moralmaxxing — load with: codex -p {c_profile}\n"
                        f"developer_instructions = {_toml_multiline(tool_body)}\n"
                    )
                actions.append(
                    SetupAction(
                        "config",
                        "codex",
                        codex_profile_path,
                        _write_managed_file(codex_profile_path, toml_text, dry_run=dry_run, backup=backup, manifest=manifest),
                        f"Codex profile ({c_profile}, {c_cfg_mode})",
                    )
                )

                codex_config = codex_dir / "config.toml"
                if sc == "user" and c_cfg_mode == "model_instructions_file" and p_cfg.get("default", True):
                    replaced.add("codex")
                    existed = codex_config.exists()
                    text = codex_config.read_text(encoding="utf-8") if existed else ""
                    line = codex_default_line(tool_prompt_path)
                    previous = top_level_toml_line(text, "model_instructions_file")
                    if previous == line:
                        st = "unchanged"
                    else:
                        st = ("would-update" if dry_run else "updated") if existed else ("would-create" if dry_run else "created")
                        if not dry_run:
                            codex_config.parent.mkdir(parents=True, exist_ok=True)
                            codex_config.write_text(_swap_codex_default(text, line), encoding="utf-8")
                            if not manifest["codex_default"]:
                                manifest["codex_default"] = {"previous_line": previous}
                    actions.append(SetupAction("settings", "codex", codex_config, st, "Default for new sessions"))

            elif tool == "opencode":
                o_agent = agent or str(p_cfg.get("agent", "moralmaxxing"))
                o_mode = str(p_cfg.get("agent_mode", "primary"))
                oc_dir = (root_dir / ".opencode") if sc == "repo" else (home_dir / ".config" / "opencode")
                agent_path = oc_dir / "agents" / f"{o_agent}.md"
                agent_text = (
                    "---\n"
                    f"description: Direct engineering agent ({o_agent})\n"
                    f"mode: {o_mode}\n"
                    "---\n\n"
                    f"{tool_body}"
                )
                actions.append(
                    SetupAction(
                        "config",
                        "opencode",
                        agent_path,
                        _write_managed_file(agent_path, agent_text, dry_run=dry_run, backup=backup, manifest=manifest),
                        f"OpenCode agent ({o_agent}, {o_mode})",
                    )
                )

                if p_cfg.get("default", True):
                    oc_config = (root_dir if sc == "repo" else oc_dir) / "opencode.json"
                    if oc_config.with_suffix(".jsonc").exists():
                        st = "skipped"  # rewriting it would drop the user's comments
                        detail = f'opencode.jsonc found: add "default_agent": "{o_agent}" to it'
                    else:
                        replaced.add("opencode")
                        st = _update_json_setting(
                            oc_config, "default_agent", o_agent, dry_run=dry_run, backup=backup, manifest=manifest
                        )
                        detail = "Default for new sessions"
                    actions.append(SetupAction("settings", "opencode", oc_config, st, detail))

        # Update user-owned instruction files with provider-specific blocks
        for spec in select_targets(root_dir, tools=wanted, scope=sc, home=home_dir):
            # Where the prompt itself is replaced, the same rules here would only be read twice.
            in_prompt = spec.tool in replaced
            if in_prompt and spec.path.is_file() and BLOCK_START in spec.path.read_text(encoding="utf-8"):
                action = _remove_instructions(spec.path, spec.tool, manifest, dry_run=dry_run)
                if action:
                    actions.append(action)
                if dry_run:
                    continue
            existed = spec.path.exists()
            tool_body = (
                explicit_prompt
                if explicit_prompt is not None
                else render_provider_prompt(cfg, spec.tool)
            )
            changed, _diff, findings = apply_to_file(
                spec.path,
                remove_flagged=remove_flagged,
                add_block=not in_prompt,
                dry_run=dry_run,
                backup=backup,
                block=_wrap_block(tool_body),
            )
            if not changed:
                st = "unchanged"
            elif existed:
                st = "would-update" if dry_run else "updated"
                if not dry_run:
                    bak = spec.path.with_suffix(spec.path.suffix + ".bak")
                    record_modified_file(manifest, spec.path, bak if bak.exists() else None)
            else:
                st = "would-create" if dry_run else "created"
                if not dry_run:
                    record_created_file(manifest, spec.path)
            actions.append(
                SetupAction("instructions", spec.tool, spec.path, st, f"flagged={len(findings)}")
            )

        # Install portable skills & slash commands
        plans = build_install_plan(root_dir, tools=wanted, scope=sc, home=home_dir)
        for plan, st in execute_install_plan(plans, dry_run=dry_run, backup=backup):
            if not dry_run:
                if st == "created":
                    record_created_file(manifest, plan.destination)
                elif st == "updated":
                    bak = plan.destination.with_suffix(plan.destination.suffix + ".bak")
                    record_modified_file(manifest, plan.destination, bak if bak.exists() else None)
            actions.append(SetupAction("skill", plan.tool, plan.destination, st, plan.description))

        if not dry_run:
            save_manifest(base, manifest)

    return actions


def _override_owner(path: Path, base: Path) -> str | None:
    """Return the tool whose prompt a setup-written file overrides, or None for other files."""
    owners = {
        base / ".moralmaxxing" / "bin": "claude",
        base / ".claude" / "output-styles": "claude",
        base / ".claude" / "agents": "claude",
        base / ".config" / "opencode" / "agents": "opencode",
        base / ".opencode" / "agents": "opencode",
    }
    if path.parent == base / ".codex" and path.name.endswith(".config.toml"):
        return "codex"
    return owners.get(path.parent)


def _original_instructions(current: str, backup: Path | None) -> str:
    """Instruction text without Moralmaxxing.

    The backup is used only when the user has not edited the file since setup, because it also
    brings back lines setup trimmed. Otherwise just the managed block is taken out.
    """
    stripped = remove_preferences_block(current)
    if backup and backup.is_file():
        original = remove_preferences_block(backup.read_text(encoding="utf-8"))
        trimmed, _ = transform_text(original, remove_flagged=True, add_block=False)
        if stripped.strip() in (original.strip(), trimmed.strip()):
            return original
    return stripped


def _remove_instructions(
    path: Path, tool: str, manifest: dict[str, Any], *, dry_run: bool
) -> SetupAction | None:
    """Take the managed block out of one instruction file and forget the file in `manifest`."""
    created: list[str] = manifest["created_files"]
    modified: dict[str, str] = manifest["modified_files"]
    key = str(path)
    was_created = key in created
    backup = Path(modified[key]) if modified.get(key) else None
    action: SetupAction | None = None
    if path.is_file():
        current = path.read_text(encoding="utf-8")
        original = _original_instructions(current, backup)
        if original != current:
            if was_created and not original.strip():
                if not dry_run:
                    path.unlink()
                status, detail = "would-remove" if dry_run else "removed", "created by setup"
            else:
                if not dry_run:
                    path.write_text(original, encoding="utf-8")
                status, detail = "would-restore" if dry_run else "restored", "managed block removed"
            action = SetupAction("instructions", tool, path, status, detail)
    if was_created:
        created.remove(key)
    if key in modified:
        del modified[key]
        if backup and not dry_run:
            backup.unlink(missing_ok=True)
    return action


def _undo_scope(
    base: Path,
    root_dir: Path,
    home_dir: Path,
    scope: str,
    tools: tuple[str, ...],
    manifest: dict[str, Any],
    *,
    dry_run: bool,
) -> list[SetupAction]:
    """Undo prompt overrides for one scope; drops what it handled from `manifest` (not saved here)."""
    actions: list[SetupAction] = []
    removed = "would-remove" if dry_run else "removed"
    restored = "would-restore" if dry_run else "restored"
    created: list[str] = manifest["created_files"]
    modified: dict[str, str] = manifest["modified_files"]

    # Settings that select our prompt: put back the old value, unless the user has picked another since.
    providers = load_config(base).get("providers") or {}
    style = str((providers.get("claude") or {}).get("output_style", "moralmaxxing"))
    oc_agent = str((providers.get("opencode") or {}).get("agent", "moralmaxxing"))
    claude_settings = base / ".claude" / ("settings.local.json" if scope == "repo" else "settings.json")
    oc_settings = (base if scope == "repo" else base / ".config" / "opencode") / "opencode.json"
    for tool, path, ours in (
        ("claude", claude_settings, {"agent": CLAUDE_AGENT, "outputStyle": style}),
        ("opencode", oc_settings, {"default_agent": oc_agent}),
    ):
        if tool not in tools:
            continue
        entries = {
            str(e["key"]): e for e in manifest["json_settings"] if Path(str(e["path"])) == path and e["key"] in ours
        }
        manifest["json_settings"] = [e for e in manifest["json_settings"] if e not in entries.values()]
        was_created = str(path) in created
        if was_created:
            created.remove(str(path))
        if not path.is_file():
            continue
        data = json.loads(path.read_text(encoding="utf-8"))
        reverted = [k for k, value in ours.items() if isinstance(data, dict) and data.get(k) in (value, "moralmaxxing")]
        if not reverted:
            continue
        for k in reverted:
            if k in entries and entries[k].get("had_key"):
                data[k] = entries[k].get("previous_value")
            else:
                del data[k]
        if was_created and not data:
            if not dry_run:
                path.unlink()
            actions.append(SetupAction("settings", tool, path, removed, "created by setup"))
        else:
            if not dry_run:
                path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
            actions.append(SetupAction("settings", tool, path, restored, ", ".join(reverted)))

    if "codex" in tools and scope == "user":
        codex_config = base / ".codex" / "config.toml"
        previous = (manifest["codex_default"] or {}).get("previous_line")
        manifest["codex_default"] = None
        if codex_config.is_file():
            text = codex_config.read_text(encoding="utf-8")
            line = codex_default_line(base / ".moralmaxxing" / "prompts" / "codex.md")
            if top_level_toml_line(text, "model_instructions_file") == line:
                if not dry_run:
                    codex_config.write_text(_swap_codex_default(text, previous), encoding="utf-8")
                actions.append(SetupAction("settings", "codex", codex_config, restored, "model_instructions_file"))

    # Managed block in CLAUDE.md / AGENTS.md / GEMINI.md
    for spec in select_targets(root_dir, tools=tools, scope=scope, home=home_dir):
        action = _remove_instructions(spec.path, spec.tool, manifest, dry_run=dry_run)
        if action:
            actions.append(action)

    # Launcher wrapper, Claude agent, output style, Codex profile, OpenCode agent
    for key in list(created):
        path = Path(key)
        owner = _override_owner(path, base)
        if owner not in tools:
            continue
        if path.exists():
            if not dry_run:
                path.unlink()
            actions.append(SetupAction("override", owner, path, removed, "created by setup"))
        created.remove(key)
    for key, backup_str in list(modified.items()):
        path = Path(key)
        owner = _override_owner(path, base)
        backup = Path(backup_str) if backup_str else None
        if owner not in tools or not (backup and backup.is_file()):
            continue
        if not dry_run:
            path.write_text(backup.read_text(encoding="utf-8"), encoding="utf-8")
            backup.unlink()
        actions.append(SetupAction("override", owner, path, restored, f"from {backup.name}"))
        del modified[key]

    return actions


def undo_setup(
    root: Path,
    *,
    tools: Iterable[str] | None = None,
    scope: str = "user",
    home: Path | None = None,
    dry_run: bool = False,
) -> list[SetupAction]:
    """Go back to each CLI's vanilla system prompt, keeping Moralmaxxing's config and skills."""
    if scope not in ("repo", "user", "all"):
        raise ValueError(f"Unsupported scope: {scope!r} (expected repo, user, or all)")
    wanted = tuple(tools) if tools else SUPPORTED_TOOLS
    unknown = set(wanted) - set(SUPPORTED_TOOLS)
    if unknown:
        raise ValueError(f"Unsupported tool(s): {', '.join(sorted(unknown))}")

    root_dir = root.resolve()
    home_dir = (home or Path.home()).resolve()
    actions: list[SetupAction] = []
    for sc in ("repo", "user") if scope == "all" else (scope,):
        base = root_dir if sc == "repo" else home_dir
        manifest = load_manifest(base)
        actions.extend(_undo_scope(base, root_dir, home_dir, sc, wanted, manifest, dry_run=dry_run))
        if not dry_run and manifest_path(base).is_file():
            save_manifest(base, manifest)
    return actions


def uninstall_setup(
    root: Path,
    *,
    scope: str = "user",
    home: Path | None = None,
    dry_run: bool = True,
) -> list[SetupAction]:
    """Reverse changes recorded in Moralmaxxing's manifest."""
    if scope not in ("repo", "user", "all"):
        raise ValueError(f"Unsupported scope: {scope!r} (expected repo, user, or all)")

    root_dir = root.resolve()
    home_dir = (home or Path.home()).resolve()
    scopes = ("repo", "user") if scope == "all" else (scope,)
    actions: list[SetupAction] = []

    for sc in scopes:
        base = root_dir if sc == "repo" else home_dir
        m_path = manifest_path(base)
        if not m_path.is_file():
            actions.append(SetupAction("manifest", "all", m_path, "missing", "No manifest found"))
            continue

        manifest = load_manifest(base)
        actions.extend(
            _undo_scope(base, root_dir, home_dir, sc, SUPPORTED_TOOLS, manifest, dry_run=dry_run)
        )

        # Restore any other JSON settings
        for entry in manifest.get("json_settings", []):
            target = Path(str(entry["path"]))
            key = str(entry["key"])
            if not target.is_file():
                continue
            status = "would-restore" if dry_run else "restored"
            if not dry_run:
                data = json.loads(target.read_text(encoding="utf-8"))
                if entry.get("had_key"):
                    data[key] = entry.get("previous_value")
                else:
                    data.pop(key, None)
                target.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
            actions.append(SetupAction("settings", "all", target, status, f"revert key '{key}'"))

        # Restore modified files from backups
        for target_str, bak_str in manifest.get("modified_files", {}).items():
            target = Path(target_str)
            bak = Path(bak_str) if bak_str else None
            if bak and bak.is_file():
                status = "would-restore" if dry_run else "restored"
                if not dry_run:
                    target.write_text(bak.read_text(encoding="utf-8"), encoding="utf-8")
                    bak.unlink(missing_ok=True)
                actions.append(SetupAction("instructions", "all", target, status, f"from {bak.name}"))

        # Remove created files
        for created_str in manifest.get("created_files", []):
            created = Path(created_str)
            if not created.exists():
                continue
            status = "would-remove" if dry_run else "removed"
            if not dry_run:
                created.unlink(missing_ok=True)
            actions.append(SetupAction("file", "all", created, status, "created by setup"))

        if not dry_run:
            m_path.unlink(missing_ok=True)
        actions.append(SetupAction("manifest", "all", m_path, "would-remove" if dry_run else "removed", ""))

    return actions
