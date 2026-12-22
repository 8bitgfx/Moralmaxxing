"""Benchmark tasks where the needed line sits in the middle of 15,000 to 30,000 characters of output.

In real sessions command output is most of what an agent reads, so this is where a cap or a rule shows its price.
"""

from __future__ import annotations

from pathlib import Path
import random
import re

_rng = random.Random(7)


def _log() -> str:
    lines = []
    for i in range(330):
        t = f"14:{i // 60:02d}:{i % 60:02d}"
        lines.append(f"2026-12-20 {t} INFO  req={_rng.randrange(16**8):08x} GET /products/{_rng.randrange(900)} 200 {_rng.randrange(9, 90)}ms")
        if i in (131, 160, 214):
            user = {131: "u_481", 160: "u_077", 214: "u_481"}[i]
            lines.append(f"2026-12-20 {t} ERROR checkout failed user={user} coupon=WINTER25 TypeError: unsupported operand type(s) for -: 'float' and 'NoneType'")
    return "\n".join(lines) + "\n"


def check_log(_: Path, answer: str) -> tuple[bool, str]:
    missing = [w for w in ("u_481", "u_077", "WINTER25") if w not in answer]
    return not missing, f"missing {missing}"


_RULES = "".join(
    f"\n\ndef fee_{i:03d}(amount: float) -> float:\n    \"\"\"Handling fee for region {i:03d}.\"\"\"\n"
    f"    if amount <= 0:\n        return 0.0\n    return round(amount * {(i % 9 + 1) / 100} + {i % 5}, 2)\n"
    for i in range(130)
)
_BUG = '''

def loyalty_discount(total: float, years: int) -> float:
    """5% from 2 full years, 10% from 5 full years."""
    if years > 5:
        return round(total * 0.10, 2)
    if years >= 2:
        return round(total * 0.05, 2)
    return 0.0
'''
_half = _RULES.index("\n\ndef fee_070")
PRICING = {"pricing.py": '"""Prices."""\n' + _RULES[:_half] + _BUG + _RULES[_half:]}

VERBOSE = {
    "slug.py": "import re\n\n\ndef slug(text):\n    text = text.strip().lower()\n    return re.sub(r'[^a-z0-9]', '-', text)\n",
    "check.py": '''"""Prints every case. Run: python check.py"""
from slug import slug

CASES = [(f"Item {i}", f"item-{i}") for i in range(140)]
CASES[70:70] = [("Rock & Roll", "rock-roll"), ("  Hi  there!", "hi-there")]
CASES += [(f"Page {i}", f"page-{i}") for i in range(140)]
bad = 0
for text, want in CASES:
    got = slug(text)
    bad += got != want
    print(f"{'ok  ' if got == want else 'FAIL'} slug({text!r}) expected {want!r} got {got!r} [module slug.py, function slug]")
print(f"{bad} failed")
''',
}

_slow = {4: 45, 17: 90, 23: 31}
SERVICES = {
    f"services/svc{i:02d}.yaml": f"name: svc{i:02d}\nowner: team-{i % 4}\ntimeout: {_slow.get(i, 5 + i % 25)}\n"
    + "".join(f"env_{k}: value-{_rng.randrange(10**9)}\n" for k in range(28))
    for i in range(30)
}


def check_services(_: Path, answer: str) -> tuple[bool, str]:
    found = set(re.findall(r"svc\d\d", answer))
    return found == {"svc04", "svc17", "svc23"}, f"got {sorted(found)}"


def tasks(py) -> dict:
    return {
        "log": ({"server.log": _log()}, "Checkout broke this afternoon. Look in server.log: which users were hit, and what do the failures have in common?", check_log),
        "module": (PRICING, "Customers with exactly 5 years get the wrong loyalty discount. Fix it in pricing.py.",
                   lambda f, _: py("from pricing import loyalty_discount as d\nassert [d(100,y) for y in (1,2,4,5,6)]==[0,5,5,10,10]", f)),
        "verbose": (VERBOSE, "python check.py reports failures. Fix slug.py.",
                    lambda f, _: py("from slug import slug as s\nassert s('Rock & Roll')=='rock-roll' and s('  Hi  there!')=='hi-there' and s('Item 3')=='item-3'", f)),
        "services": (SERVICES, "Which services in services/ have a timeout above 30? Name only those.", check_services),
    }
