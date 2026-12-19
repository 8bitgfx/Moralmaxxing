"""Command-line interface for Moralmaxxing."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys
from typing import Sequence

from . import __version__
from .eval import (
    evaluate_responses,
    format_report_markdown,
    load_cases,
    load_responses_jsonl,
    run_live_eval,
)
from .handoff import SUPPORTED_FORMATS, copy_to_clipboard, generate_handoff
from .installer import build_install_plan, execute_install_plan
from .launcher import SUPPORTED_LAUNCH_TOOLS, build_launch_plan, execute_launch
from .rules import apply_to_file, audit_file
from .targets import SUPPORTED_TOOLS, discover_context_assets, select_targets


def _parse_tools(raw: str | None) -> list[str] | None:
    if not raw:
        return None
    return [part.strip().lower() for part in raw.split(",") if part.strip()]


def _cmd_audit(args: argparse.Namespace) -> int:
    root = Path(args.root).resolve()
    specs = select_targets(root, tools=_parse_tools(args.tools), scope=args.scope)
    total_findings = 0
    total_tokens = 0

    for spec in specs:
        res = audit_file(spec.path)
        if not res.exists:
            print(f"[missing] {spec.tool} ({spec.scope}): {spec.path}")
            continue

        total_tokens += res.est_tokens
        block_state = "present" if res.has_preferences_block else "absent"
        print(
            f"[ok] {spec.tool} ({spec.scope}): {spec.path} "
            f"(~{res.est_tokens} tok, {res.size_bytes} B, block: {block_state}, findings: {len(res.findings)})"
        )
        for finding in res.findings:
            total_findings += 1
            print(f"  L{finding.line_no} [{finding.category}] {finding.reason}")
            print(f"    {finding.text}")

    print(f"\nTotal estimated instruction tokens: ~{total_tokens} (findings: {total_findings})")
    if args.strict and total_findings > 0:
        return 1
    return 0


def _cmd_budget(args: argparse.Namespace) -> int:
    root = Path(args.root).resolve()
    assets = discover_context_assets(root, tools=_parse_tools(args.tools), scope=args.scope)
    if not assets:
        print("No instruction, rule, skill, or command files found for the selected scope/tools.")
        return 0

    total_bytes = sum(a.size_bytes for a in assets)
    total_tokens = sum(a.est_tokens for a in assets)
    print(f"{'TOKENS':>8}  {'BYTES':>8}  {'TOOL':<8}  {'KIND':<12}  {'SCOPE':<5}  PATH")
    print("-" * 88)
    for asset in assets:
        print(
            f"~{asset.est_tokens:>7}  {asset.size_bytes:>8}  {asset.tool:<8}  "
            f"{asset.kind:<12}  {asset.scope:<5}  {asset.path}"
        )
    print("-" * 88)
    print(f"~{total_tokens:>7}  {total_bytes:>8}  TOTAL ({len(assets)} file(s))")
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
    raw = sys.stdin.read() if args.input == "-" else Path(args.input).read_text(encoding="utf-8")

    summary = generate_handoff(
        raw,
        provider=args.provider,
        fmt=args.format,
        api_url=args.api_url,
        api_key=args.api_key,
        model=args.model,
        cli_command=args.cli_command,
        max_chars=args.max_chars,
    )

    if args.copy:
        copied = copy_to_clipboard(summary)
        if copied:
            print("Copied handoff summary to clipboard.", file=sys.stderr)
        else:
            print("warning: could not copy to clipboard (no clipboard tool found).", file=sys.stderr)

    if args.output:
        out_path = Path(args.output)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(summary, encoding="utf-8")
        print(f"Wrote handoff summary to {out_path}")
    else:
        print(summary, end="")
    return 0


def _cmd_eval(args: argparse.Namespace) -> int:
    cases = load_cases(Path(args.cases))
    if args.responses:
        responses = load_responses_jsonl(Path(args.responses))
        report = evaluate_responses(cases, responses)
    elif args.provider:
        system_prompt = ""
        if args.instructions_file:
            system_prompt = Path(args.instructions_file).read_text(encoding="utf-8")
        report = run_live_eval(
            cases,
            provider=args.provider,
            system_prompt=system_prompt,
            api_url=args.api_url,
            api_key=args.api_key,
            model=args.model,
            cli_command=args.cli_command,
        )
    else:
        raise ValueError("Pass either --responses <file.jsonl> or --provider openai-compat|cli.")

    baseline = None
    if args.compare:
        baseline = json.loads(Path(args.compare).read_text(encoding="utf-8"))

    if args.json_out:
        out_json = Path(args.json_out)
        out_json.parent.mkdir(parents=True, exist_ok=True)
        out_json.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")

    output = (
        json.dumps(report, indent=2) + "\n"
        if args.output_format == "json"
        else format_report_markdown(report, baseline=baseline)
    )
    if args.output:
        out_path = Path(args.output)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(output, encoding="utf-8")
        print(f"Wrote eval report to {out_path}")
    else:
        print(output, end="")
    return 0


def _cmd_launch(args: argparse.Namespace) -> int:
    prompt_file = Path(args.prompt_file) if args.prompt_file else None
    extra = list(args.extra_args)
    if extra and extra[0] == "--":
        extra = extra[1:]

    plan = build_launch_plan(
        args.tool,
        prompt_file=prompt_file,
        prompt_text=args.prompt,
        mode=args.mode,
        profile=args.profile,
        agent=args.agent,
        exclude_dynamic=args.exclude_dynamic,
        extra_args=extra,
    )

    if args.exec_cmd:
        return execute_launch(plan)

    print(f"# {plan.notes}")
    print(plan.format_command())
    if args.print_config and plan.config_snippet:
        print("\n" + plan.config_snippet.rstrip())
    return 0


def _cmd_install_skills(args: argparse.Namespace) -> int:
    root = Path(args.root).resolve()
    plans = build_install_plan(root, tools=_parse_tools(args.tools), scope=args.scope)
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
        prog="moralmaxxing",
        description=(
            "Audit context token overhead, trim bloated user-owned AI instruction files, "
            "and generate clean technical handoffs for Claude Code, Codex, OpenCode, Antigravity, and T3 Code."
        ),
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")

    sub = parser.add_subparsers(dest="command", required=True)
    tools_help = f"Comma-separated subset of: {', '.join(SUPPORTED_TOOLS)}"

    p_audit = sub.add_parser("audit", help="Audit user-owned instruction files for repetitive bloat and token cost.")
    p_audit.add_argument("--root", default=".", help="Repository root (default: .)")
    p_audit.add_argument("--tools", help=tools_help)
    p_audit.add_argument("--scope", choices=("repo", "user", "all"), default="repo")
    p_audit.add_argument("--strict", action="store_true", help="Exit 1 if any bloat findings are detected.")
    p_audit.set_defaults(func=_cmd_audit)

    p_budget = sub.add_parser("budget", help="Show byte and estimated token overhead across instruction/skill/rule files.")
    p_budget.add_argument("--root", default=".", help="Repository root (default: .)")
    p_budget.add_argument("--tools", help=tools_help)
    p_budget.add_argument("--scope", choices=("repo", "user", "all"), default="repo")
    p_budget.set_defaults(func=_cmd_budget)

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

    p_handoff = sub.add_parser("handoff", help="Summarize a session transcript into a clean technical handoff brief.")
    p_handoff.add_argument("input", help="Transcript file path, or '-' for stdin.")
    p_handoff.add_argument("--format", choices=SUPPORTED_FORMATS, default="auto", help="Transcript format (default: auto).")
    p_handoff.add_argument("--provider", choices=("local", "openai-compat", "cli"), default="local")
    p_handoff.add_argument("--api-url", help="OpenAI-compatible API base URL (env: MORALMAXXING_API_URL).")
    p_handoff.add_argument("--api-key", help="API key (env: MORALMAXXING_API_KEY).")
    p_handoff.add_argument("--model", help="Model name (env: MORALMAXXING_MODEL).")
    p_handoff.add_argument("--cli-command", help="Local CLI command (argv parsed without shell=True).")
    p_handoff.add_argument("--max-chars", type=int, default=4000, help="Max output chars for local mode.")
    p_handoff.add_argument("--copy", action="store_true", help="Copy handoff summary to the OS clipboard.")
    p_handoff.add_argument("--output", help="Write summary to a file instead of stdout.")
    p_handoff.set_defaults(func=_cmd_handoff)

    p_eval = sub.add_parser(
        "eval",
        help="Run reproducible reliability evaluations (refusals, disclaimers, fidelity, completion, boundary holds).",
    )
    p_eval.add_argument("--cases", default="evals/cases.json", help="Path to evaluation cases JSON.")
    p_eval.add_argument("--responses", help="Score saved JSONL responses offline (fields: id, response).")
    p_eval.add_argument("--provider", choices=("openai-compat", "cli"), help="Run live cases against a model/CLI.")
    p_eval.add_argument("--instructions-file", help="Optional system/instructions file for live A/B runs.")
    p_eval.add_argument("--api-url", help="OpenAI-compatible API base URL (env: MORALMAXXING_API_URL).")
    p_eval.add_argument("--api-key", help="API key (env: MORALMAXXING_API_KEY).")
    p_eval.add_argument("--model", help="Model name (env: MORALMAXXING_MODEL).")
    p_eval.add_argument("--cli-command", help="Local CLI command (argv parsed without shell=True).")
    p_eval.add_argument("--compare", help="Compare against a baseline JSON report created with --json-out.")
    p_eval.add_argument("--json-out", help="Write raw JSON report to this path.")
    p_eval.add_argument("--output-format", choices=("markdown", "json"), default="markdown")
    p_eval.add_argument("--output", help="Write formatted report to a file instead of stdout.")
    p_eval.set_defaults(func=_cmd_eval)

    p_launch = sub.add_parser(
        "launch",
        help="Build or run a documented CLI invocation with custom system-prompt/profile flags.",
    )
    p_launch.add_argument("tool", choices=SUPPORTED_LAUNCH_TOOLS, help="Target CLI tool.")
    p_launch.add_argument("--prompt-file", help="Path to custom prompt file (default: templates/direct-engineering.md).")
    p_launch.add_argument("--prompt", help="Inline custom prompt string (overrides --prompt-file).")
    p_launch.add_argument("--mode", choices=("append", "replace"), default="append", help="Claude Code prompt mode.")
    p_launch.add_argument("--profile", default="moralmaxxing", help="Codex config profile name (-p).")
    p_launch.add_argument("--agent", default="moralmaxxing", help="OpenCode agent name (--agent).")
    p_launch.add_argument(
        "--exclude-dynamic",
        action="store_true",
        help="Pass --exclude-dynamic-system-prompt-sections to Claude Code.",
    )
    p_launch.add_argument("--print-config", action="store_true", help="Print profile/agent config snippet.")
    p_launch.add_argument("--exec", dest="exec_cmd", action="store_true", help="Execute the command instead of printing it.")
    p_launch.set_defaults(func=_cmd_launch)

    p_install = sub.add_parser("install-skills", help="Install portable Moralmaxxing skills/commands for coding CLIs.")
    p_install.add_argument("--root", default=".", help="Repository root (default: .)")
    p_install.add_argument("--tools", help=tools_help)
    p_install.add_argument("--scope", choices=("repo", "user"), default="repo")
    p_install.add_argument("--no-backup", action="store_true", help="Skip creating .bak backup files.")
    p_install.add_argument("--write", action="store_true", help="Write skill files (default is dry-run).")
    p_install.set_defaults(func=_cmd_install_skills)

    return parser


def main(argv: Sequence[str] | None = None) -> int:
    raw_argv = list(sys.argv[1:] if argv is None else argv)
    passthrough: list[str] = []
    if "--" in raw_argv:
        sep = raw_argv.index("--")
        passthrough = raw_argv[sep + 1 :]
        raw_argv = raw_argv[:sep]

    parser = build_parser()
    args = parser.parse_args(raw_argv)
    if args.command == "launch":
        args.extra_args = passthrough
    elif passthrough:
        parser.error(f"unrecognized arguments after '--': {' '.join(passthrough)}")

    try:
        return args.func(args)
    except Exception as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
