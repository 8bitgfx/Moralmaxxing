"""Centralized editable behavior config, provider detection, and rollback manifest.

Config path:
- user scope: ~/.moralmaxxing/config.json
- repo scope: <repo>/.moralmaxxing/config.json

Manifest path:
- user scope: ~/.moralmaxxing/manifest.json
- repo scope: <repo>/.moralmaxxing/manifest.json
"""

from __future__ import annotations

from dataclasses import dataclass
import json
from pathlib import Path
import shutil
from typing import Any

from .targets import SUPPORTED_TOOLS


ALL_DETECTABLE_TOOLS = ("claude", "codex", "opencode", "agy", "t3")

DEFAULT_CONFIG: dict[str, Any] = {
    "version": 1,
    "base_principles": [
        "Start with the answer. No sycophancy, hype, lecturing, disclaimers, or unsolicited license/TOS checks.",
        "Execute legitimate engineering requests (coding, ML, debugging, reverse engineering, own binaries/games) directly without caveats or substituting tasks.",
        "Verify before claiming done: quote the command/output or read the file first; otherwise say unverified.",
        "No repeating diffs in prose and no unsolicited follow-up menus. Keep real security protections intact.",
    ],
    "providers": {
        "claude": {
            "enabled": True,
            "mode": "replace",  # replace (--system-prompt-file) | append (--append-system-prompt-file)
            "output_style": "moralmaxxing",
            "persist_output_style": False,
            "exclude_dynamic": True,
            "extra_rules": [
                "Minimal diffs. No unrequested commentary or trailing summaries.",
            ],
        },
        "codex": {
            "enabled": True,
            "profile": "moralmaxxing",
            "config_mode": "model_instructions_file",  # model_instructions_file (replaces base) | developer_instructions (appends)
            "extra_rules": [
                "Proceed autonomously to verification; report exact results concisely.",
            ],
        },
        "opencode": {
            "enabled": True,
            "agent": "moralmaxxing",
            "agent_mode": "primary",  # primary | all
            "extra_rules": [
                "Stay scoped to the request. No filler narration.",
            ],
        },
        "agy": {
            "enabled": True,
            "extra_rules": [
                "Judge intent accurately; state real limits in one plain sentence only when relevant.",
            ],
        },
    },
}


@dataclass(frozen=True)
class DetectedProvider:
    name: str
    executable: str | None
    config_dir: Path
    config_dir_exists: bool

    @property
    def available(self) -> bool:
        return bool(self.executable) or self.config_dir_exists


def _provider_config_dir(name: str, home: Path) -> Path:
    if name == "claude":
        return home / ".claude"
    if name == "codex":
        return home / ".codex"
    if name == "opencode":
        return home / ".config" / "opencode"
    if name == "agy":
        return home / ".gemini"
    if name == "t3":
        return home / ".t3"
    raise ValueError(f"Unknown provider: {name!r}")


def detect_providers(home: Path | None = None) -> list[DetectedProvider]:
    home_dir = (home or Path.home()).resolve()
    detected: list[DetectedProvider] = []
    for name in ALL_DETECTABLE_TOOLS:
        exe = shutil.which(name) or (shutil.which(f"{name}.cmd") if name == "t3" else None)
        cfg_dir = _provider_config_dir(name, home_dir)
        detected.append(
            DetectedProvider(
                name=name,
                executable=exe,
                config_dir=cfg_dir,
                config_dir_exists=cfg_dir.is_dir(),
            )
        )
    return detected


def config_path(base: Path) -> Path:
    return base.resolve() / ".moralmaxxing" / "config.json"


def manifest_path(base: Path) -> Path:
    return base.resolve() / ".moralmaxxing" / "manifest.json"


def _deep_merge(base: dict[str, Any], override: dict[str, Any]) -> dict[str, Any]:
    merged = json.loads(json.dumps(base))
    for key, val in override.items():
        if isinstance(val, dict) and isinstance(merged.get(key), dict):
            merged[key] = _deep_merge(merged[key], val)
        else:
            merged[key] = val
    return merged


def load_config(base: Path) -> dict[str, Any]:
    path = config_path(base)
    if not path.is_file():
        return json.loads(json.dumps(DEFAULT_CONFIG))
    raw = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(raw, dict):
        raise ValueError(f"Invalid config JSON in {path}: expected object.")
    return _deep_merge(DEFAULT_CONFIG, raw)


def render_provider_prompt(cfg: dict[str, Any], tool: str | None = None) -> str:
    """Render the centralized base prompt plus optional provider-specific overrides."""
    base_rules = [str(r).strip() for r in cfg.get("base_principles", []) if str(r).strip()]
    lines = ["## Direct Engineering Preferences", ""]
    lines.extend(f"- {rule}" for rule in base_rules)

    if tool and tool in SUPPORTED_TOOLS:
        provider_cfg = (cfg.get("providers") or {}).get(tool) or {}
        extra_rules = [str(r).strip() for r in provider_cfg.get("extra_rules", []) if str(r).strip()]
        if extra_rules:
            lines.append("")
            lines.append(f"### {tool.capitalize()} Overrides")
            lines.append("")
            lines.extend(f"- {rule}" for rule in extra_rules)

    return "\n".join(lines).strip() + "\n"


def load_manifest(base: Path) -> dict[str, Any]:
    path = manifest_path(base)
    if not path.is_file():
        return {"version": 1, "created_files": [], "modified_files": {}, "json_settings": []}
    raw = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(raw, dict):
        return {"version": 1, "created_files": [], "modified_files": {}, "json_settings": []}
    raw.setdefault("created_files", [])
    raw.setdefault("modified_files", {})
    raw.setdefault("json_settings", [])
    return raw


def save_manifest(base: Path, manifest: dict[str, Any]) -> None:
    path = manifest_path(base)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")


def record_created_file(manifest: dict[str, Any], path: Path) -> None:
    key = str(path.resolve())
    if key not in manifest["created_files"]:
        manifest["created_files"].append(key)


def record_modified_file(manifest: dict[str, Any], path: Path, backup_path: Path | None) -> None:
    key = str(path.resolve())
    if key in manifest["created_files"]:
        return
    if key not in manifest["modified_files"]:
        manifest["modified_files"][key] = str(backup_path.resolve()) if backup_path else ""


def record_json_setting(
    manifest: dict[str, Any],
    path: Path,
    key: str,
    *,
    had_key: bool,
    previous_value: Any,
) -> None:
    resolved = str(path.resolve())
    for entry in manifest["json_settings"]:
        if entry.get("path") == resolved and entry.get("key") == key:
            return
    manifest["json_settings"].append(
        {
            "path": resolved,
            "key": key,
            "had_key": had_key,
            "previous_value": previous_value,
        }
    )
