"""Command-line interface for signal-handoff."""

from __future__ import annotations

import argparse
from pathlib import Path
import sys
from typing import Sequence

from . import __version__
from .handoff import generate_handoff
from .installer import build_install_plan, execute_install_plan
from .rules import apply_to_file, audit_file
from .targets import SUPPORTED_TOOLS, select_targets


def _parse_tools(raw: str | None) -> list[str] | None:
    if not raw:
        return None
    return [part.strip().lower() for part in raw.split(",") if part.strip()]


def _cmd_audit(args: argparse.Namespace) -> int:
    root = Path(args.root).resolve()
    specs = select_targets(root, tools=_parse_tools(args.tools), scope=args.scope)
    total_findings = 0

    for spec in specs:
        res = audit_file(spec.path)
        if not res.exists:
            print(f"[missing] {spec.tool} ({spec.scope}): {spec.path}")
            continue

        block_state = "present" if res.has_preferences_block else "absent"
        print(
            f"[ok] {spec.tool} ({spec.scope}): {spec.path} "
            f"(direct-engineering block: {block_state}, findings: {len(res.findings)})"
        )
        for finding in res.findings:
            total_findings += 1
            print(f"  L{finding.line_no} [{finding.category}] {finding.reason}")
            print(f"    {finding.text}")

    if args.strict and total_findings > 0:
        return 1
    return 0


def _cmd_apply(args: argparse.Namespace) -> int:
    root = Path(args.root).resolve()
    specs = select_targets(root, tools=_parse_tools(args.tools), scope=args.scope)
    dry_run = not args.write
    any_change = False

    for spec in specs:
        if not spec.path.exists() and not args.create:
            print(f"[skip] {spec.tool}: {spec.path} (does not exist; pass --create to create)")
            continue
        changed, diff, findings = apply_to_file(
            spec.path,
            remove_flagged=args.remove_flagged,
            add_block=not args.no_block,
            dry_run=dry_run,
            backup=not args.no_backup,
        )
        if not changed:
            print(f"[unchanged] {spec.tool}: {spec.path}")
            continue

        any_change = True
        label = "would-update" if dry_run else "updated"
        print(f"[{label}] {spec.tool}: {spec.path} (flagged lines: {len(findings)})")
        if diff:
            print(diff, end="" if diff.endswith("\n") else "\n")

    if dry_run and any_change:
        print("\nDry run only. Re-run with --write to apply changes (backups written as .bak).")
    return 0


def _cmd_handoff(args: argparse.Namespace) -> int:
    if args.input == "-":
        raw = sys.stdin.read()
    else:
        raw = Path(args.input).read_text(encoding="utf-8")

    summary = generate_handoff(
        raw,
        provider=args.provider,
        api_url=args.api_url,
        api_key=args.api_key,
        model=args.model,
        cli_command=args.cli_command,
        max_chars=args.max_chars,
    )

    if args.output:
        out_path = Path(args.output)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(summary, encoding="utf-8")
        print(f"Wrote handoff summary to {out_path}")
    else:
        print(summary, end="")
    return 0


def _cmd_install_skills(args: argparse.Namespace) -> int:
    root = Path(args.root).resolve()
    plans = build_install_plan(
        root,
        tools=_parse_tools(args.tools),
        scope=args.scope,
    )
    dry_run = not args.write
    results = execute_install_plan(plans, dry_run=dry_run, backup=not args.no_backup)
    has_missing = False
    for plan, status in results:
        if status.startswith("missing-source:"):
            has_missing = True
        print(f"[{status}] {plan.tool}: {plan.destination} ({plan.description})")

    if dry_run:
        print("\nDry run only. Re-run with --write to install skill files.")
    return 1 if has_missing else 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="signal-handoff",
        description=(
            "Audit/trim user-owned AI instruction files and generate concise "
            "technical context handoffs for Claude Code, Codex, OpenCode, Antigravity, and T3 Code."
        ),
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")

    sub = parser.add_subparsers(dest="command", required=True)

    tools_help = f"Comma-separated subset of: {', '.join(SUPPORTED_TOOLS)}"

    p_audit = sub.add_parser("audit", help="Audit user-owned instruction files for repetitive bloat.")
    p_audit.add_argument("--root", default=".", help="Repository root (default: .)")
    p_audit.add_argument("--tools", help=tools_help)
    p_audit.add_argument("--scope", choices=("repo", "user", "all"), default="repo")
    p_audit.add_argument("--strict", action="store_true", help="Exit 1 if any bloat findings are detected.")
    p_audit.set_defaults(func=_cmd_audit)

    p_apply = sub.add_parser("apply", help="Preview or apply direct-engineering preferences and optional trims.")
    p_apply.add_argument("--root", default=".", help="Repository root (default: .)")
    p_apply.add_argument("--tools", help=tools_help)
    p_apply.add_argument("--scope", choices=("repo", "user", "all"), default="repo")
    p_apply.add_argument("--create", action="store_true", help="Create missing instruction files.")
    p_apply.add_argument("--remove-flagged", action="store_true", help="Remove flagged repetitive bloat lines.")
    p_apply.add_argument("--no-block", action="store_true", help="Do not insert/update the direct-engineering block.")
    p_apply.add_argument("--no-backup", action="store_true", help="Skip creating .bak backup files.")
    p_apply.add_argument("--write", action="store_true", help="Write changes (default is dry-run).")
    p_apply.set_defaults(func=_cmd_apply)

    p_handoff = sub.add_parser("handoff", help="Summarize a transcript into a concise technical handoff brief.")
    p_handoff.add_argument("input", help="Transcript file path (text, Markdown, JSONL), or '-' for stdin.")
    p_handoff.add_argument("--provider", choices=("local", "openai-compat", "cli"), default="local")
    p_handoff.add_argument("--api-url", help="OpenAI-compatible API base URL (env: SIGNAL_HANDOFF_API_URL).")
    p_handoff.add_argument("--api-key", help="API key (env: SIGNAL_HANDOFF_API_KEY).")
    p_handoff.add_argument("--model", help="Model name (env: SIGNAL_HANDOFF_MODEL).")
    p_handoff.add_argument("--cli-command", help="Local CLI command (argv parsed without shell=True).")
    p_handoff.add_argument("--max-chars", type=int, default=4000, help="Max output chars for local mode.")
    p_handoff.add_argument("--output", help="Write summary to a file instead of stdout.")
    p_handoff.set_defaults(func=_cmd_handoff)

    p_install = sub.add_parser("install-skills", help="Install portable skills/commands for coding CLIs.")
    p_install.add_argument("--root", default=".", help="Repository root (default: .)")
    p_install.add_argument("--tools", help=tools_help)
    p_install.add_argument("--scope", choices=("repo", "user"), default="repo")
    p_install.add_argument("--no-backup", action="store_true", help="Skip creating .bak backup files.")
    p_install.add_argument("--write", action="store_true", help="Write skill files (default is dry-run).")
    p_install.set_defaults(func=_cmd_install_skills)

    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return args.func(args)
    except Exception as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
