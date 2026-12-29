"""Advisory Markdown checks for references, figures, placeholders and headings.

Usage: python check_submission.py proposal.md [--template-headings headings.txt]
The optional headings file must come from the applicable official template.
Exit 0: no mechanical findings; 1: findings to review; 2: input error.
"""

from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path
import re
import sys


HEADING_RE = re.compile(r"^(#{1,6})\s+(.+?)\s*$", re.MULTILINE)
REF_HEADING_RE = re.compile(r"^(#{1,6})\s+(参考文献|References)\s*$", re.MULTILINE | re.I)
REF_ENTRY_RE = re.compile(r"^\s*(?:\[(\d+)\]|(\d+)[.．、)])\s+(.+)$", re.MULTILINE)
CITE_RE = re.compile(r"(?<!!)\[([0-9]+(?:\s*[-–—]\s*[0-9]+)?(?:\s*[,，;；]\s*[0-9]+)*)\]")
DOI_RE = re.compile(r"10\.\d{4,9}/[^\s)\]>，。；;]+", re.I)
IMAGE_RE = re.compile(r"!\[[^\]]*\]\(([^)]+)\)")
IMAGE_FIGURE_RE = re.compile(r"!\[[^\]]*图\s*(\d+)[^\]]*\]\(")
FIGURE_RE = re.compile(r"图\s*(\d+)")
CAPTION_RE = re.compile(r"^\s*图\s*(\d+)[：:.．、\s]", re.MULTILINE)
PLACEHOLDER_RE = re.compile(r"〔[^〕]+〕|\[(?:TODO|待填|待核)[^\]]*\]", re.I)


def split_references(text: str) -> tuple[str, str]:
    match = REF_HEADING_RE.search(text)
    if not match:
        return text, ""
    level = len(match.group(1))
    start = match.end()
    end = len(text)
    for heading in HEADING_RE.finditer(text, start):
        if len(heading.group(1)) <= level:
            end = heading.start()
            break
    return text[: match.start()], text[start:end]


def citations(text: str) -> set[int]:
    values: set[int] = set()
    for match in CITE_RE.finditer(text):
        for part in re.split(r"\s*[,，;；]\s*", match.group(1)):
            range_parts = re.split(r"\s*[-–—]\s*", part)
            if len(range_parts) == 2:
                lo, hi = map(int, range_parts)
                if lo <= hi <= lo + 100:
                    values.update(range(lo, hi + 1))
            else:
                values.add(int(part))
    return values


def inspect(path: Path, template: Path | None) -> dict:
    text = path.read_text(encoding="utf-8-sig")
    body, refs = split_references(text)
    findings: list[dict[str, str]] = []

    def add(kind: str, detail: str) -> None:
        findings.append({"kind": kind, "detail": detail})

    used = citations(body)
    entries = [(int(a or b), content) for a, b, content in REF_ENTRY_RE.findall(refs)]
    listed = {number for number, _ in entries}
    if used and not refs:
        add("reference_section_missing", "正文有数字引文，但未找到参考文献章节")
    for number in sorted(used - listed):
        add("citation_without_entry", f"正文引用 [{number}]，参考文献表无对应条目")
    for number in sorted(listed - used):
        add("unused_reference", f"参考文献 [{number}] 未在正文引用")
    repeated = [number for number, count in Counter(number for number, _ in entries).items() if count > 1]
    for number in sorted(repeated):
        add("duplicate_reference_number", f"参考文献编号 [{number}] 重复")
    doi_to_entries: dict[str, set[int]] = {}
    for number, content in entries:
        for doi in {item.rstrip(".,").lower() for item in DOI_RE.findall(content)}:
            doi_to_entries.setdefault(doi, set()).add(number)
    for doi, numbers in sorted(doi_to_entries.items()):
        if len(numbers) > 1:
            add("duplicate_doi", f"DOI {doi} 出现在参考文献编号 {sorted(numbers)}")

    for raw in IMAGE_RE.findall(text):
        target = raw.strip().split(" ", 1)[0].strip("<>")
        if target.startswith(("http://", "https://", "data:")):
            continue
        image_path = Path(target)
        if not image_path.is_absolute():
            image_path = path.parent / image_path
        if not image_path.exists():
            add("missing_image", f"图片路径不存在：{target}")
    defined = set(CAPTION_RE.findall(text)) | set(IMAGE_FIGURE_RE.findall(text))
    for number in sorted(set(FIGURE_RE.findall(body)) - defined):
        add("figure_definition_unseen", f"正文引用图 {number}，本文件未找到对应图题；多文件稿需人工核对")
    for item in sorted(set(PLACEHOLDER_RE.findall(text))):
        add("placeholder", f"仍有占位：{item}")

    if template:
        required = [line.strip() for line in template.read_text(encoding="utf-8-sig").splitlines() if line.strip()]
        actual = [heading.group(2) for heading in HEADING_RE.finditer(text)]
        for heading in required:
            if heading not in actual:
                add("required_heading_unseen", f"官方模板所列标题未在本文件找到：{heading}")

    return {"file": str(path), "template": str(template) if template else None,
            "numeric_citations": sorted(used), "reference_entries": sorted(listed),
            "findings": findings,
            "note": "机械提示需结合完整文件、适用模板和原文语义人工复核"}


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("document", type=Path)
    parser.add_argument("--template-headings", type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    try:
        result = inspect(args.document, args.template_headings)
        output = json.dumps(result, ensure_ascii=False, indent=2)
        if args.output:
            args.output.write_text(output + "\n", encoding="utf-8")
        print(output)
        return 1 if result["findings"] else 0
    except (OSError, UnicodeError) as exc:
        print(f"Input error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
