"""Web API and the built reading room."""

import io
import threading
from functools import lru_cache
from typing import Literal

import pypdfium2
from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import Response
from fastapi.staticfiles import StaticFiles

from .corpus import DATA, ROOT, changes, diff_words, join, load_units, sections
from .search import Index

Rev = Literal["r4", "r5"]

app = FastAPI(title="SpecTrace")
pdf_lock = threading.Lock()  # PDFium is not thread safe
model_lock = threading.Lock()


@lru_cache(maxsize=1)
def index() -> Index:
    return Index()


@lru_cache(maxsize=1)
def units() -> dict[tuple[str, str], dict]:
    return {(u["rev"], u["id"]): u for u in load_units()}


@lru_cache(maxsize=1)
def ledger() -> list[dict]:
    return changes(load_units())


@app.get("/api/ask")
def ask(q: str = Query(min_length=3, max_length=300), rev: Rev = "r5") -> dict:
    with model_lock:
        return index().ask(q, rev)


@app.get("/api/changes")
def all_changes() -> list[dict]:
    return ledger()


@app.get("/api/control/{control_id}")
def control(control_id: str) -> dict:
    old, new = units().get(("r4", control_id)), units().get(("r5", control_id))
    if not old and not new:
        raise HTTPException(404, "no such control")

    def view(unit: dict | None) -> dict | None:
        if unit is None:
            return None
        parts = sections(unit)
        return {
            "title": unit["title"],
            "withdrawn": unit["withdrawn"],
            "statement": join(parts["statement"]),
            "guidance": join(parts["guidance"]),
            "lines": unit["lines"],
        }

    def plain(unit: dict | None, part: str) -> str:
        if unit is None or unit["withdrawn"]:
            return ""
        text = join(sections(unit)[part])
        for label in ("Control: ", "Discussion: ", "Supplemental Guidance: ", "The organization: "):
            text = text.removeprefix(label)
        return text

    return {
        "id": control_id,
        "r4": view(old),
        "r5": view(new),
        "diff": {part: diff_words(plain(old, part), plain(new, part)) for part in ("statement", "guidance")},
    }


@lru_cache(maxsize=64)
def render(rev: str, number: int) -> bytes:
    with pdf_lock:
        document = pypdfium2.PdfDocument(str(DATA / f"{rev}.pdf"))
        try:
            if not 1 <= number <= len(document):
                raise HTTPException(404, "no such page")
            image = document[number - 1].render(scale=2).to_pil()
        finally:
            document.close()
    buffer = io.BytesIO()
    image.convert("L").save(buffer, "PNG", optimize=True)
    return buffer.getvalue()


@app.get("/api/page/{rev}/{number}.png")
def page(rev: Rev, number: int) -> Response:
    return Response(
        render(rev, number),
        media_type="image/png",
        headers={"Cache-Control": "public, max-age=86400"},
    )


if (ROOT / "web" / "dist").exists():
    app.mount("/", StaticFiles(directory=ROOT / "web" / "dist", html=True), name="web")
