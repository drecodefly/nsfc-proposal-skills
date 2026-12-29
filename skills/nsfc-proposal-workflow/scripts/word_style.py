"""Reference-only Word styles from the 2026 NSFC_Young LaTeX template.

Use on a newly created or explicitly non-official working draft Document.
Never apply to an official application template.
"""

from docx.enum.style import WD_STYLE_TYPE
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_LINE_SPACING
from docx import Document
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor
import argparse
from pathlib import Path
import re


def _font(style, east_asia, western, points, *, bold=False, blue=False):
    style.font.name = western
    style.font.size = Pt(points)
    style.font.bold = bold
    style.font.color.rgb = RGBColor(0, 113, 192) if blue else RGBColor(0, 0, 0)
    rpr = style.element.get_or_add_rPr()
    fonts = rpr.rFonts
    if fonts is None:
        fonts = OxmlElement("w:rFonts")
        rpr.insert(0, fonts)
    for key in ("asciiTheme", "hAnsiTheme", "eastAsiaTheme", "cstheme"):
        fonts.attrib.pop(qn("w:" + key), None)
    for key, value in (("eastAsia", east_asia), ("ascii", western), ("hAnsi", western), ("cs", western)):
        fonts.set(qn("w:" + key), value)
    _get_or_add(rpr, "lang").set(qn("w:eastAsia"), "zh-CN")


def configure_reference_styles(doc, *, blue_headings=False):
    """Configure editable Word work-draft styles; leave all text untouched.

    These values are from a community 2026 Young C template, not 2027
    General Project requirements. Do not call on an official Word template.
    """
    for section in doc.sections:
        section.page_width, section.page_height = Cm(21), Cm(29.7)
        section.left_margin = section.right_margin = Cm(3.20)
        section.top_margin = section.bottom_margin = Cm(2.54)

    normal = doc.styles["Normal"]
    _font(normal, "楷体", "Times New Roman", 12)
    body = normal.paragraph_format
    body.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    body.first_line_indent = Pt(24)  # 2 em at 12 pt
    body.space_before = body.space_after = Pt(0)
    body.line_spacing_rule = WD_LINE_SPACING.EXACTLY
    body.line_spacing = Pt(22)

    # Word's built-in Title/Heading styles can retain majorEastAsia even after
    # eastAsia is set. That theme slot may resolve to MS Gothic in Word/WPS.
    _font(doc.styles["Title"], "Microsoft YaHei", "Times New Roman", 16, bold=True)

    for name, points, before, after in (
        ("Heading 1", 14, 2, 1.5),
        ("Heading 2", 14, 1.5, 5),
        ("Heading 3", 13.5, 3, 2),
    ):
        style = doc.styles[name]
        _font(style, "Microsoft YaHei", "Times New Roman", points, bold=True, blue=blue_headings)
        fmt = style.paragraph_format
        fmt.first_line_indent = Pt(0)
        fmt.space_before, fmt.space_after = Pt(before), Pt(after)
        fmt.keep_with_next = True

    linked = {"TitleChar": 16, "Heading1Char": 14, "Heading2Char": 14, "Heading3Char": 13.5}
    for style in doc.styles:
        if style.style_id in linked:
            _font(style, "Microsoft YaHei", "Times New Roman", linked[style.style_id], bold=True, blue=blue_headings)

    caption = doc.styles["Caption"]
    _font(caption, "楷体", "Times New Roman", 10.5)
    caption.paragraph_format.first_line_indent = Pt(0)
    caption.paragraph_format.space_after = Pt(3)

    if "NSFC Bibliography" not in doc.styles:
        bibliography = doc.styles.add_style("NSFC Bibliography", WD_STYLE_TYPE.PARAGRAPH)
    else:
        bibliography = doc.styles["NSFC Bibliography"]
    _font(bibliography, "楷体", "Times New Roman", 10.5)
    bibliography.paragraph_format.first_line_indent = Pt(0)
    bibliography.paragraph_format.space_before = bibliography.paragraph_format.space_after = Pt(0)
    return doc


def _body_text_runs(doc):
    """Yield body runs, including runs nested inside hyperlinks and tables."""
    for paragraph in doc.element.body.iter(qn("w:p")):
        ppr = paragraph.find(qn("w:pPr"))
        pstyle = ppr.find(qn("w:pStyle")) if ppr is not None else None
        style_id = pstyle.get(qn("w:val"), "Normal") if pstyle is not None else "Normal"
        if style_id not in {"Normal", "ListBullet", "ListNumber"}:
            continue
        for run in paragraph.iter(qn("w:r")):
            if run.find(qn("w:t")) is not None:
                yield run


def _get_or_add(parent, tag):
    child = parent.find(qn("w:" + tag))
    if child is None:
        child = OxmlElement("w:" + tag)
        parent.insert(0, child)
    return child


def _normalize_heading_runs(doc):
    points_by_style = {"Title": 16, "Heading 1": 14, "Heading 2": 14, "Heading 3": 13.5}
    count = 0
    for paragraph in doc.paragraphs:
        points = points_by_style.get(paragraph.style.name)
        if points is None:
            continue
        for run in paragraph.runs:
            if not run.text:
                continue
            rpr = _get_or_add(run._element, "rPr")
            fonts = _get_or_add(rpr, "rFonts")
            for key in ("asciiTheme", "hAnsiTheme", "eastAsiaTheme", "cstheme"):
                fonts.attrib.pop(qn("w:" + key), None)
            for key, value in (("eastAsia", "Microsoft YaHei"), ("ascii", "Times New Roman"),
                               ("hAnsi", "Times New Roman"), ("cs", "Times New Roman")):
                fonts.set(qn("w:" + key), value)
            for key, value in (("sz", str(round(points * 2))), ("szCs", str(round(points * 2))),
                               ("b", "1"), ("bCs", "1")):
                _get_or_add(rpr, key).set(qn("w:val"), value)
            _get_or_add(rpr, "lang").set(qn("w:eastAsia"), "zh-CN")
            count += 1
    return count


