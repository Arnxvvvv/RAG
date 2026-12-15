from __future__ import annotations

import math
import re
from collections import Counter
from dataclasses import dataclass

_TOKEN_RE = re.compile(r"[a-z0-9]+(?:'[a-z]+)?")

STOPWORDS = {
    "a",
    "about",
    "above",
    "after",
    "again",
    "against",
    "all",
    "am",
    "an",
    "and",
    "any",
    "are",
    "as",
    "at",
    "be",
    "because",
    "been",
    "before",
    "being",
    "below",
    "between",
    "both",
    "but",
    "by",
    "can",
    "could",
    "define",
    "definition",
    "describe",
    "difference",
    "differences",
    "did",
    "do",
    "does",
    "doing",
    "down",
    "during",
    "each",
    "example",
    "examples",
    "explain",
    "explains",
    "few",
    "for",
    "from",
    "further",
    "give",
    "list",
    "had",
    "has",
    "have",
    "having",
    "he",
    "her",
    "here",
    "hers",
    "herself",
    "him",
    "himself",
    "his",
    "how",
    "i",
    "if",
    "in",
    "into",
    "is",
    "it",
    "its",
    "itself",
    "just",
    "mean",
    "meaning",
    "means",
    "me",
    "mention",
    "mentioned",
    "more",
    "most",
    "my",
    "myself",
    "no",
    "note",
    "notes",
    "nor",
    "not",
    "now",
    "of",
    "off",
    "on",
    "once",
    "only",
    "or",
    "other",
    "our",
    "ours",
    "ourselves",
    "out",
    "over",
    "own",
    "same",
    "say",
    "says",
    "she",
    "should",
    "so",
    "some",
    "such",
    "tell",
    "than",
    "that",
    "the",
    "their",
    "theirs",
    "them",
    "themselves",
    "then",
    "there",
    "these",
    "they",
    "this",
    "those",
    "through",
    "to",
    "too",
    "under",
    "until",
    "up",
    "use",
    "used",
    "uses",
    "using",
    "very",
    "was",
    "we",
    "were",
    "what",
    "when",
    "where",
    "which",
    "while",
    "who",
    "whom",
    "why",
    "will",
    "with",
    "work",
    "working",
    "works",
    "would",
    "you",
    "your",
    "yours",
    "yourself",
    "yourselves",
}


IRREGULAR_STEMS = {
    "analyses": "analysis",
    "children": "child",
    "indices": "index",
    "indexes": "index",
    "matrices": "matrix",
    "people": "person",
    "vertices": "vertex",
}


def stem(token: str) -> str:
    """A small, dependency-free stemmer for common note-taking vocabulary."""
    token = IRREGULAR_STEMS.get(token, token)

    if token.endswith("ies") and len(token) > 4:
        return token[:-3] + "y"
    if token.endswith("ization") and len(token) > 8:
        return token[:-7]
    if token.endswith("isation") and len(token) > 8:
        return token[:-7]
    if token.endswith("izing") and len(token) > 5:
        return token[:-5]
    if token.endswith("ized") and len(token) > 5:
        return token[:-4]
    if token.endswith("ize") and len(token) > 4:
        return token[:-3]
    if token.endswith("ation") and len(token) > 6:
        token = token[:-5]
    elif token.endswith("ing") and len(token) > 5:
        token = token[:-3]
    elif token.endswith("ed") and len(token) > 4:
        token = token[:-2]
    elif token.endswith("es") and len(token) > 4:
        token = token[:-2]
    elif token.endswith("s") and not token.endswith("ss") and len(token) > 3:
        token = token[:-1]

    if token.endswith("e") and len(token) > 3:
        token = token[:-1]
    return token


def tokenize(text: str) -> list[str]:
    return [
        stem(token)
        for token in _TOKEN_RE.findall(text.lower())
        if len(token) > 1 and token not in STOPWORDS
    ]


@dataclass(frozen=True)
class ChunkRecord:
    id: int
    document_id: str
    document_name: str
    page: int | None
    chunk_index: int
    text: str
    tokens: str


@dataclass(frozen=True)
class SearchHit:
    chunk: ChunkRecord
    score: float
    matched_terms: tuple[str, ...]


def bm25_search(
    query: str,
    chunks: list[ChunkRecord],
    *,
    top_k: int = 6,
    k1: float = 1.5,
    b: float = 0.75,
) -> list[SearchHit]:
    """Rank chunks with BM25 plus a small exact-phrase bonus."""
    query_terms = list(dict.fromkeys(tokenize(query)))
    if not query_terms or not chunks:
        return []

    tokenized = [chunk.tokens.split() for chunk in chunks]
    document_frequency: Counter[str] = Counter()
    for tokens in tokenized:
        document_frequency.update(set(tokens))

    total_chunks = len(chunks)
    average_length = sum(len(tokens) for tokens in tokenized) / total_chunks
    average_length = average_length or 1.0

    query_set = set(query_terms)
    phrase = " ".join(query_terms)
    hits: list[SearchHit] = []

    for chunk, tokens in zip(chunks, tokenized):
        frequencies = Counter(tokens)
        length = len(tokens)
        score = 0.0

        for term in query_terms:
            frequency = frequencies.get(term, 0)
            if not frequency:
                continue
            doc_frequency = document_frequency.get(term, 0)
            inverse_document_frequency = math.log(
                1.0 + (total_chunks - doc_frequency + 0.5) / (doc_frequency + 0.5)
            )
            denominator = frequency + k1 * (
                1.0 - b + b * (length / average_length)
            )
            score += inverse_document_frequency * (
                frequency * (k1 + 1.0) / denominator
            )

        if score <= 0:
            continue

        matched = tuple(term for term in query_terms if term in frequencies)
        coverage = len(matched) / len(query_terms)
        score *= 0.65 + 0.35 * coverage

        if len(query_terms) > 1 and phrase in " ".join(tokens):
            score += 1.5

        hits.append(
            SearchHit(
                chunk=chunk,
                score=round(score, 4),
                matched_terms=matched,
            )
        )

    hits.sort(key=lambda hit: (-hit.score, hit.chunk.id))
    if not hits:
        return []

    # Drop weak matches so unrelated chunks do not appear as citations.
    score_floor = max(0.2, hits[0].score * 0.20)
    return [hit for hit in hits if hit.score >= score_floor][:top_k]


def make_snippet(text: str, query: str, length: int = 320) -> str:
    compact = re.sub(r"\s+", " ", text).strip()
    if len(compact) <= length:
        return compact

    terms = tokenize(query)
    lowered = compact.lower()
    positions = [lowered.find(term) for term in terms]
    positions = [position for position in positions if position >= 0]
    anchor = min(positions) if positions else 0
    start = max(0, anchor - length // 3)
    end = min(len(compact), start + length)
    start = max(0, end - length)

    if start > 0:
        next_space = compact.find(" ", start)
        if 0 <= next_space < anchor:
            start = next_space + 1
    if end < len(compact):
        previous_space = compact.rfind(" ", start, end)
        if previous_space > start + length // 2:
            end = previous_space

    snippet = compact[start:end].strip()
    if start > 0:
        snippet = "…" + snippet
    if end < len(compact):
        snippet = snippet + "…"
    return snippet