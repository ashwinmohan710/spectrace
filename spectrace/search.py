"""Hybrid retrieval: dense vectors in Qdrant plus BM25, reranked by a cross-encoder."""

import json
import re

from fastembed import TextEmbedding
from fastembed.rerank.cross_encoder import TextCrossEncoder
from qdrant_client import QdrantClient, models
from rank_bm25 import BM25Okapi

from .corpus import DATA, join, load_units, passages

EMBEDDER = "BAAI/bge-small-en-v1.5"
RERANKER = "Xenova/ms-marco-MiniLM-L-6-v2"
STORE = DATA / "qdrant"
MODELS = DATA / "models"
CALIBRATION = DATA.parent / "eval" / "threshold.json"
STATEMENT_MARGIN = 4.0
SHORT_REQUIREMENT = 90  # words; quote a requirement this short in full
ASSIGNMENT = re.compile(r"\[(?:Assignment|Selection)[^\]]*", re.I)


def tokens(text: str) -> list[str]:
    return re.findall(r"[a-z0-9]+(?:-\d+)?", text.lower())


def embedding_text(p: dict) -> str:
    return f"{p['id']} {p['title'].title()}. {p['text']}"


def lines_covering(lines: list[dict], sentence: str) -> list[int]:
    """Which of a passage's lines the sentence runs across."""
    start = join(lines).find(sentence)
    if start < 0:
        return []
    end = start + len(sentence)
    return [i for i in range(len(lines)) if len(join(lines[: i + 1])) > start and len(join(lines[:i])) < end]


def embedder() -> TextEmbedding:
    return TextEmbedding(EMBEDDER, cache_dir=str(MODELS))


def build_index() -> None:
    # Similar lengths together, in small batches, keeps memory low enough for a 2 GB machine.
    items = sorted(passages(load_units()), key=lambda p: len(p["text"]))
    vectors = list(embedder().embed([embedding_text(p) for p in items], batch_size=8))
    client = QdrantClient(path=str(STORE))
    if client.collection_exists("passages"):
        client.delete_collection("passages")
    client.create_collection(
        "passages",
        vectors_config=models.VectorParams(size=len(vectors[0]), distance=models.Distance.COSINE),
    )
    client.upload_collection(
        "passages",
        vectors=vectors,
        payload=[{"rev": p["rev"]} for p in items],
        ids=list(range(len(items))),
    )
    client.close()
    (DATA / "passages.json").write_text(json.dumps(items))
    print("indexed", len(items), "passages")


class Index:
    def __init__(self) -> None:
        self.items = json.loads((DATA / "passages.json").read_text())
        self.embedder = embedder()
        self.reranker = TextCrossEncoder(RERANKER, cache_dir=str(MODELS))
        self.client = QdrantClient(path=str(STORE))
        self.bm25 = {}
        for rev in ("r4", "r5"):
            ids = [i for i, p in enumerate(self.items) if p["rev"] == rev]
            corpus = [tokens(embedding_text(self.items[i])) for i in ids]
            self.bm25[rev] = (ids, BM25Okapi(corpus))
        tuned = json.loads(CALIBRATION.read_text()) if CALIBRATION.exists() else {}
        self.threshold = tuned.get("threshold", 0.0)
        self.penalty = tuned.get("enhancement_penalty", 0.0)

    def candidates(self, question: str, rev: str, depth: int = 15) -> list[int]:
        vector = next(iter(self.embedder.query_embed(question))).tolist()
        only_rev = models.Filter(must=[models.FieldCondition(key="rev", match=models.MatchValue(value=rev))])
        dense = [
            point.id
            for point in self.client.query_points(
                "passages", query=vector, query_filter=only_rev, limit=depth
            ).points
        ]
        ids, bm25 = self.bm25[rev]
        scores = bm25.get_scores(tokens(question))
        sparse = [ids[i] for i in sorted(range(len(ids)), key=lambda i: -scores[i])[:depth]]
        return list(dict.fromkeys(dense + sparse))

    def scored(self, question: str, rev: str) -> list[tuple[float, int]]:
        found = self.candidates(question, rev)
        texts = [embedding_text(self.items[i]) for i in found]
        scores = self.reranker.rerank(question, texts, batch_size=4)
        return [(float(score), i) for score, i in zip(scores, found, strict=True)]

    def rank(self, scored: list[tuple[float, int]], penalty: float, top: int = 5) -> list[dict]:
        """Order passages, preferring a base control over its narrower enhancements by `penalty`."""
        adjusted = [(score - penalty * ("(" in self.items[i]["id"]), i) for score, i in scored]
        out, seen = [], set()
        for score, i in sorted(adjusted, reverse=True):
            item = self.items[i]
            if item["id"] not in seen:  # one passage per control
                seen.add(item["id"])
                out.append(
                    {**self.prefer_statement(item["id"], i, score, adjusted), "score": round(score, 3)}
                )
            if len(out) == top:
                break
        return out

    def prefer_statement(self, control: str, best: int, score: float, adjusted: list) -> dict:
        """Quote the requirement itself over its commentary when both match about as well."""
        options = [
            (other, i)
            for other, i in adjusted
            if self.items[i]["id"] == control and self.items[i]["part"] == "statement"
        ]
        if options and max(options)[0] >= score - STATEMENT_MARGIN:
            return self.items[max(options)[1]]
        return self.items[best]

    def search(self, question: str, rev: str = "r5", top: int = 5) -> list[dict]:
        return self.rank(self.scored(question, rev), self.penalty, top)

    def key_sentence(self, question: str, passage: dict) -> str:
        text = re.sub(r"^(Control|Discussion|Supplemental Guidance):\s*", "", passage["text"])
        if passage["part"] == "statement" and len(text.split()) <= SHORT_REQUIREMENT:
            return text
        parts = [s for s in re.split(r"(?<=[.;])\s+(?=[\[A-Z(a-z])", text) if len(s.split()) > 3]
        parts = parts or [text]
        scores = list(self.reranker.rerank(question, parts, batch_size=4))
        return parts[max(range(len(parts)), key=scores.__getitem__)]

    def ask(self, question: str, rev: str = "r5") -> dict:
        hits = self.search(question, rev)
        supported = bool(hits) and hits[0]["score"] >= self.threshold
        answer = None
        if supported:
            sentence = self.key_sentence(question, hits[0])
            answer = {
                "sentence": sentence,
                "left_to_you": bool(ASSIGNMENT.search(sentence)),
                "lines": lines_covering(hits[0]["lines"], sentence),
            }
        return {
            "question": question,
            "rev": rev,
            "supported": supported,
            "threshold": self.threshold,
            "answer": answer,
            "passages": hits,
        }
