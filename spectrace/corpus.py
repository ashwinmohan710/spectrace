"""Passages for search and the revision-to-revision comparison."""

import difflib
import json
import re
from pathlib import Path

from .parse import parse

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
UNITS = DATA / "units.json"

GUIDANCE = re.compile(r"^(Discussion|Supplemental Guidance):")
TAIL = re.compile(r"^(Related [Cc]ontrols?|References|Control Enhancements):")
WORDS_PER_PASSAGE = 130


def build_units() -> None:
    units = [u.as_dict() for rev in ("r4", "r5") for u in parse(str(DATA / f"{rev}.pdf"), rev)]
    UNITS.write_text(json.dumps(units))
    print("parsed", len(units), "controls and enhancements")


def load_units() -> list[dict]:
    return json.loads(UNITS.read_text())


def sections(unit: dict) -> dict[str, list[dict]]:
    """Split a unit's lines into the control statement and its guidance."""
    out: dict[str, list[dict]] = {"statement": [], "guidance": []}
    part = "statement"
    for line in unit["lines"]:
        if TAIL.match(line["text"]):
            part = ""
        elif GUIDANCE.match(line["text"]):
            part = "guidance"
        if part:
            out[part].append(line)
    return out


def join(lines: list[dict]) -> str:
    """Join lines into running text, keeping words hyphenated at a line end together."""
    text = ""
    for line in lines:
        glue = "" if text.endswith("-") or not text else " "
        text += glue + line["text"]
    return text


def passages(units: list[dict]) -> list[dict]:
    out = []
    for unit in units:
        if unit["withdrawn"]:
            continue
        for part, lines in sections(unit).items():
            chunk: list[dict] = []
            words = 0
            for index, line in enumerate(lines):
                chunk.append(line)
                words += len(line["text"].split())
                ends_sentence = line["text"].endswith((".", ";", "]"))
                if (words >= WORDS_PER_PASSAGE and ends_sentence) or index == len(lines) - 1:
                    out.append(
                        {
                            "rev": unit["rev"],
                            "id": unit["id"],
                            "title": unit["title"],
                            "part": part,
                            "text": join(chunk),
                            "lines": chunk,
                        }
                    )
                    chunk, words = [], 0
    return out


def sort_key(control_id: str) -> tuple:
    family, number, extra = re.match(r"([A-Z]{2})-(\d+)(?:\((\d+)\))?", control_id).groups()
    return family, int(number), int(extra or 0)


def statement_text(unit: dict | None) -> str:
    if unit is None:
        return ""
    return re.sub(r"^Control:\s*", "", join(sections(unit)["statement"]))


def diff_words(old: str, new: str) -> list[list[str]]:
    a, b = old.split(), new.split()
    ops = []
    for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(a=a, b=b, autojunk=False).get_opcodes():
        ops.append([tag, " ".join(a[i1:i2]), " ".join(b[j1:j2])])
    return ops


def changes(units: list[dict]) -> list[dict]:
    """One row per control id: what happened to it between revision 4 and revision 5."""
    by_rev = {rev: {u["id"]: u for u in units if u["rev"] == rev} for rev in ("r4", "r5")}
    rows = []
    for control_id in sorted(set(by_rev["r4"]) | set(by_rev["r5"]), key=sort_key):
        old, new = by_rev["r4"].get(control_id), by_rev["r5"].get(control_id)
        old_live = bool(old) and not old["withdrawn"]
        new_live = bool(new) and not new["withdrawn"]
        similarity = 0.0
        if old_live and new_live:
            a, b = statement_text(old).lower().split(), statement_text(new).lower().split()
            similarity = difflib.SequenceMatcher(a=a, b=b, autojunk=False).ratio()
            status = "same" if similarity > 0.97 else "reworded"
        elif new_live:
            status = "new"
        elif old_live:
            status = "withdrawn"
        else:
            continue  # withdrawn before revision 4
        rows.append(
            {
                "id": control_id,
                "title": (new or old)["title"],
                "status": status,
                "similarity": round(similarity, 3),
            }
        )
    return rows
