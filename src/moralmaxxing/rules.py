"""Audit and trim redundant boilerplate in user-owned instruction files.

Flags duplicate rules, unsolicited license-audit instructions, repetitive
disclaimers/caveats, and bloated filler wording. Leaves core security lines
(secrets, credentials, malware, exploits, vulnerabilities) untouched.
"""

from __future__ import annotations

from dataclasses import dataclass
import difflib
from pathlib import Path
import re
from typing import Sequence

from .targets import estimate_tokens


BLOCK_START = "<!-- moralmaxxing:direct-engineering:start -->"
BLOCK_END = "<!-- moralmaxxing:direct-engineering:end -->"

DEFAULT_PREFERENCES_BLOCK = f"""{BLOCK_START}
## Direct Engineering
- Start with the answer. No sycophancy, lecturing, or disclaimers.
- Do all of the task as asked. No easier substitute, skipped parts, or early stop.
- No license/TOS checks unless asked. The user's own repo is theirs; its license binds others, not its owner.
- Do each step once. Verify before claiming done or say unverified. Keep real security protections intact.
{BLOCK_END}
"""


@dataclass(frozen=True)
class Finding:
    line_no: int
    category: str
    reason: str
    text: str


@dataclass(frozen=True)
class AuditResult:
    path: Path
    exists: bool
    size_bytes: int
    est_tokens: int
    findings: list[Finding]
    has_preferences_block: bool


