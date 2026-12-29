# SpecTrace

Ask a question about NIST SP 800-53 (the US government's catalogue of security and privacy controls)
and get the passage that answers it, highlighted on the real PDF page. Or compare any control between
revision 4 and revision 5, word by word.

![A question answered on the page](docs/reader.png)

![Revision 4 and 5 side by side](docs/compare.png)

## How it works

1. `parse.py` reads both PDFs into 2,111 controls and enhancements, keeping the position of every line.
2. Passages are searched two ways, by meaning (bge-small embeddings in Qdrant) and by keywords (BM25).
3. A cross-encoder reranks the combined candidates. The answer is quoted from the document, never written by a model.
4. If the best match scores too low, it says there is not enough evidence.

## Results

60 questions that I wrote and labelled (`eval/questions.jsonl`). Half were used to tune the ranking and
the refusal threshold; these numbers are from the other half. I had seen that half's misses once before
changing the ranking, so treat it as a check, not a blind test.

| Held-out questions | Result |
| --- | --- |
| Right control ranked first | 16 of 21 |
| Right control in the top 5 | 19 of 21 |
| Off-topic questions refused | 9 of 9 |
| Answerable questions wrongly refused | 2 of 21 |

The off-topic questions are clearly unrelated to security, so refusing them is the easy case. A question
that sounds like security but is not covered could still get a confident quote.

## Run it

Python 3.11 or newer and Node 22. The first build downloads the two PDFs and two small models, then
takes several minutes to index on a laptop CPU.

```bash
pip install -r requirements.txt
python -m spectrace.ingest
(cd web && npm ci && npm run build)
uvicorn spectrace.server:app --port 8096
```

Open http://localhost:8096.

## Test

```bash
pip install -r requirements-dev.txt
pytest
python -m spectrace.evaluate
```

## Stack

Python, FastAPI, fastembed (ONNX), Qdrant, BM25, pdfplumber, PDFium, React, TypeScript.
