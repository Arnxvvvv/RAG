from __future__ import annotations

import logging
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path

from fastapi import FastAPI, File, HTTPException, Response, UploadFile
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from .chunking import chunk_pages
from .config import Settings
from .database import Database
from .documents import DocumentError, SUPPORTED_EXTENSIONS, display_name, extract_pages
from .llm import answer_question
from .retrieval import bm25_search, make_snippet
from .schemas import ChatRequest, ChatResponse, DocumentOut, SourceOut, StatsOut

logger = logging.getLogger(__name__)


def _ingest_document(
    *,
    filename: str,
    data: bytes,
    db: Database,
    settings: Settings,
) -> dict:
    name = display_name(filename)
    extension = Path(name).suffix.lower()
    if extension not in SUPPORTED_EXTENSIONS:
        supported = ", ".join(sorted(SUPPORTED_EXTENSIONS))
        raise DocumentError(f"Unsupported file type. Supported types: {supported}")

    pages = extract_pages(name, data)
    chunks = chunk_pages(
        pages,
        max_chars=settings.chunk_size,
        overlap_chars=settings.chunk_overlap,
    )
    if not chunks:
        raise DocumentError("No readable passages were found in this document.")

    document_id = uuid.uuid4().hex[:12]
    created_at = datetime.now(timezone.utc).isoformat(timespec="seconds")

    settings.upload_dir.mkdir(parents=True, exist_ok=True)
    upload_path = settings.upload_dir / f"{document_id}{extension}"
    upload_path.write_bytes(data)

    try:
        db.add_document(
            document_id=document_id,
            name=name,
            extension=extension,
            size=len(data),
            created_at=created_at,
            chunks=chunks,
        )
    except Exception:
        upload_path.unlink(missing_ok=True)
        raise

    return {
        "id": document_id,
        "name": name,
        "extension": extension,
        "size": len(data),
        "created_at": created_at,
        "chunk_count": len(chunks),
    }


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or Settings.from_env()
    settings.data_dir.mkdir(parents=True, exist_ok=True)
    settings.upload_dir.mkdir(parents=True, exist_ok=True)

    db = Database(settings.db_path)
    db.init()

    app = FastAPI(
        title="Notes Copilot",
        description="Local-first RAG over your college notes, with citations.",
        version="1.0.0",
        docs_url="/api/docs",
        redoc_url=None,
    )
    app.state.settings = settings
    app.state.db = db

    @app.get("/api/health")
    def health() -> dict:
        return {
            "status": "ok",
            "provider": settings.resolved_provider,
            "model": settings.resolved_model or None,
        }

    @app.get("/api/stats", response_model=StatsOut)
    def stats() -> StatsOut:
        data = db.stats()
        return StatsOut(
            documents=data["documents"],
            chunks=data["chunks"],
            provider=settings.resolved_provider,
        )

    @app.get("/api/documents", response_model=list[DocumentOut])
    def list_documents() -> list[DocumentOut]:
        return [DocumentOut(**document) for document in db.list_documents()]

    @app.post("/api/documents", response_model=DocumentOut, status_code=201)
    async def upload_document(file: UploadFile = File(...)) -> DocumentOut:
        filename = display_name(file.filename or "notes.txt")
        extension = Path(filename).suffix.lower()
        if extension not in SUPPORTED_EXTENSIONS:
            supported = ", ".join(sorted(SUPPORTED_EXTENSIONS))
            raise HTTPException(
                status_code=415,
                detail=f"Unsupported file type. Supported types: {supported}",
            )

        data = await file.read(settings.max_upload_bytes + 1)
        if len(data) > settings.max_upload_bytes:
            raise HTTPException(
                status_code=413,
                detail=f"File is larger than {settings.max_upload_mb} MB.",
            )
        if not data:
            raise HTTPException(status_code=422, detail="The uploaded file is empty.")

        try:
            document = _ingest_document(
                filename=filename,
                data=data,
                db=db,
                settings=settings,
            )
        except DocumentError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

        return DocumentOut(**document)

    @app.delete("/api/documents/{document_id}", status_code=204)
    def delete_document(document_id: str) -> Response:
        document = db.get_document(document_id)
        if not document:
            raise HTTPException(status_code=404, detail="Document not found.")

        db.delete_document(document_id)
        upload_path = settings.upload_dir / f"{document_id}{document['extension']}"
        upload_path.unlink(missing_ok=True)
        return Response(status_code=204)

    @app.post("/api/demo")
    def load_sample_notes() -> dict:
        added: list[dict] = []
        if settings.sample_dir.is_dir():
            for path in sorted(settings.sample_dir.glob("*.md")):
                if db.document_exists(path.name):
                    continue
                try:
                    added.append(
                        _ingest_document(
                            filename=path.name,
                            data=path.read_bytes(),
                            db=db,
                            settings=settings,
                        )
                    )
                except DocumentError as exc:
                    logger.warning("Could not load sample %s: %s", path.name, exc)

        return {
            "added": len(added),
            "documents": db.list_documents(),
        }

    @app.post("/api/chat", response_model=ChatResponse)
    def chat(request: ChatRequest) -> ChatResponse:
        started = time.perf_counter()
        question = request.question.strip()
        if not question:
            raise HTTPException(status_code=422, detail="Question cannot be empty.")

        hits = bm25_search(
            question,
            db.all_chunks(),
            top_k=request.top_k or settings.top_k,
        )
        result = answer_question(question, hits, settings)

        sources = [
            SourceOut(
                id=f"S{index}",
                document_id=hit.chunk.document_id,
                document_name=hit.chunk.document_name,
                page=hit.chunk.page,
                snippet=make_snippet(hit.chunk.text, question),
                text=hit.chunk.text,
                score=hit.score,
            )
            for index, hit in enumerate(hits, start=1)
        ]

        return ChatResponse(
            answer=result.text,
            mode=result.mode,
            sources=sources,
            latency_ms=round((time.perf_counter() - started) * 1000),
            notice=result.notice,
        )

    if settings.static_dir.is_dir():
        app.mount(
            "/static",
            StaticFiles(directory=str(settings.static_dir)),
            name="static",
        )

        @app.get("/", include_in_schema=False)
        def index() -> FileResponse:
            return FileResponse(settings.static_dir / "index.html")

    return app


app = create_app()