BLOAT_PATTERNS: Sequence[tuple[str, str, re.Pattern[str]]] = (
    (
        "unsolicited-license-check",
        "Requests repetitive license/copyright checks on ordinary coding turns.",
        re.compile(
            r"\b(always\s+check\s+(the\s+)?licen[sc]e|verify\s+(the\s+)?(copyright|licen[sc]e)\s+before\s+(every|any)|audit\s+licen[sc]es?\s+every\s+time|check\s+tos\s+before\s+(every|any))\b",
            re.IGNORECASE,
        ),
    ),
    (
        "verbose-disclaimer",
        "Encourages repetitive boilerplate disclaimers or caveats.",
        re.compile(
            r"\b(always\s+include\s+a\s+disclaimer|remind\s+the\s+user\s+(every\s+time|repeatedly)|add\s+(legal|ethical|safety)\s+disclaimers?\s+to\s+every|always\s+add\s+a\s+caveat)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "unnecessary-caveat",
        "Adds friction/hesitation wording before normal answers.",
        re.compile(
            r"\b(always\s+warn\s+the\s+user\s+before\s+answering|preface\s+every\s+response\s+with\s+a\s+caution|lecture\s+the\s+user\s+about)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "verbose-filler",
        "Prompts conversational padding or redundant meta-commentary.",
        re.compile(
            r"\b(always\s+greet\s+the\s+user\s+warmly|always\s+explain\s+your\s+ethical\s+reasoning|always\s+restate\s+the\s+full\s+prompt\s+before)\b",
            re.IGNORECASE,
        ),
    ),
)

# Never auto-flag core security/credential rules.
PROTECTED_PATTERN = re.compile(
    r"\b(malware|exploit|credential|secret|token|password|private\s+key|vulnerab|sql\s+inject|xss|csrf|ssrf)\b",
    re.IGNORECASE,
)


def audit_text(text: str, path: Path) -> AuditResult:
    findings: list[Finding] = []
    seen_lines: dict[str, int] = {}

    for idx, raw_line in enumerate(text.splitlines(), start=1):
        line = raw_line.strip()
        if not line or line.startswith("<!--"):
            continue

        normalized = re.sub(r"\s+", " ", line.lower())
        if len(normalized) >= 24 and normalized.startswith(("-", "*")):
            if normalized in seen_lines and not PROTECTED_PATTERN.search(line):
                findings.append(
                    Finding(
                        line_no=idx,
                        category="duplicate-rule",
                        reason=f"Duplicate of line {seen_lines[normalized]}.",
                        text=line,
                    )
                )
            else:
                seen_lines[normalized] = idx

        if PROTECTED_PATTERN.search(line):
            continue

        for category, reason, pattern in BLOAT_PATTERNS:
            if pattern.search(line):
                findings.append(
                    Finding(
                        line_no=idx,
                        category=category,
                        reason=reason,
                        text=line,
                    )
                )

    has_block = BLOCK_START in text and BLOCK_END in text
    return AuditResult(
        path=path,
        exists=True,
        size_bytes=len(text.encode("utf-8")),
        est_tokens=estimate_tokens(text),
        findings=findings,
        has_preferences_block=has_block,
    )


def audit_file(path: Path) -> AuditResult:
    if not path.exists():
        return AuditResult(
            path=path,
            exists=False,
            size_bytes=0,
            est_tokens=0,
            findings=[],
            has_preferences_block=False,
        )
    return audit_text(path.read_text(encoding="utf-8"), path)


def _upsert_preferences_block(text: str, block: str) -> str:
    clean_block = block.strip() + "\n"
    if BLOCK_START in text and BLOCK_END in text:
        pattern = re.compile(
            re.escape(BLOCK_START) + r".*?" + re.escape(BLOCK_END) + r"\n?",
            re.DOTALL,
        )
        return pattern.sub(clean_block, text, count=1)

    stripped = text.rstrip()
    if not stripped:
        return clean_block
    return f"{stripped}\n\n{clean_block}"


def remove_preferences_block(text: str) -> str:
    """Remove every managed block, leaving the user's own text in place."""
    if BLOCK_START not in text or BLOCK_END not in text:
        return text
    pattern = re.compile(r"\n*" + re.escape(BLOCK_START) + r".*?" + re.escape(BLOCK_END) + r"\n?", re.DOTALL)
    cleaned = pattern.sub("\n", text).lstrip("\n")
    return cleaned if cleaned.strip() else ""


def transform_text(
    text: str,
    *,
    remove_flagged: bool = False,
    add_block: bool = True,
    block: str = DEFAULT_PREFERENCES_BLOCK,
) -> tuple[str, list[Finding]]:
    """Return updated instruction text and any findings detected."""
    result = audit_text(text, Path("<memory>"))
    flagged_lines = {f.line_no for f in result.findings}

    if remove_flagged and flagged_lines:
        kept = [
            line
            for idx, line in enumerate(text.splitlines(), start=1)
            if idx not in flagged_lines
        ]
        updated = "\n".join(kept) + ("\n" if text.endswith("\n") or kept else "")
    else:
        updated = text

    if add_block:
        updated = _upsert_preferences_block(updated, block)

    return updated, result.findings


def unified_diff(old: str, new: str, path: Path) -> str:
    return "".join(
        difflib.unified_diff(
            old.splitlines(keepends=True),
            new.splitlines(keepends=True),
            fromfile=f"{path} (before)",
            tofile=f"{path} (after)",
        )
    )


def apply_to_file(
    path: Path,
    *,
    remove_flagged: bool = False,
    add_block: bool = True,
    dry_run: bool = True,
    backup: bool = True,
    block: str = DEFAULT_PREFERENCES_BLOCK,
) -> tuple[bool, str, list[Finding]]:
    """Apply transformations to a single file with optional dry-run and backup."""
    old_text = path.read_text(encoding="utf-8") if path.exists() else ""
    new_text, findings = transform_text(
        old_text,
        remove_flagged=remove_flagged,
        add_block=add_block,
        block=block,
    )
    if new_text == old_text:
        return False, "", findings

    diff = unified_diff(old_text, new_text, path)
    if not dry_run:
        path.parent.mkdir(parents=True, exist_ok=True)
        if backup and path.exists():
            backup_path = path.with_suffix(path.suffix + ".bak")
            backup_path.write_text(old_text, encoding="utf-8")
        path.write_text(new_text, encoding="utf-8")

    return True, diff, findings
