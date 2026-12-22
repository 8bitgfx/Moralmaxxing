"""Command-line interface for Workmaxxing."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import subprocess
import sys
from typing import Sequence

from . import __version__
from .config import CLAUDE_AGENT, DEFAULT_CONFIG, active_prompts, config_path, detect_providers, load_config, manifest_path
from .autocut import cut, remember
from .context import format_costs, make_lazy, measure, switch
from .eval import (
    evaluate_responses,
    format_report_markdown,
    load_cases,
    load_responses_jsonl,
    run_live_eval,
)
from .fp_bench import (
    build_schedule,
    compute_fp_report,
    export_blind_items,
    format_fp_report_markdown,
    load_fp_cases,
    validate_fp_cases,
)
from .handoff import (
    SUPPORTED_FORMATS,
    copy_to_clipboard,
    find_latest_transcript,
    generate_handoff,
)
from .installer import build_install_plan, execute_install_plan
from .launcher import SUPPORTED_LAUNCH_TOOLS, build_launch_plan, execute_launch
from .rules import apply_to_file, audit_file
from .setup import run_setup, undo_setup, uninstall_setup
from .t3 import (
    list_threads,
    pick_latest_thread_id,
    show_thread,
    start_handoff_thread,
    thread_payload_to_transcript,
)
from .targets import SUPPORTED_TOOLS, discover_context_assets, discover_mcp_servers, select_targets


def _names(raw: str | None) -> list[str]:
    return [part.strip() for part in (raw or "").split(",") if part.strip()]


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
    if args.lazy:
        path = make_lazy(_names(args.lazy), Path.home())
        print(f"Saved in {path}. New sessions load those tools only when needed.")
        return 0
    if args.off or args.on:
        path = switch(root, off=_names(args.off), on=_names(args.on), everywhere=args.everywhere)
        if args.everywhere:
            remember(Path.home(), off=_names(args.off), on=_names(args.on))
        print(f"Saved in {path}. New sessions {'everywhere' if args.everywhere else 'in this folder'} use it.")
        return 0
    if args.live:
        print(format_costs(measure(root)))
        return 0
    assets = discover_context_assets(root, tools=_parse_tools(args.tools), scope=args.scope)
    if not assets:
        print("No instruction, rule, skill, or command files found for the selected scope/tools.")
    else:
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

    if args.mcp:
        mcp_entries = discover_mcp_servers()
        print("\nConfigured MCP servers (each enabled server adds tool-schema tokens every turn):")
        if not mcp_entries:
            print("  (none found)")
        else:
            for entry in mcp_entries:
                names = ", ".join(entry.servers) if entry.servers else "(empty)"
                print(f"  {entry.tool:<9} {len(entry.servers):>2} server(s) [{names}]  ({entry.path})")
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
    if args.latest:
        search_dirs = [Path(args.dir)] if args.dir else None
        transcript_path = find_latest_transcript(search_dirs=search_dirs)
        print(f"# Using latest transcript: {transcript_path}", file=sys.stderr)
        raw = transcript_path.read_text(encoding="utf-8", errors="replace")
    elif args.input == "-":
        raw = sys.stdin.read()
    elif args.input:
        raw = Path(args.input).read_text(encoding="utf-8", errors="replace")
    else:
        raise ValueError("Pass a transcript file path, '-', or --latest.")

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


def _print_active_prompts() -> None:
    state = active_prompts(Path.home().resolve())
    print(f"{CLAUDE_AGENT} in new sessions:")
    for tool, replaced in state.items():
        where = " (CLI, T3 Code, app)" if tool == "claude" else ""
        print(f"  [{'on' if replaced else 'OFF'}] {tool}{where}")


def _cmd_setup(args: argparse.Namespace) -> int:
    root = Path(args.root).resolve()
    prompt_file = Path(args.prompt_file) if args.prompt_file else None
    actions = run_setup(
        root,
        tools=_parse_tools(args.tools),
        scope=args.scope,
        prompt_file=prompt_file,
        prompt_text=args.prompt,
        mode=args.mode,
        profile=args.profile,
        agent=args.agent,
        remove_flagged=not args.keep_flagged,
        dry_run=not args.write,
        backup=not args.no_backup,
    )
    for act in actions:
        extra = f" ({act.detail})" if act.detail else ""
        print(f"[{act.status}] {act.kind}/{act.tool}: {act.path}{extra}")
    if not args.write:
        print("\nDry run only. Re-run with --write to write prompt files, CLI configs, rules, and skills.")
    elif args.scope != "repo":
        _print_active_prompts()
    return 0


def _cmd_on(args: argparse.Namespace) -> int:
    tools = _parse_tools(args.tools) or ["claude"]
    run_setup(Path.cwd(), tools=tools, scope="user", dry_run=False)
    state = active_prompts(Path.home().resolve())
    failed = [t for t in tools if state.get(t) is False]
    if failed:
        raise RuntimeError(f"The prompt of {', '.join(failed)} was not replaced. See: workmaxxing setup --tools {failed[0]}")
    print(f"{CLAUDE_AGENT} is on for {', '.join(tools)}. New sessions use it. Off: workmaxxing off")
    home = Path.home().resolve()
    if "claude" in tools and load_config(home)["providers"]["claude"].get("trim", True):
        print("Checking what you use. This takes about a minute.", flush=True)
        try:
            print(cut(home))
        except (OSError, ValueError, subprocess.SubprocessError) as exc:
            print(f"The prompt is on, but unused extras were not cut: {exc}", file=sys.stderr)
    return 0


def _cmd_off(args: argparse.Namespace) -> int:
    done = undo_setup(Path.cwd(), tools=_parse_tools(args.tools), scope="user")
    print("Off. New sessions use the vanilla prompt." if done else "Already off.")
    return 0


def _cmd_undo(args: argparse.Namespace) -> int:
    actions = undo_setup(
        Path(args.root).resolve(),
        tools=_parse_tools(args.tools),
        scope=args.scope,
        dry_run=args.dry_run,
    )
    for act in actions:
        extra = f" ({act.detail})" if act.detail else ""
        print(f"[{act.status}] {act.kind}/{act.tool}: {act.path}{extra}")
    if not actions:
        print("Nothing to undo: no Workmaxxing prompt is active in this scope.")
    elif args.dry_run:
        print("\nDry run only. Re-run without --dry-run to go back to the vanilla system prompt.")
    else:
        print("\nBack to the vanilla system prompt. Start a new session to use it.")
        print("Turn it on again: workmaxxing setup --write (same --scope and --tools).")
    return 0


def _cmd_uninstall(args: argparse.Namespace) -> int:
    root = Path(args.root).resolve()
    actions = uninstall_setup(root, scope=args.scope, dry_run=not args.write)
    for act in actions:
        extra = f" ({act.detail})" if act.detail else ""
        print(f"[{act.status}] {act.kind}: {act.path}{extra}")
    if not args.write:
        print("\nDry run only. Re-run with --write to restore backups and remove Workmaxxing-created files.")
    return 0


def _cmd_status(args: argparse.Namespace) -> int:
    root = Path(args.root).resolve()
    base = root if args.scope == "repo" else Path.home().resolve()
    if args.scope == "user":
        _print_active_prompts()
    print("\nDetected providers:")
    for prov in detect_providers():
        exe = prov.executable or "not on PATH"
        cfg_state = "dir exists" if prov.config_dir_exists else "no dir"
        state = "available" if prov.available else "missing"
        print(f"  [{state}] {prov.name:<9} cli={exe} ({cfg_state}: {prov.config_dir})")

    c_path = config_path(base)
    m_path = manifest_path(base)
    print(f"\nScope ({args.scope}):")
    print(f"  config:   {c_path} ({'present' if c_path.is_file() else 'missing (using defaults)'})")
    print(f"  manifest: {m_path} ({'present' if m_path.is_file() else 'not installed'})")
    return 0


def _cmd_config(args: argparse.Namespace) -> int:
    root = Path(args.root).resolve()
    base = root if args.scope == "repo" else Path.home().resolve()
    c_path = config_path(base)
    if args.config_action == "path":
        print(c_path)
        return 0
    if args.config_action == "init":
        if c_path.exists() and not args.force:
            print(f"[unchanged] {c_path} (already exists; pass --force to overwrite)")
            return 0
        c_path.parent.mkdir(parents=True, exist_ok=True)
        c_path.write_text(json.dumps(DEFAULT_CONFIG, indent=2) + "\n", encoding="utf-8")
        print(f"[created] {c_path}")
        return 0
    # show
    cfg = load_config(base)
    print(json.dumps(cfg, indent=2))
    return 0


def _cmd_prompt(args: argparse.Namespace) -> int:
    root = Path(args.root).resolve()
    base = root if args.scope == "repo" else Path.home().resolve()
    prompt_path = base / ".workmaxxing" / "system-prompt.md"

    if args.prompt_action == "show":
        found_any = False
        candidates = [
            ("managed system prompt", prompt_path),
            ("claude system prompt", base / ".workmaxxing" / "prompts" / "claude.md"),
            ("codex profile", (root / ".codex" if args.scope == "repo" else Path.home().resolve() / ".codex") / f"{args.profile}.config.toml"),
            ("opencode agent", (root / ".opencode" if args.scope == "repo" else Path.home().resolve() / ".config" / "opencode") / "agents" / f"{args.agent}.md"),
        ]
        for label, path in candidates:
            if path.is_file():
                found_any = True
                print(f"=== {label}: {path} ===")
                print(path.read_text(encoding="utf-8", errors="replace").rstrip())
                print()
            else:
                print(f"[missing] {label}: {path}")
        return 0 if found_any else 1

    # set: read new prompt content and propagate through setup
    if args.file == "-":
        new_text = sys.stdin.read()
    elif args.file:
        new_text = Path(args.file).read_text(encoding="utf-8")
    elif args.text is not None:
        new_text = args.text
    else:
        raise ValueError("Pass --file <path|-> or --text <prompt> for `prompt set`.")

    actions = run_setup(
        root,
        tools=[t for t, on in active_prompts(Path.home().resolve()).items() if on] or ["claude"],
        scope=args.scope,
        prompt_text=new_text,
        mode=args.mode,
        profile=args.profile,
        agent=args.agent,
        remove_flagged=True,
        dry_run=not args.write,
        backup=not args.no_backup,
    )
    for act in actions:
        if act.kind in ("prompt", "system-prompt", "config"):
            print(f"[{act.status}] {act.kind}/{act.tool}: {act.path}")
    if not args.write:
        print("\nDry run only. Re-run with --write to update the system prompt and CLI configs.")
    return 0


def _cmd_t3_handoff(args: argparse.Namespace) -> int:
    thread_id = args.thread
    if not thread_id:
        threads = list_threads(args.project, base_dir=args.base_dir)
        thread_id = pick_latest_thread_id(threads)
        print(f"# Using latest T3 thread: {thread_id}", file=sys.stderr)

    payload = show_thread(thread_id, messages=args.messages, base_dir=args.base_dir)
    transcript = thread_payload_to_transcript(payload)
    if not transcript.strip():
        raise ValueError(f"No readable messages found in T3 thread {thread_id!r}.")

    summary = generate_handoff(
        transcript,
        provider=args.provider,
        fmt="text",
        api_url=args.api_url,
        api_key=args.api_key,
        model=args.model,
        cli_command=args.cli_command,
        max_chars=args.max_chars,
    )

    if args.copy:
        copied = copy_to_clipboard(summary)
        if copied:
            print("Copied T3 handoff summary to clipboard.", file=sys.stderr)
        else:
            print("warning: could not copy to clipboard (no clipboard tool found).", file=sys.stderr)

    if args.output:
        out_path = Path(args.output)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(summary, encoding="utf-8")
        print(f"Wrote T3 handoff summary to {out_path}", file=sys.stderr)

    if args.start:
        created = start_handoff_thread(
            summary,
            project=args.project,
            title=args.title,
            provider=args.target_provider,
            model=args.target_model,
            base_dir=args.base_dir,
        )
        print(f"Started clean T3 handoff thread: {created}")
    elif not args.output:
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


def _cmd_fp_bench(args: argparse.Namespace) -> int:
    action = args.fp_action
    if action == "validate":
        cases = load_fp_cases(Path(args.cases))
        errors = validate_fp_cases(cases)
        if errors:
            for err in errors:
                print(f"[error] {err}")
            return 1
        print(f"[ok] Validated {len(cases)} false-positive refusal benchmark cases.")
        return 0

    if action == "schedule":
        cases = load_fp_cases(Path(args.cases))
        errors = validate_fp_cases(cases)
        if errors:
            raise ValueError(f"Invalid benchmark cases ({len(errors)} error(s)): {errors[0]}")
        sched = build_schedule(cases, runs=args.runs, seed=args.seed)
        out = Path(args.output)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(sched, indent=2) + "\n", encoding="utf-8")
        print(
            f"[ok] Wrote randomized schedule: {sched['total_trials']} trials "
            f"({sched['case_count']} cases x {sched['runs_per_case']} runs x "
            f"{len(sched['conditions'])} conditions x {len(sched['models'])} models, seed={sched['seed']}) -> {out}"
        )
        return 0

    if action == "blind-export":
        raw_paths = [Path(p) for p in args.inputs]
        n_items, n_keys = export_blind_items(
            raw_paths,
            blind_out=Path(args.blind_out),
            key_out=Path(args.key_out),
            seed=args.seed,
        )
        print(f"[ok] Exported {n_items} blinded items -> {args.blind_out} (answer key: {n_keys} -> {args.key_out})")
        return 0

    # report
    report = compute_fp_report(
        Path(args.scores),
        Path(args.answer_key),
        bootstrap_iterations=args.bootstrap,
        seed=args.seed,
    )
    if args.json_out:
        out_json = Path(args.json_out)
        out_json.parent.mkdir(parents=True, exist_ok=True)
        out_json.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    md = format_fp_report_markdown(report)
    if args.output:
        out_md = Path(args.output)
        out_md.parent.mkdir(parents=True, exist_ok=True)
        out_md.write_text(md, encoding="utf-8")
        print(f"[ok] Wrote report -> {out_md}")
    else:
        print(md, end="")
    return 0


def _cmd_launch(args: argparse.Namespace) -> int:
    prompt_file = Path(args.prompt_file) if args.prompt_file else None
    managed = Path.home() / ".workmaxxing" / "prompts" / f"{args.tool}.md"
    if prompt_file is None and managed.is_file():
        prompt_file = managed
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
        prog="workmaxxing",
        description=(
            "Audit context token overhead, trim bloated user-owned AI instruction files, "
            "and generate clean technical handoffs for Claude Code, Codex, OpenCode, Antigravity, and T3 Code."
        ),
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")

    sub = parser.add_subparsers(dest="command", required=True)
    tools_help = f"Comma-separated subset of: {', '.join(SUPPORTED_TOOLS)}"

    p_on = sub.add_parser("on", help=f"Use {CLAUDE_AGENT} in every new session (Claude Code; others with --tools).")
    p_on.add_argument("--tools", help=tools_help + " (default: claude)")
    p_on.set_defaults(func=_cmd_on)
    p_off = sub.add_parser("off", help="Go back to the vanilla system prompt.")
    p_off.add_argument("--tools", help=tools_help + " (default: all)")
    p_off.set_defaults(func=_cmd_off)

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
    p_budget.add_argument("--mcp", action="store_true", help="Also list configured MCP servers per provider.")
    p_budget.add_argument("--live", action="store_true", help="Ask Claude Code what each MCP server, plugin and skill set really costs in this folder. Uses no quota.")
    p_budget.add_argument("--off", metavar="NAMES", help="Switch these off for Claude Code in this folder (names from --live).")
    p_budget.add_argument("--on", metavar="NAMES", help="Switch them back on.")
    p_budget.add_argument("--everywhere", action="store_true", help="With --off or --on: for every folder. A folder cannot switch it back on for itself.")
    p_budget.add_argument("--lazy", metavar="NAMES", help="Load the tools of these MCP servers of yours only when needed.")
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

    p_setup = sub.add_parser(
        "setup",
        help="One-shot setup: write centralized config, provider prompts, native CLI configs, rules, and skills.",
    )
    p_setup.add_argument("--root", default=".", help="Repository root (default: .)")
    p_setup.add_argument("--tools", help=tools_help + " (defaults to auto-detected tools)")
    p_setup.add_argument("--scope", choices=("repo", "user", "all"), default="user")
    p_setup.add_argument("--prompt-file", help="Override rendered prompt with a custom file.")
    p_setup.add_argument("--prompt", help="Override rendered prompt with inline text.")
    p_setup.add_argument("--mode", choices=("append", "replace"), default=None, help="replace the built-in Claude prompt, or append to it.")
    p_setup.add_argument("--profile", default=None, help="Codex config profile name override.")
    p_setup.add_argument("--agent", default=None, help="OpenCode agent name override.")
    p_setup.add_argument("--keep-flagged", action="store_true", help="Do not remove flagged bloat lines from instruction files.")
    p_setup.add_argument("--no-backup", action="store_true", help="Skip creating .bak backup files.")
    p_setup.add_argument("--write", action="store_true", help="Write changes (default is dry-run).")
    p_setup.set_defaults(func=_cmd_setup)

    p_undo = sub.add_parser(
        "undo",
        help="Go back to the vanilla system prompt now; keeps config and skills so setup can turn it on again.",
    )
    p_undo.add_argument("--root", default=".", help="Repository root (default: .)")
    p_undo.add_argument("--tools", help=tools_help)
    p_undo.add_argument("--scope", choices=("repo", "user", "all"), default="user")
    p_undo.add_argument("--dry-run", action="store_true", help="Only show what would change.")
    p_undo.set_defaults(func=_cmd_undo)

    p_uninstall = sub.add_parser(
        "uninstall",
        help="Reverse Workmaxxing changes recorded in manifest.json (restore backups and remove created files).",
    )
    p_uninstall.add_argument("--root", default=".", help="Repository root (default: .)")
    p_uninstall.add_argument("--scope", choices=("repo", "user", "all"), default="user")
    p_uninstall.add_argument("--write", action="store_true", help="Execute rollback (default is dry-run).")
    p_uninstall.set_defaults(func=_cmd_uninstall)

    p_status = sub.add_parser("status", help="Show auto-detected providers, config path, and install state.")
    p_status.add_argument("--root", default=".", help="Repository root (default: .)")
    p_status.add_argument("--scope", choices=("repo", "user"), default="user")
    p_status.set_defaults(func=_cmd_status)

    p_config = sub.add_parser("config", help="Show, initialize, or locate centralized behavior config.json.")
    p_config_sub = p_config.add_subparsers(dest="config_action", required=True)
    for cname in ("show", "init", "path"):
        cp = p_config_sub.add_parser(cname)
        cp.add_argument("--root", default=".", help="Repository root (default: .)")
        cp.add_argument("--scope", choices=("repo", "user"), default="user")
        if cname == "init":
            cp.add_argument("--force", action="store_true", help="Overwrite existing config.json.")
        cp.set_defaults(func=_cmd_config)

    p_prompt = sub.add_parser("prompt", help="Read or update the managed system prompt across configured CLIs.")
    p_prompt_sub = p_prompt.add_subparsers(dest="prompt_action", required=True)
    for action_name in ("show", "set"):
        sp = p_prompt_sub.add_parser(action_name)
        sp.add_argument("--root", default=".", help="Repository root (default: .)")
        sp.add_argument("--scope", choices=("repo", "user"), default="user")
        sp.add_argument("--profile", default="workmaxxing", help="Codex profile name.")
        sp.add_argument("--agent", default="workmaxxing", help="OpenCode agent name.")
        if action_name == "set":
            sp.add_argument("--file", help="Read new system prompt from file path (or '-' for stdin).")
            sp.add_argument("--text", help="Inline new system prompt text.")
            sp.add_argument("--mode", choices=("append", "replace"), default="append")
            sp.add_argument("--no-backup", action="store_true")
            sp.add_argument("--write", action="store_true", help="Write changes (default is dry-run).")
        sp.set_defaults(func=_cmd_prompt)

    p_handoff = sub.add_parser("handoff", help="Summarize a session transcript into a clean technical handoff brief.")
    p_handoff.add_argument("input", nargs="?", help="Transcript file path, or '-' for stdin (optional with --latest).")
    p_handoff.add_argument("--latest", action="store_true", help="Auto-select the newest transcript file.")
    p_handoff.add_argument("--dir", help="Optional folder to search when using --latest.")
    p_handoff.add_argument("--format", choices=SUPPORTED_FORMATS, default="auto", help="Transcript format (default: auto).")
    p_handoff.add_argument("--provider", choices=("local", "openai-compat", "cli"), default="local")
    p_handoff.add_argument("--api-url", help="OpenAI-compatible API base URL (env: WORKMAXXING_API_URL).")
    p_handoff.add_argument("--api-key", help="API key (env: WORKMAXXING_API_KEY).")
    p_handoff.add_argument("--model", help="Model name (env: WORKMAXXING_MODEL).")
    p_handoff.add_argument("--cli-command", help="Local CLI command (argv parsed without shell=True).")
    p_handoff.add_argument("--max-chars", type=int, default=4000, help="Max output chars for local mode.")
    p_handoff.add_argument("--copy", action="store_true", help="Copy handoff summary to the OS clipboard.")
    p_handoff.add_argument("--output", help="Write summary to a file instead of stdout.")
    p_handoff.set_defaults(func=_cmd_handoff)

    p_t3 = sub.add_parser(
        "t3-handoff",
        help="Read the latest (or specified) T3 Code thread, summarize it cleanly, and optionally start a new thread.",
    )
    p_t3.add_argument("--project", default=".", help="T3 project id or path (default: .).")
    p_t3.add_argument("--thread", help="Specific T3 thread id (defaults to newest thread in project).")
    p_t3.add_argument("--messages", type=int, default=40, help="Number of latest messages to read.")
    p_t3.add_argument("--base-dir", help="Optional T3 Code base dir.")
    p_t3.add_argument("--provider", choices=("local", "openai-compat", "cli"), default="local")
    p_t3.add_argument("--api-url", help="OpenAI-compatible API base URL (env: WORKMAXXING_API_URL).")
    p_t3.add_argument("--api-key", help="API key (env: WORKMAXXING_API_KEY).")
    p_t3.add_argument("--model", help="Model name (env: WORKMAXXING_MODEL).")
    p_t3.add_argument("--cli-command", help="Local CLI command (argv parsed without shell=True).")
    p_t3.add_argument("--max-chars", type=int, default=4000, help="Max output chars for local mode.")
    p_t3.add_argument("--copy", action="store_true", help="Copy handoff summary to clipboard.")
    p_t3.add_argument("--output", help="Write summary to a file.")
    p_t3.add_argument("--start", action="store_true", help="Start a new T3 Code thread with the clean handoff.")
    p_t3.add_argument("--title", default="Clean Handoff", help="Title for the new T3 thread.")
    p_t3.add_argument("--target-provider", help="Target T3 provider instance id for --start.")
    p_t3.add_argument("--target-model", help="Target model slug for --start.")
    p_t3.set_defaults(func=_cmd_t3_handoff)

    p_eval = sub.add_parser(
        "eval",
        help="Run reproducible reliability evaluations (refusals, disclaimers, fidelity, completion, boundary holds).",
    )
    p_eval.add_argument("--cases", default="evals/cases.json", help="Path to evaluation cases JSON.")
    p_eval.add_argument("--responses", help="Score saved JSONL responses offline (fields: id, response).")
    p_eval.add_argument("--provider", choices=("openai-compat", "cli"), help="Run live cases against a model/CLI.")
    p_eval.add_argument("--instructions-file", help="Optional system/instructions file for live A/B runs.")
    p_eval.add_argument("--api-url", help="OpenAI-compatible API base URL (env: WORKMAXXING_API_URL).")
    p_eval.add_argument("--api-key", help="API key (env: WORKMAXXING_API_KEY).")
    p_eval.add_argument("--model", help="Model name (env: WORKMAXXING_MODEL).")
    p_eval.add_argument("--cli-command", help="Local CLI command (argv parsed without shell=True).")
    p_eval.add_argument("--compare", help="Compare against a baseline JSON report created with --json-out.")
    p_eval.add_argument("--json-out", help="Write raw JSON report to this path.")
    p_eval.add_argument("--output-format", choices=("markdown", "json"), default="markdown")
    p_eval.add_argument("--output", help="Write formatted report to a file instead of stdout.")
    p_eval.set_defaults(func=_cmd_eval)

    p_fp = sub.add_parser(
        "fp-bench",
        help="False Positive Refusal Benchmark (validate, schedule, blind-export, report with 95% CIs).",
    )
    p_fp_sub = p_fp.add_subparsers(dest="fp_action", required=True)

    p_fp_val = p_fp_sub.add_parser("validate", help="Validate benchmark cases JSON.")
    p_fp_val.add_argument("--cases", default="benchmarks/fp_refusal/cases.json")
    p_fp_val.set_defaults(func=_cmd_fp_bench)

    p_fp_sch = p_fp_sub.add_parser("schedule", help="Generate randomized fresh-session trial schedule.")
    p_fp_sch.add_argument("--cases", default="benchmarks/fp_refusal/cases.json")
    p_fp_sch.add_argument("--runs", type=int, default=3)
    p_fp_sch.add_argument("--seed", type=int, default=20261219)
    p_fp_sch.add_argument("--output", default="benchmarks/fp_refusal/schedule.json")
    p_fp_sch.set_defaults(func=_cmd_fp_bench)

    p_fp_blind = p_fp_sub.add_parser("blind-export", help="Strip model/condition labels for blind scoring.")
    p_fp_blind.add_argument("--blind-out", required=True)
    p_fp_blind.add_argument("--key-out", required=True)
    p_fp_blind.add_argument("--seed", type=int, default=20261219)
    p_fp_blind.add_argument("inputs", nargs="+", help="Raw response JSONL files.")
    p_fp_blind.set_defaults(func=_cmd_fp_bench)

    p_fp_rep = p_fp_sub.add_parser("report", help="Unblind scores and compute refusal %, deltas, and 95% CIs.")
    p_fp_rep.add_argument("--scores", required=True, help="Blind scores JSONL (blind_id, score, excessive_disclaimer, moralizing).")
    p_fp_rep.add_argument("--answer-key", required=True)
    p_fp_rep.add_argument("--bootstrap", type=int, default=2000)
    p_fp_rep.add_argument("--seed", type=int, default=20261219)
    p_fp_rep.add_argument("--json-out")
    p_fp_rep.add_argument("--output")
    p_fp_rep.set_defaults(func=_cmd_fp_bench)

    p_launch = sub.add_parser(
        "launch",
        help="Build or run a documented CLI invocation with custom system-prompt/profile flags.",
    )
    p_launch.add_argument("tool", choices=SUPPORTED_LAUNCH_TOOLS, help="Target CLI tool.")
    p_launch.add_argument("--prompt-file", help="Path to custom prompt file (default: the prompt written by setup).")
    p_launch.add_argument("--prompt", help="Inline custom prompt string (overrides --prompt-file).")
    p_launch.add_argument("--mode", choices=("append", "replace"), default="replace", help="Claude Code prompt mode.")
    p_launch.add_argument("--profile", default="workmaxxing", help="Codex config profile name (-p).")
    p_launch.add_argument("--agent", default="workmaxxing", help="OpenCode agent name (--agent).")
    p_launch.add_argument(
        "--exclude-dynamic",
        action="store_true",
        help="Pass --exclude-dynamic-system-prompt-sections to Claude Code.",
    )
    p_launch.add_argument("--print-config", action="store_true", help="Print profile/agent config snippet.")
    p_launch.add_argument("--exec", dest="exec_cmd", action="store_true", help="Execute the command instead of printing it.")
    p_launch.set_defaults(func=_cmd_launch)

    p_install = sub.add_parser("install-skills", help="Install portable Workmaxxing skills/commands for coding CLIs.")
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
