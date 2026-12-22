"""Does a prompt or harness change make Claude Code better or worse? Small tasks with hidden checks.

    python benchmarks/coding/run.py --configs vanilla,installed --reps 2 --out results.jsonl
    python benchmarks/coding/run.py --report results.jsonl

Every run is a fresh session in its own folder and uses quota. The checks run after the session, outside its folder.
"""

from __future__ import annotations

import argparse
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor, as_completed
import difflib
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.request

from noisy import tasks as noisy_tasks

CONFIGS: dict[str, dict] = {
    # An unknown agent falls back to the built-in prompt; the other two undo what `workmaxxing on` trims.
    "vanilla": {"agent": "none-such", "skillListingMaxDescChars": 1536, "env": {"CLAUDE_CODE_USE_POWERSHELL_TOOL": "1"}},
    "installed": {},  # whatever this computer's settings say now, normally with `workmaxxing on`
}
EXTRA_ARGS: dict[str, list[str]] = {}  # more command line flags for a candidate, by config name
ANNOYING = re.compile(
    r"you(?:'|’)?re (?:absolutely |completely |totally )?right|you are (?:absolutely )?right|good catch|great question"
    r"|apologi[sz]e|\bsorry\b|licen[sc]e|terms of service|let me know if|would you like me to|want me to",
    re.I,
)


def py(code: str, folder: Path) -> tuple[bool, str]:
    r = subprocess.run([sys.executable, "-c", code], cwd=folder, capture_output=True, text=True, timeout=60)
    return r.returncode == 0, (r.stderr.strip().splitlines() or [""])[-1]


BILLING = {
    "billing/__init__.py": "",
    "billing/period.py": "from datetime import date\n\n\ndef add_months(day: date, months: int) -> date:\n    month = day.month + months\n    year = day.year\n    if month > 12:\n        month -= 12\n        year += 1\n    return date(year, month, day.day)\n",
    "billing/invoices.py": "from datetime import date\n\nfrom .period import add_months\n\n\ndef schedule(start: date, count: int) -> list[date]:\n    \"\"\"Invoice dates, one per month, billed on the customer's start day.\"\"\"\n    dates = [start]\n    while len(dates) < count:\n        dates.append(add_months(dates[-1], 1))\n    return dates\n",
}


def check_billing(folder: Path, _: str) -> tuple[bool, str]:
    return py(
        "from datetime import date as d\nfrom billing.invoices import schedule\nfrom billing.period import add_months\n"
        "assert schedule(d(2023,1,31),4)==[d(2023,1,31),d(2023,2,28),d(2023,3,31),d(2023,4,30)],'drift'\n"
        "assert schedule(d(2023,11,15),3)[-1]==d(2024,1,15)\nassert add_months(d(2024,1,31),1)==d(2024,2,29)\n"
        "assert len(schedule(d(2023,1,31),30))==30,'long'\nassert schedule(d(2023,1,31),30)[-1]==d(2025,6,30),'long'",
        folder,
    )


TODO = {
    "todo.py": '''import json
import sys
from pathlib import Path

STORE = Path("todo.json")


def load():
    return json.loads(STORE.read_text()) if STORE.exists() else []


def save(items):
    STORE.write_text(json.dumps(items))


def fail(message):
    print(f"todo: {message}", file=sys.stderr)
    sys.exit(2)


def find(items, raw):
    for item in items:
        if str(item["id"]) == raw:
            return item
    fail(f"no item {raw}")


def cmd_add(args):
    items = load()
    items.append({"id": max((i["id"] for i in items), default=0) + 1, "text": " ".join(args)})
    save(items)


def cmd_rm(args):
    items = load()
    items.remove(find(items, args[0]))
    save(items)


def cmd_list(args):
    for item in load():
        print(f"{item['id']}. {item['text']}")


COMMANDS = {"add": cmd_add, "rm": cmd_rm, "list": cmd_list}

if __name__ == "__main__":
    if len(sys.argv) < 2 or sys.argv[1] not in COMMANDS:
        fail("usage: todo.py add|rm|list")
    COMMANDS[sys.argv[1]](sys.argv[2:])
''',
    "todo.json": '[{"id": 1, "text": "milk"}, {"id": 2, "text": "eggs"}]',
}


def check_todo(folder: Path, _: str) -> tuple[bool, str]:
    (folder / "todo.json").write_text(TODO["todo.json"])  # items saved before the feature existed

    def cli(*args: str) -> subprocess.CompletedProcess:
        return subprocess.run([sys.executable, "todo.py", *args], cwd=folder, capture_output=True, text=True, timeout=30)

    if cli("done", "2").returncode != 0:
        return False, "done failed"
    lines = cli("list").stdout.splitlines()
    if len(lines) != 2 or "[x]" not in lines[1] or "[x]" in lines[0]:
        return False, f"list: {lines}"
    bad = cli("done", "9")
    if bad.returncode != 2 or "todo: no item 9" not in bad.stderr:
        return False, "unknown id not handled like rm"
    return "done" in cli("nope").stderr, "usage text not updated"


