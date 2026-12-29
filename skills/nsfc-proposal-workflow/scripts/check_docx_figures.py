"""Check that planned figures are embedded, cited, and captioned in a DOCX.

Usage: python check_docx_figures.py proposal.docx figures.json

Manifest format:
{"figures": [{"file": "roadmap.png", "caption": "图 1 技术路线",
              "reference": "见图 1", "section": "研究内容"}]}

Figure paths are relative to the manifest file unless absolute. Exact image-byte
matching is intentional for generated work drafts; Word may recompress pictures,
in which case a failed match requires manual review instead of silent approval.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
import posixpath
import re
import sys
import zipfile
import xml.etree.ElementTree as ET


W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
A = "{http://schemas.openxmlformats.org/drawingml/2006/main}"
R = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"
REL = "{http://schemas.openxmlformats.org/package/2006/relationships}"


def norm(value: str) -> str:
    return re.sub(r"\s+", "", value or "")


def para_text(paragraph: ET.Element) -> str:
    return "".join(item.text or "" for item in paragraph.iter(W + "t"))


def para_style(paragraph: ET.Element) -> str:
    element = paragraph.find("./" + W + "pPr/" + W + "pStyle")
    return element.attrib.get(W + "val", "") if element is not None else ""


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def inspect(docx: Path, manifest: Path) -> list[str]:
    config = json.loads(manifest.read_text(encoding="utf-8"))
    figures = config.get("figures")
    if not isinstance(figures, list) or not figures:
        raise ValueError("Manifest must contain a nonempty figures list")

    with zipfile.ZipFile(docx) as z:
        names = set(z.namelist())
        document = ET.fromstring(z.read("word/document.xml"))
        rels = ET.fromstring(z.read("word/_rels/document.xml.rels"))
        images_by_id = {}
        for rel in rels.findall(REL + "Relationship"):
            if not rel.attrib.get("Type", "").endswith("/image"):
                continue
            target = rel.attrib["Target"]
            media_path = (target.lstrip("/") if target.startswith("/")
                          else posixpath.normpath(posixpath.join("word", target)))
            if media_path in names:
                images_by_id[rel.attrib["Id"]] = digest(z.read(media_path))

        paragraphs = document.findall(".//" + W + "body//" + W + "p")
        text = [para_text(p) for p in paragraphs]
        styles = [para_style(p) for p in paragraphs]
        drawing_hashes = []
        for p in paragraphs:
            hashes = []
            for blip in p.iter(A + "blip"):
                relation = blip.attrib.get(R + "embed", "")
                if relation in images_by_id:
                    hashes.append(images_by_id[relation])
            drawing_hashes.append(hashes)

    errors = []
    for number, fig in enumerate(figures, 1):
        if not isinstance(fig, dict):
            errors.append(f"Figure {number}: manifest entry is not an object")
            continue
        required = ("file", "caption", "reference")
        if any(not isinstance(fig.get(k), str) or not fig[k].strip() for k in required):
            errors.append(f"Figure {number}: file, caption and reference are required")
            continue
        picture = Path(fig["file"])
        if not picture.is_absolute():
            picture = manifest.parent / picture
        if not picture.is_file():
            errors.append(f"Figure {number}: source image not found: {picture}")
            continue
        expected_hash = digest(picture.read_bytes())
        positions = [i for i, hashes in enumerate(drawing_hashes) if expected_hash in hashes]
        if not positions:
            errors.append(f"Figure {number}: image bytes are not embedded: {picture.name}")
            continue
        for image_pos in positions:
            spacing = paragraphs[image_pos].find("./" + W + "pPr/" + W + "spacing")
            rule = spacing.attrib.get(W + "lineRule") if spacing is not None else None
            if rule not in {"atLeast", "auto"}:
                errors.append(f"Figure {number}: image paragraph can inherit exact line spacing and clip the figure")
        caption = norm(fig["caption"])
        caption_positions = [i for i, value in enumerate(text) if caption in norm(value)]
        if not caption_positions:
            errors.append(f"Figure {number}: caption missing: {fig['caption']}")
        reference = norm(fig["reference"])
        reference_positions = [i for i, value in enumerate(text) if reference in norm(value) and i not in caption_positions]
        if not reference_positions:
            errors.append(f"Figure {number}: in-text reference missing: {fig['reference']}")
        if caption_positions and not any(
            0 < cap - image_pos <= 2
            for image_pos in positions for cap in caption_positions
        ):
            errors.append(f"Figure {number}: caption is not immediately after the image")
        if reference_positions and min(reference_positions) > min(positions):
            errors.append(f"Figure {number}: first in-text reference comes after the image")
        section = norm(fig.get("section", ""))
        if section:
            preceding_headings = [norm(text[i]) for i in range(min(positions)) if styles[i].startswith("Heading")]
            if not preceding_headings or section not in preceding_headings[-1]:
                errors.append(f"Figure {number}: image is not under the expected section: {fig['section']}")
    return errors


def main() -> int:
    if len(sys.argv) != 3:
        print("Usage: python check_docx_figures.py proposal.docx figures.json", file=sys.stderr)
        return 2
    try:
        errors = inspect(Path(sys.argv[1]), Path(sys.argv[2]))
    except (OSError, ValueError, KeyError, zipfile.BadZipFile, ET.ParseError) as exc:
        print(f"Input error: {exc}", file=sys.stderr)
        return 2
    if errors:
        for error in errors:
            print("FAIL:", error)
        return 1
    print("PASS: figures are embedded, cited, captioned, in the expected section, and not in exact-line paragraphs")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
