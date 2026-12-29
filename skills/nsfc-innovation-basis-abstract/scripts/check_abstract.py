"""Report abstract lengths without assuming a grant-year limit."""

import argparse
import re
from pathlib import Path


def section(text: str, heading_pattern: str) -> str | None:
    lines = text.splitlines()
    start = None
    for index, line in enumerate(lines):
        heading = re.match(r"^#{1,6}\s+(.+?)\s*$", line)
        if heading and re.fullmatch(heading_pattern, heading.group(1).strip(), re.I):
            start = index + 1
            break
    if start is None:
        return None
    end = len(lines)
    for index in range(start, len(lines)):
        if re.match(r"^#{1,6}\s+", lines[index]):
            end = index
            break
    return "\n".join(lines[start:end]).strip()


def clean_markdown(text: str) -> str:
    text = re.sub(r"\[([^]]+)\]\([^)]+\)", r"\1", text)
    return re.sub(r"[*_`>#]", "", text)


def main() -> int:
    parser = argparse.ArgumentParser(description="Count Chinese abstract characters and English words")
    parser.add_argument("path", type=Path)
    parser.add_argument("--zh-max", type=int, help="official Chinese character limit, if confirmed")
    parser.add_argument("--en-max", type=int, help="official English word limit, if confirmed")
    args = parser.parse_args()
    text = args.path.read_text(encoding="utf-8-sig")
    zh = section(text, r"中文摘要")
    en = section(text, r"英文摘要(?:[（(]Abstract[）)])?|Abstract")
    if zh is None and en is None:
        parser.error("no Chinese or English abstract heading found")
    failed = False
    if zh is not None:
        count = len(re.sub(r"\s", "", clean_markdown(zh)))
        print(f"Chinese abstract: {count} non-whitespace characters (including punctuation)")
        if args.zh_max is not None and count > args.zh_max:
            print(f"Exceeds specified limit: {args.zh_max}")
            failed = True
    if en is not None:
        count = len(re.findall(r"\b[A-Za-z]+(?:[-'][A-Za-z]+)*\b", clean_markdown(en)))
        print(f"English abstract: {count} words")
        if args.en_max is not None and count > args.en_max:
            print(f"Exceeds specified limit: {args.en_max}")
            failed = True
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