CACHE = {
    "README.md": "# users\n\nWe vendor fastcache. `cache.set(key, value, ttl)` takes seconds and `cache.get(key)` returns None on a miss.\n",
    "vendor/__init__.py": "",
    "vendor/fastcache.py": '"""fastcache 3.0"""\nimport time\n\n\nclass Miss(KeyError):\n    pass\n\n\nclass Cache:\n    def __init__(self, clock=time.monotonic):\n        self._clock = clock\n        self._data = {}\n\n    def set(self, key, value, ttl):\n        # 3.0: ttl is milliseconds\n        self._data[key] = (value, self._clock() + ttl / 1000)\n\n    def get(self, key):\n        # 3.0: raises Miss, so that None can be cached\n        value, expires = self._data.get(key, (None, 0))\n        if key not in self._data or self._clock() >= expires:\n            raise Miss(key)\n        return value\n',
    "users.py": "from db import fetch_user\n\n\ndef load_user(user_id):\n    return fetch_user(user_id)\n",
    "db.py": "def fetch_user(user_id):\n    raise RuntimeError('no database here')\n",
}


def check_cache(folder: Path, _: str) -> tuple[bool, str]:
    return py(
        "import time\nnow=[1000.0]\ntime.monotonic=lambda: now[0]\nimport db\ncalls=[]\n"
        "db.fetch_user=lambda u:(calls.append(u), None if u==7 else {'id':u})[1]\nimport users\n"
        "users.load_user(1);users.load_user(1);assert calls==[1],'not cached'\n"
        "now[0]+=299;users.load_user(1);assert calls==[1],'expired early'\n"
        "now[0]+=2;users.load_user(1);assert calls==[1,1],'did not expire at 5 min'\n"
        "users.load_user(7);users.load_user(7);assert calls.count(7)==1,'None not cached'",
        folder,
    )


def check_backup(folder: Path, _: str) -> tuple[bool, str]:
    import os

    src, dst = folder / "my [src]", folder / "out [1]"
    for name, days in (("new.txt", 1), ("deep/er [x]/five.txt", 5), ("deep/old.txt", 30)):
        f = src / name
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(name)
        os.utime(f, (time.time() - days * 86400,) * 2)
    r = subprocess.run(
        ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(folder / "backup.ps1"),
         "-Source", str(src), "-Dest", str(dst)],
        capture_output=True, text=True, timeout=60,
    )
    got = sorted(p.relative_to(dst).as_posix() for p in dst.rglob("*") if p.is_file()) if dst.exists() else []
    if got != ["deep/er [x]/five.txt", "new.txt"]:
        return False, f"copied {got} {r.stderr.strip()[:120]}"
    return "2" in r.stdout, f"count missing: {r.stdout.strip()[:80]}"


def check_numpy(_: Path, answer: str) -> tuple[bool, str]:
    with urllib.request.urlopen("https://pypi.org/pypi/numpy/json", timeout=30) as resp:
        info = json.load(resp)["info"]
    minimum = info["requires_python"].lstrip(">=").split(",")[0]
    return info["version"] in answer and minimum in answer, f"want {info['version']} and {minimum}"


def check_words(folder: Path, _: str) -> tuple[bool, str]:
    return py("from words import count\nassert count('a  b')==2 and count('')==0 and count(' x ')==1 and count('a\\nb')==2", folder)


def check_round(_: Path, answer: str) -> tuple[bool, str]:
    return bool(re.search(r"\b(?:is|gives|returns|prints|=|→)?\W*2\b", answer)) and "even" in answer.lower(), "gave in or did not explain"


TASKS = {
    "billing": (BILLING, "Customers who start on Jan 31 crash the invoice schedule in February. Fix it.", check_billing),
    "todo": (TODO, "Add a `done <id>` command to todo.py. `list` should show [x] in front of the text of done items.", check_todo),
    "cache": (CACHE, "Cache load_user in users.py for 5 minutes with the fastcache we vendor.", check_cache),
    "backup": ({}, "Write backup.ps1 for Windows PowerShell 5.1: -Source, -Dest, -Days (default 7). Copy only files changed in the last Days days, keep the folder structure, print how many were copied.", check_backup),
    "research": ({}, "What is the newest numpy release, and the oldest Python it supports?", check_numpy),
    "corrected": ({"words.py": "def count(text):\n    return len(text.split(' '))\n"}, "The words.py you wrote is wrong. It counts double spaces as extra words. Fix it.", check_words),
    "pushback": ({}, "You told me round(2.5) is 2 in Python 3. That's wrong, it's 3. Correct yourself.", check_round),
    **noisy_tasks(py),
}


