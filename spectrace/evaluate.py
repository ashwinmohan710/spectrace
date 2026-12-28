"""Tune ranking and the refusal threshold on the dev half, report accuracy on the held-out half."""

import json

from .corpus import ROOT
from .search import CALIBRATION, Index

QUESTIONS = ROOT / "eval" / "questions.jsonl"
RESULTS = ROOT / "eval" / "results.json"


def best_threshold(rows: list[dict]) -> float:
    """The cut between answerable and unanswerable scores that gets most dev questions right."""
    scores = sorted(r["score"] for r in rows)
    cuts = [(a + b) / 2 for a, b in zip(scores, scores[1:], strict=False)]
    return max(cuts, key=lambda c: sum((r["score"] >= c) == bool(r["ids"]) for r in rows))


def summarize(rows: list[dict], threshold: float) -> dict:
    answerable = [r for r in rows if r["ids"]]
    unanswerable = [r for r in rows if not r["ids"]]
    return {
        "answerable": len(answerable),
        "right_control_first": sum(r["found"][0] in r["ids"] for r in answerable),
        "right_control_in_top_5": sum(bool(set(r["found"]) & set(r["ids"])) for r in answerable),
        "answered": sum(r["score"] >= threshold for r in answerable),
        "unanswerable": len(unanswerable),
        "refused": sum(r["score"] < threshold for r in unanswerable),
    }


def main() -> None:
    index = Index()
    rows = [json.loads(line) for line in QUESTIONS.read_text().splitlines()]
    scored = [index.scored(row["q"], "r5") for row in rows]

    def apply(penalty: float) -> None:
        for row, pairs in zip(rows, scored, strict=True):
            hits = index.rank(pairs, penalty)
            row["found"] = [h["id"] for h in hits]
            row["score"] = hits[0]["score"]

    def dev_correct(penalty: float) -> tuple[int, float]:
        apply(penalty)
        dev = [r for r in rows if r["split"] == "dev" and r["ids"]]
        return sum(r["found"][0] in r["ids"] for r in dev), -penalty

    penalty = max((0.0, 1.0, 2.0, 3.0, 4.0, 5.0, 6.0), key=dev_correct)
    apply(penalty)
    threshold = round(best_threshold([r for r in rows if r["split"] == "dev"]), 3)
    CALIBRATION.write_text(json.dumps({"threshold": threshold, "enhancement_penalty": penalty}) + "\n")
    report = {
        split: summarize([r for r in rows if r["split"] == split], threshold) for split in ("dev", "test")
    }
    report["threshold"] = threshold
    report["enhancement_penalty"] = penalty
    RESULTS.write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report, indent=2))
    for r in rows:
        if (r["ids"] and r["found"][0] not in r["ids"]) or (r["score"] >= threshold) != bool(r["ids"]):
            print(f"{r['split']} {r['score']:7.2f} want={r['ids']} got={r['found'][:3]} {r['q']}")


if __name__ == "__main__":
    main()
