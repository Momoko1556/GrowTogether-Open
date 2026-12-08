"""Render a model-authored daily sheet to a real A4 PDF, without network access."""
import argparse
from datetime import date
from html import escape
import json
from pathlib import Path
import tempfile


def render(sheet, output, font=None):
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    from reportlab.lib.enums import TA_LEFT
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer

    def check(value, maxlen):
        if not isinstance(value, str) or not value.strip() or len(value) > maxlen:
            raise ValueError(f"Expected non-empty text of at most {maxlen} characters")
        if any(ord(c) < 32 and c != "\n" for c in value):
            raise ValueError("Unexpected control character")
        return value.strip()

    title = check(sheet["title"], 120)
    day = date.fromisoformat(sheet["date"]).isoformat()
    sections = sheet["sections"]
    if not isinstance(sections, list) or not 1 <= len(sections) <= 18:
        raise ValueError("Expected 1 to 18 sections")
    clean = []
    for section in sections:
        lines = section["lines"]
        if not isinstance(lines, list) or not 1 <= len(lines) <= 30:
            raise ValueError("Expected 1 to 30 lines per section")
        clean.append((check(section["heading"], 100), [check(x, 1800) for x in lines]))

    chars = set(title + "".join(h + "".join(lines) for h, lines in clean)) - {"\n"}
    system = Path("/usr/share/fonts/truetype/droid/DroidSansFallbackFull.ttf")
    fonts = []
    if font or system.is_file():
        embedded = TTFont("GTEmbedded", str(font or system))
        pdfmetrics.registerFont(embedded)
        fonts.append((embedded.fontName, embedded.face.charWidths))

    def markup(s):
        out = []
        previous = None
        for ch in s:
            if ch == "\n":
                out.append("<br/>")
                continue
            name = next((n for n, cm in fonts if ord(ch) in cm), None)
            if name is None:
                if not (32 <= ord(ch) <= 126 or ch in "–—’“”·"):
                    raise ValueError(f"No supported font for {ch!r}; supply --font with a suitable TTF")
                name = "Helvetica"
            if name != previous:
                if previous:
                    out.append("</font>")
                out.append(f'<font name="{name}">')
                previous = name
            out.append(escape(ch))
        if previous:
            out.append("</font>")
        return "".join(out)

    # Fail before writing an unusable or partially rendered file.
    markup("".join(sorted(chars)))
    dark = colors.HexColor("#21352F")
    accent = colors.HexColor("#266454")
    body = ParagraphStyle("body", fontName="Helvetica", fontSize=12, leading=19,
                          textColor=dark, wordWrap="CJK", alignment=TA_LEFT, spaceAfter=6)
    head = ParagraphStyle("head", parent=body, fontSize=14, leading=22, textColor=accent,
                          spaceBefore=9, keepWithNext=True)
    big = ParagraphStyle("title", parent=body, fontSize=24, leading=32)
    label = ParagraphStyle("label", parent=body, fontSize=10, textColor=accent)
    blocks = [Paragraph("GROWTOGETHER / " + day, label), Paragraph(markup(title), big), Spacer(1, 9)]
    for heading, lines in clean:
        blocks.append(Paragraph(markup(heading), head))
        blocks.extend(Paragraph(markup(x), body) for x in lines)

    def footer(canvas, doc):
        canvas.setTitle(title)
        canvas.setStrokeColor(colors.HexColor("#D8E6DF"))
        canvas.line(44, 47, A4[0]-44, 47)
        canvas.setFont("Helvetica", 9)
        canvas.setFillColor(accent)
        canvas.drawString(44, 31, "GrowTogether")
        canvas.drawRightString(A4[0]-44, 31, str(doc.page))

    output = Path(output)
    with tempfile.NamedTemporaryFile(dir=output.parent, suffix=".pdf", delete=False) as f:
        temp = Path(f.name)
    try:
        SimpleDocTemplate(str(temp), pagesize=A4, leftMargin=44, rightMargin=44,
                          topMargin=45, bottomMargin=60).build(
                              blocks, onFirstPage=footer, onLaterPages=footer)
        with temp.open("rb") as f:
            if f.read(5) != b"%PDF-":
                raise ValueError("Renderer did not produce a PDF")
        temp.replace(output)
    finally:
        temp.unlink(missing_ok=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("sheet", type=Path)
    p.add_argument("output", type=Path)
    p.add_argument("--font", type=Path, help="Embeddable TrueType font for non-Latin text")
    a = p.parse_args()
    try:
        render(json.loads(a.sheet.read_text(encoding="utf-8")), a.output, a.font)
    except (ImportError, KeyError, OSError, TypeError, ValueError) as e:
        p.exit(1, f"PDF not generated: {e}\n")
