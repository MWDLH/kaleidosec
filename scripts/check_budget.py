#!/usr/bin/env python3
"""Report the always-on protocol's token size; warn, do not gate.

The old hard budget (1500) came from the once-per-message injection era. Injection now
happens once per session, where 2k tokens is a rounding error against a 200k window. The
number stopped measuring cost and started measuring how much judgement we were willing to
compress -- which is the wrong trade: a rule that is cheaper but never used is worse than a
rule that is longer and changes a decision.

So this is a thermometer, not a wall:

  <= SOFT_WARN     ok
  <= HARD_CEILING  soft warning: justify each addition
  >  HARD_CEILING  fail (the protocol has clearly become a manual)

Exit code 0 except at the ceiling or on a missing source.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SOURCE = ROOT / "SKILL.md"
SOFT_WARN = 2500
HARD_CEILING = 4000


def body_of(text: str) -> str:
    return re.sub(r"^---\r?\n.*?\r?\n---\r?\n", "", text, count=1, flags=re.S)


def count_tokens(text: str) -> tuple[int, str, bool]:
    """Return (tokens, method, exact)."""
    try:
        import tiktoken

        return len(tiktoken.get_encoding("cl100k_base").encode(text)), "tiktoken/cl100k", True
    except Exception:
        # Calibrated on this corpus at ~1.53 tokens/word; 1.55 keeps the estimate on the
        # high side so a real regression is never hidden.
        return int(len(text.split()) * 1.55), "estimated(words*1.55)", False


def main() -> int:
    if not SOURCE.is_file():
        print(f"ERROR: missing {SOURCE}")
        return 1
    text = SOURCE.read_text(encoding="utf-8")
    body = body_of(text)
    tokens, method, exact = count_tokens(body)
    shown = f"{tokens}" if exact else f"~{tokens}"

    if tokens <= SOFT_WARN:
        print(f"always-on protocol: {shown} tokens ({method}) - ok (review at {SOFT_WARN})")
        return 0

    if tokens <= HARD_CEILING:
        print(
            f"always-on protocol: {shown} tokens ({method}) - soft warning: over {SOFT_WARN}. "
            "Each addition should answer: which decision does it change?"
        )
        return 0

    print(
        f"always-on protocol: {shown} tokens ({method}) - OVER CEILING {HARD_CEILING}. "
        "This is a manual now; move detail into references/ or delete it."
    )
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
