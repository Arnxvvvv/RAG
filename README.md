# Notes Copilot

**Ask your college notes. Get answers with citations.**

A local-first RAG app that turns PDFs, DOCX files, Markdown, and text notes into a searchable study assistant. Every answer points back to the document and page it came from.

![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-0.115%2B-009688?logo=fastapi&logoColor=white)
![SQLite](https://img.shields.io/badge/SQLite-local--first-003B57?logo=sqlite&logoColor=white)
![Tests](https://img.shields.io/badge/tests-15%20passing-2ea44f)

---

## Why this project is interesting

Most student projects stop at CRUD. This one has a real pipeline:

- **Document ingestion** with page-aware parsing
- **Sentence-aware chunking** with overlap
- **BM25 retrieval** with stemming and weak-match filtering
- **Grounded answering** with inline citations
- **A real UI** for uploads, chat, and source inspection
- **A graceful fallback** that works with zero API keys

The default mode is extractive: it quotes the strongest passages directly. Add an LLM key and it switches to natural-language answers while keeping the same citations.

---

## Features

- Upload **PDF, DOCX, MD, and TXT** files (up to 15 MB)
- Page-level citations for PDFs
- Drag-and-drop document library
- BM25 ranking with a lightweight stemmer
- Inline citation chips like `[S1]`
- Full source passage viewer with copy button
- Sample DBMS, OS, and Networks notes included
- SQLite storage — no external database
- Optional Anthropic, OpenAI, or local Ollama generation
- Automatic extractive fallback if the LLM is unavailable
- Tested retrieval, chunking, and API behavior

---

## Quick start

```bash
cd RAG
python3 -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python run.py
```

Open **http://127.0.0.1:8000**, click **Load sample notes**, and ask:

> What are the four Coffman conditions for deadlock?

You should get the four conditions with a citation to `operating-systems-notes.md`.

### Reset your data

Documents and indexes live in `data/`. To start fresh:

```bash
rm -rf data
```

---

## Connect an LLM (optional)

The app works immediately without an API key. For generated prose instead of direct excerpts:

```bash
cp .env.example .env
```

Then set one provider in `.env`.

### Anthropic

```env
RAG_LLM_PROVIDER=anthropic
ANTHROPIC_API_KEY=sk-ant-...
RAG_LLM_MODEL=claude-sonnet-5-5
```

### OpenAI

```env
RAG_LLM_PROVIDER=openai
OPENAI_API_KEY=sk-...
RAG_LLM_MODEL=gpt-4o-mini
```

### Ollama (fully local)

```bash
ollama serve
ollama pull llama3.2
```

```env
RAG_LLM_PROVIDER=ollama
RAG_LLM_MODEL=llama3.2
RAG_OLLAMA_URL=http://localhost:11434
```

If the provider request fails, the app returns an extractive answer and shows a small notice instead of breaking the chat.

---

## How it works

```text
                  ┌──────────────────────────────────────────┐
  PDF / DOCX /    │  extract pages → clean text → chunk      │
  MD / TXT  ────► │  (1000 chars, 160 overlap, page-aware)   │
                  └──────────────────┬───────────────────────┘
                                     ▼
                              ┌─────────────┐
                              │   SQLite    │
                              │ documents + │
                              │   chunks    │
                              └──────┬──────┘
                                     │
  Question ──► tokenize + stem ──► BM25 search
                                     │
                                     ▼
                          top chunks + weak-match filter
                                     │
                    ┌────────────────┴────────────────┐
                    ▼                                 ▼
            LLM generation                   Extractive fallback
       (Anthropic/OpenAI/Ollama)          (quotes + citation markers)
                    └────────────────┬────────────────┘
                                     ▼
                         answer + [S1] [S2] citations
```

### Retrieval details

1. **Parse** each page separately so PDF citations keep the correct page number.
2. **Clean** whitespace while preserving headings and list structure.
3. **Chunk** with sentence-aware packing, 1,000-character chunks, and 160-character overlap.
4. **Tokenize** with stopword removal and a small dependency-free stemmer (`paging` → `pag`, `processes` → `process`).
5. **Rank** with BM25 (`k1=1.5`, `b=0.75`) plus an exact-phrase bonus.
6. **Filter** weak matches relative to the best score so unrelated chunks do not become citations.
7. **Diversify** extractive answers across sources and include worked examples when present.

---

## API

| Method | Endpoint | Purpose |
| --- | --- | --- |
| `GET` | `/api/health` | Health check and active provider |
| `GET` | `/api/stats` | Document and chunk counts |
| `GET` | `/api/documents` | List indexed documents |
| `POST` | `/api/documents` | Upload and index a file |
| `DELETE` | `/api/documents/{id}` | Delete a document and its chunks |
| `POST` | `/api/demo` | Load the included sample notes |
| `POST` | `/api/chat` | Ask a question and get cited sources |

Example:

```bash
curl -X POST http://127.0.0.1:8000/api/chat \
  -H "Content-Type: application/json" \
  -d '{"question":"What is the difference between TCP and UDP?"}'
```

```json
{
  "answer": "I found these relevant passages in your notes:\n\n- TCP is connection-oriented... [S1]\n- UDP is connectionless... [S1]",
  "mode": "extractive",
  "sources": [
    {
      "id": "S1",
      "document_name": "computer-networks-notes.md",
      "page": 1,
      "snippet": "TCP is connection-oriented...",
      "text": "Full retrieved passage...",
      "score": 6.42
    }
  ],
  "latency_ms": 3,
  "notice": null
}
```

Interactive API docs are available at **http://127.0.0.1:8000/api/docs**.

---

## Project structure

```text
RAG/
├── app/
│   ├── main.py          # FastAPI app, routes, upload handling
│   ├── config.py        # Environment settings
│   ├── database.py      # SQLite schema and queries
│   ├── chunking.py      # Sentence-aware, page-aware chunking
│   ├── retrieval.py     # Tokenizer, stemmer, BM25, snippets
│   ├── documents.py     # PDF, DOCX, MD, TXT extraction
│   ├── llm.py           # Provider calls + extractive fallback
│   └── schemas.py       # Pydantic request/response models
├── static/
│   ├── index.html
│   ├── styles.css
│   └── app.js
├── sample_docs/         # DBMS, OS, and Networks notes
├── tests/               # Chunking, retrieval, LLM, and API tests
├── .github/workflows/   # GitHub Actions test workflow
├── requirements.txt
├── requirements-dev.txt
├── run.py
└── README.md
```

---

## Development

```bash
source .venv/bin/activate
pip install -r requirements-dev.txt
python -m pytest
```

Expected output:

```text
15 passed
```

The suite covers:

- chunk sizing, overlap, and page numbers
- BM25 ranking and unrelated-query rejection
- numbered-list preservation in extractive answers
- upload → index → chat → citation flow
- document deletion
- unsupported file rejection
- sample-notes loading

---

## Design decisions

**Why BM25 instead of embeddings?**
BM25 is fast, explainable, and needs no model download. For lecture notes with technical vocabulary, lexical retrieval is surprisingly strong. The retrieval interface is isolated in `retrieval.py`, so hybrid or vector search can be added without touching the API.

**Why page-aware chunking?**
A citation is only useful if it points to something a student can open. Chunking each PDF page independently keeps page numbers exact.

**Why an extractive fallback?**
A portfolio project should run on a fresh clone with no API key. The fallback quotes real passages, so it never invents an answer.

**Why SQLite?**
One file, zero setup, and enough performance for personal note collections. If this grew to a multi-user app, the storage layer could move to Postgres without changing the retrieval API.

---

## Limitations and next steps

- Scanned PDFs need OCR before upload; the app only reads selectable text.
- BM25 is lexical, so synonyms not present in the notes may be missed.
- Extractive mode quotes passages instead of writing a polished paragraph.
- There is no authentication; it is designed for local use.

Natural next steps:

- Hybrid search with local embeddings
- Streaming answers
- OCR pipeline for scanned notes
- Chat history per document
- Highlighted citation positions inside the PDF
- Docker deployment

---

## License

MIT — see [LICENSE](LICENSE).