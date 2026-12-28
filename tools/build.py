#!/usr/bin/env python3
"""Render the two public Goodwork pages from the single maintained template.

src/goodwork.template.html carries exactly one placeholder, __GOODWORK_MODE__,
inside the <html> data-mode attribute. This script substitutes "showcase" for
index.html and "blank" for blank.html, then writes both files at the repository
root. The substitution is pure text replacement, so repeated runs produce
byte-identical output; the script refuses to build if the token count drifts
from one, which would silently corrupt a mode swap.
"""

from __future__ import annotations

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
TEMPLATE_PATH = ROOT / "src" / "goodwork.template.html"
PLACEHOLDER = "__GOODWORK_MODE__"
MODES = (("showcase", "index.html"), ("blank", "blank.html"))


def render(source: str, mode: str) -> bytes:
    """Return the UTF-8 bytes of one generated page for the given mode."""
    return source.replace(PLACEHOLDER, mode).encode("utf-8")


def main() -> int:
    if not TEMPLATE_PATH.is_file():
        print(f"missing template: {TEMPLATE_PATH}", file=sys.stderr)
        return 1

    source = TEMPLATE_PATH.read_text(encoding="utf-8")
    found = source.count(PLACEHOLDER)
    if found != 1:
        print(
            f"expected exactly one {PLACEHOLDER} in {TEMPLATE_PATH.name}, found {found}",
            file=sys.stderr,
        )
        return 1

    for mode, name in MODES:
        payload = render(source, mode)
        target = ROOT / name
        target.write_bytes(payload)
        print(f"wrote {name} ({mode}) {len(payload)} bytes")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
