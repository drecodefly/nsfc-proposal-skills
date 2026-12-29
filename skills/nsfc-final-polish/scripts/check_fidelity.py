"""Advisory comparison of identifiers and structure before/after polishing.

Usage: python check_fidelity.py original.md polished.md
Reports differences; a human must judge whether each difference is intended.
"""

from __future__ import annotations

import argparse
from collections import Counter
from pathlib import Path
import re
import sys


URL_RE = re.compile(r"https?://[^\s)>\]]+")
NUMBER_RE = re.compile(r"(?<![\w.])(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?(?:%|％)?")
CITATION_RE = re.compile(r"(?<!\!)\[(?:\d+(?:[–-]\d+)?(?:,\s*\d+)*)\]")
PLACEHOLDER_RE = re.compile(r"〔[^〕]+〕")
HEADING_RE = re.compile(r"^#{1,6}\s+(.+)$", re.MULTILINE)


def items(text: str) -> dict[str, Counter[str]]:
    urls = [m.rstrip(".,;，。；") for m in URL_RE.findall(text)]
    no_urls = URL_RE.sub("", text)
    return {
        "numbers": Counter(x.replace(",", "") for x in NUMBER_RE.findall(no_urls)),
        "urls": Counter(urls),
        "citations": Counter(CITATION_RE.findall(no_urls)),
        "placeholders": Counter(PLACEHOLDER_RE.findall(text)),
        "headings": Counter(HEADING_RE.findall(text)),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("original", type=Path)
    parser.add_argument("polished", type=Path)
    args = parser.parse_args()
    try:
        before = items(args.original.read_text(encoding="utf-8-sig"))
        after = items(args.polished.read_text(encoding="utf-8-sig"))
    except (OSError, UnicodeError) as exc:
        print(f"Cannot read input: {exc}", file=sys.stderr)
        return 2

    changed = False
    for category in before:
        removed = before[category] - after[category]
        added = after[category] - before[category]
        if removed or added:
            changed = True
            print(f"[{category}] REVIEW")
            if removed:
                print(f"  removed: {dict(removed)}")
            if added:
                print(f"  added:   {dict(added)}")
        else:
            print(f"[{category}] unchanged")
    print("Manual semantic and claim-strength review is still required.")
    return 1 if changed else 0


if __name__ == "__main__":
    raise SystemExit(main())