def normalize_working_draft_body(doc):
    """Make all regular body text, including hyperlinks, 12 pt and regular.

    Call only on a non-official working draft after its content is assembled.
    Titles and headings receive explicit Chinese fonts to avoid MS Gothic
    theme fallback. Figure captions and bibliography styles are preserved.
    """
    configure_reference_styles(doc)
    doc.styles["Normal"].font.bold = False
    count = 0
    for run in _body_text_runs(doc):
        rpr = _get_or_add(run, "rPr")
        fonts = _get_or_add(rpr, "rFonts")
        for key in ("asciiTheme", "hAnsiTheme", "eastAsiaTheme", "cstheme"):
            fonts.attrib.pop(qn("w:" + key), None)
        for key, value in (("eastAsia", "楷体"), ("ascii", "Times New Roman"), ("hAnsi", "Times New Roman")):
            fonts.set(qn("w:" + key), value)
        for key, value in (("sz", "24"), ("szCs", "24"), ("b", "0"), ("bCs", "0")):
            _get_or_add(rpr, key).set(qn("w:val"), value)
        count += 1
    _normalize_heading_runs(doc)
    return count


def check_working_draft_body(doc):
    """Return body and heading font issues against this reference style."""
    issues = []
    expected = {"eastAsia": "楷体", "ascii": "Times New Roman", "hAnsi": "Times New Roman"}
    for number, run in enumerate(_body_text_runs(doc), 1):
        rpr = run.find(qn("w:rPr"))
        fonts = rpr.find(qn("w:rFonts")) if rpr is not None else None
        if fonts is None or any(fonts.get(qn("w:" + key)) != value for key, value in expected.items()):
            issues.append(f"run {number}: mixed or inherited font")
        for key, value in (("sz", "24"), ("szCs", "24"), ("b", "0"), ("bCs", "0")):
            element = rpr.find(qn("w:" + key)) if rpr is not None else None
            if element is None or element.get(qn("w:val")) != value:
                issues.append(f"run {number}: {key} is not {value}")
    expected_headings = {"Title": 16, "Heading 1": 14, "Heading 2": 14, "Heading 3": 13.5}
    for name, points in expected_headings.items():
        style = doc.styles[name]
        fonts = style.element.get_or_add_rPr().rFonts
        if fonts is None or fonts.get(qn("w:eastAsia")) != "Microsoft YaHei" or fonts.get(qn("w:eastAsiaTheme")) is not None:
            issues.append(f"{name}: East Asian font may fall back to a theme font")
    for paragraph in doc.paragraphs:
        points = expected_headings.get(paragraph.style.name)
        if points is None:
            continue
        if "\ufffd" in paragraph.text:
            issues.append(f"{paragraph.style.name}: replacement character in heading text")
        for run in paragraph.runs:
            if not run.text:
                continue
            rpr = run._element.find(qn("w:rPr"))
            fonts = rpr.find(qn("w:rFonts")) if rpr is not None else None
            size = rpr.find(qn("w:sz")) if rpr is not None else None
            if (fonts is None or fonts.get(qn("w:eastAsia")) != "Microsoft YaHei"
                    or fonts.get(qn("w:eastAsiaTheme")) is not None
                    or size is None or size.get(qn("w:val")) != str(round(points * 2))):
                issues.append(f"{paragraph.style.name}: heading run has an unstable font or size")
    return issues


def check_headings_against_markdown(doc, markdown_path):
    """Detect corrupted or changed heading text against the supplied source."""
    source = Path(markdown_path).read_text(encoding="utf-8")
    expected = []
    for line in source.splitlines():
        match = re.match(r"^(#{1,3})\s+(.+)$", line)
        if match:
            style = "Title" if not expected else f"Heading {len(match.group(1))}"
            expected.append((style, match.group(2).replace("**", "").strip()))
    actual = [(p.style.name, p.text) for p in doc.paragraphs
              if p.style.name in {"Title", "Heading 1", "Heading 2", "Heading 3"}]
    if expected != actual:
        return [f"heading text/structure differs from source Markdown: expected {len(expected)}, found {len(actual)}"]
    return []


def main():
    parser = argparse.ArgumentParser(description="Normalize or check body typography in a non-official NSFC Word working draft")
    parser.add_argument("input", help="Existing DOCX working draft")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--output", help="Write a new normalized DOCX")
    group.add_argument("--check-reference", action="store_true", help="Only audit this reference style")
    parser.add_argument("--working-draft", action="store_true", help="Confirm the input is not an official template; required with --output")
    parser.add_argument("--source-markdown", help="When checking, compare all headings with this UTF-8 Markdown source")
    args = parser.parse_args()
    if args.output and not args.working_draft:
        parser.error("--output requires --working-draft; never restyle an official template")
    doc = Document(args.input)
    if args.output:
        count = normalize_working_draft_body(doc)
        doc.save(args.output)
        print(f"Normalized {count} body text runs: {args.output}")
    else:
        issues = check_working_draft_body(doc)
        if args.source_markdown:
            issues.extend(check_headings_against_markdown(doc, args.source_markdown))
        if issues:
            print(f"FAIL: {len(issues)} typography/text issues; examples: " + "; ".join(issues[:8]))
            return 1
        print("PASS: body and headings use stable fonts, sizes and weight; heading text matches source when supplied")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