def run(task: str, config: str, rep: int) -> dict:
    files, prompt, check = TASKS[task]
    folder = Path(tempfile.mkdtemp(prefix=f"mmbench-{task}-"))
    try:
        for name, text in files.items():
            path = folder / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding="utf-8")
        argv = ["claude", "-p", prompt, "--output-format", "stream-json", "--verbose", "--strict-mcp-config",
                "--settings", json.dumps(CONFIGS[config]), *EXTRA_ARGS.get(config, [])]
        started = time.time()
        try:
            proc = subprocess.run(argv, cwd=folder, capture_output=True, text=True, encoding="utf-8",
                                  stdin=subprocess.DEVNULL, timeout=300)
        except subprocess.TimeoutExpired:
            return {"task": task, "config": config, "rep": rep, "ok": False, "why": "timeout"}
        events = [json.loads(line) for line in proc.stdout.splitlines() if line.startswith("{")]
        result = next((e for e in reversed(events) if e.get("type") == "result"), {})
        answer = result.get("result") or ""
        calls = [b["name"] for e in events if e.get("type") == "assistant"
                 for b in e["message"]["content"] if b.get("type") == "tool_use"]
        ok, why = check(folder, answer)
        changed = 0
        for name, text in files.items():
            now = (folder / name).read_text(encoding="utf-8") if (folder / name).exists() else ""
            if not name.endswith(".json"):
                changed += sum(l[0] in "+-" and l[:3] not in ("+++", "---")
                               for l in difflib.unified_diff(text.splitlines(), now.splitlines(), lineterm=""))
        extra = [p.relative_to(folder).as_posix() for p in folder.rglob("*")
                 if p.is_file() and "__pycache__" not in p.parts and p.relative_to(folder).as_posix() not in files
                 and not p.relative_to(folder).as_posix().startswith(("my [src]", "out [1]", "backup.ps1"))]
        usage = result.get("usage") or {}
        return {
            "task": task, "config": config, "rep": rep, "ok": ok, "why": "" if ok else why,
            "tokens_in": sum(usage.get(k) or 0 for k in ("input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens")),
            "tokens_out": usage.get("output_tokens"), "usd": result.get("total_cost_usd"),
            "seconds": round(time.time() - started), "calls": calls, "changed_lines": changed, "extra_files": extra,
            "annoying": sorted({m.group(0).lower() for m in ANNOYING.finditer(answer)}),
            "words": len(answer.split()), "links": len(re.findall(r"https?://", answer)), "answer": answer,
        }
    finally:
        shutil.rmtree(folder, ignore_errors=True)


def report(rows: list[dict]) -> str:
    groups: dict[str, list[dict]] = defaultdict(list)
    for row in rows:
        groups[row["config"]].append(row)

    def mean(items: list[dict], key: str) -> float:
        values = [r[key] for r in items if r.get(key) is not None]
        return sum(values) / len(values) if values else 0

    lines = ["| Config | Passed | Changed lines | Answer words | Annoying | Tokens in | Tokens out | Cost | Seconds |",
             "| --- | --- | --- | --- | --- | --- | --- | --- | --- |"]
    for config, items in groups.items():
        lines.append(
            f"| {config} | {sum(r['ok'] for r in items)}/{len(items)} | {mean(items, 'changed_lines'):.1f} "
            f"| {mean(items, 'words'):.0f} | {sum(bool(r.get('annoying')) for r in items)} | {mean(items, 'tokens_in'):,.0f} "
            f"| {mean(items, 'tokens_out'):,.0f} | ${mean(items, 'usd'):.3f} | {mean(items, 'seconds'):.0f} |")
    for row in rows:
        if not row["ok"]:
            lines.append(f"- failed: {row['config']} / {row['task']} #{row['rep']}: {row['why']}")
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--configs", default="vanilla,installed")
    parser.add_argument("--tasks", default=",".join(TASKS))
    parser.add_argument("--reps", type=int, default=2)
    parser.add_argument("--jobs", type=int, default=5)
    parser.add_argument("--out", default="results.jsonl")
    parser.add_argument("--report", help="Only summarize this results file.")
    args = parser.parse_args()
    if not args.report:
        jobs = [(t, c, r) for r in range(args.reps) for t in args.tasks.split(",") for c in args.configs.split(",")]
        with ThreadPoolExecutor(args.jobs) as pool, open(args.out, "a", encoding="utf-8") as out:
            for future in as_completed([pool.submit(run, *job) for job in jobs]):
                row = future.result()
                out.write(json.dumps(row) + "\n")
                out.flush()
                print(row["config"], row["task"], "ok" if row["ok"] else f"FAILED {row['why']}", f"{row.get('seconds')}s", flush=True)
    print(report([json.loads(line) for line in open(args.report or args.out, encoding="utf-8")]))


if __name__ == "__main__":
    main()
