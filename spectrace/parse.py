"""Turn a revision's PDF into controls and enhancements, keeping where every line sits on the page."""

import re
from dataclasses import asdict, dataclass, field

import pdfplumber

# Only pages whose footer names the control catalogue are read.
CATALOGUE_FOOTER = {"r4": ("APPENDIX F", "APPENDIX G"), "r5": ("CHAPTER THREE",)}

CONTROL = re.compile(r"^([A-Z]{2}-\d{1,2})\s+([A-Z][A-Z0-9 ,/&()'’\-—–]+)$")
ENHANCEMENT = re.compile(r"^\((\d{1,2})\)\s+([A-Z][A-Z0-9 ,/&()'’\-]+\|.*)$")
UPPER = re.compile(r"^[A-Z0-9 ,/&()'’\-|]+$")
FAMILY = re.compile(r"^FAMILY:\s*(.+)$")


@dataclass
class Line:
    page: int
    box: list[float]  # left, top, right, bottom as fractions of the page
    text: str


@dataclass
class Unit:
    rev: str
    id: str
    title: str
    lines: list[Line] = field(default_factory=list)
    withdrawn: bool = False

    def as_dict(self) -> dict:
        return asdict(self)


def page_lines(pdf_path: str, rev: str):
    with pdfplumber.open(pdf_path) as pdf:
        for number, page in enumerate(pdf.pages, start=1):
            lines = page.extract_text_lines(return_chars=True)
            footer = " ".join(line["text"] for line in lines if line["top"] > page.height - 62)
            if any(marker in footer for marker in CATALOGUE_FOOTER[rev]):
                for line in lines:
                    # x < 60 is the vertical notice in the margin; the rest is running header and footer.
                    if line["x0"] < 60 or not 68 < line["top"] < page.height - 55:
                        continue
                    box = [
                        round(line["x0"] / page.width, 4),
                        round(line["top"] / page.height, 4),
                        round(line["x1"] / page.width, 4),
                        round(line["bottom"] / page.height, 4),
                    ]
                    font = line["chars"][0]
                    bold = "Bold" in font["fontname"]
                    yield number, box, " ".join(line["text"].split()), bold, font["size"]
            page.close()


def units_from_lines(lines, rev: str) -> list[Unit]:
    units: list[Unit] = []
    current: Unit | None = None
    control: str | None = None
    control_title = ""
    title_open = False
    skipping = False
    for page, box, text, bold, size in lines:
        head = CONTROL.match(text)
        extra = ENHANCEMENT.match(text)
        if head and size > 7.5 and box[0] < 0.2:
            control, control_title = head.group(1), head.group(2).strip()
            current = Unit(rev, control, control_title)
            units.append(current)
            title_open, skipping = True, False
        elif extra and control:
            current = Unit(rev, f"{control}({extra.group(1)})", extra.group(2).strip())
            units.append(current)
            title_open, skipping = True, False
        elif current is None:
            continue
        elif title_open and bold and UPPER.match(text) and len(text) > 2:
            current.title += " " + text
            continue
        else:
            title_open = False
            if text.startswith("Priority and Baseline Allocation"):
                skipping = True  # revision 4 baseline table, not control text
            if skipping or FAMILY.match(text) or text.startswith("Quick link to"):
                continue
            current.lines.append(Line(page, box, text))
    seen: dict[str, Unit] = {}
    for unit in units:
        unit.title = " ".join(unit.title.split()).rstrip(" |")
        unit.withdrawn = "[Withdrawn" in " ".join(line.text for line in unit.lines[:3])
        if "WITHDRAWN" in unit.title:
            unit.withdrawn = True
        # A table of contents can repeat a heading; keep the version with the most text.
        if unit.id not in seen or len(unit.lines) > len(seen[unit.id].lines):
            seen[unit.id] = unit
    return list(seen.values())


def parse(pdf_path: str, rev: str) -> list[Unit]:
    return units_from_lines(page_lines(pdf_path, rev), rev)
