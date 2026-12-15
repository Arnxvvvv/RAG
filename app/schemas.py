from __future__ import annotations

from pydantic import BaseModel, Field


class ChatRequest(BaseModel):
    question: str = Field(min_length=1, max_length=2000)
    top_k: int | None = Field(default=None, ge=1, le=12)


class SourceOut(BaseModel):
    id: str
    document_id: str
    document_name: str
    page: int | None
    snippet: str
    text: str
    score: float


class ChatResponse(BaseModel):
    answer: str
    mode: str
    sources: list[SourceOut]
    latency_ms: int
    notice: str | None = None


class DocumentOut(BaseModel):
    id: str
    name: str
    extension: str
    size: int
    created_at: str
    chunk_count: int


class StatsOut(BaseModel):
    documents: int
    chunks: int
    provider: str