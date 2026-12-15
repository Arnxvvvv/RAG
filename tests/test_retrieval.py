from app.retrieval import ChunkRecord, bm25_search, make_snippet, tokenize


def make_chunk(identifier: int, text: str, page: int = 1) -> ChunkRecord:
    return ChunkRecord(
        id=identifier,
        document_id="doc-1",
        document_name="os-notes.md",
        page=page,
        chunk_index=identifier,
        text=text,
        tokens=" ".join(tokenize(text)),
    )


def test_bm25_ranks_the_relevant_chunk_first():
    chunks = [
        make_chunk(
            1,
            "Deadlock needs mutual exclusion, hold and wait, no preemption, and circular wait.",
        ),
        make_chunk(2, "Paging maps virtual pages to physical frames using a page table."),
        make_chunk(3, "Normalization removes redundancy from relational tables."),
    ]

    hits = bm25_search("four conditions of deadlock", chunks, top_k=3)

    assert hits
    assert hits[0].chunk.id == 1
    assert "deadlock" in hits[0].matched_terms


def test_search_returns_nothing_for_unrelated_query():
    chunks = [make_chunk(1, "TCP provides reliable ordered delivery.")]
    assert bm25_search("photosynthesis chlorophyll", chunks) == []


def test_single_chunk_match_is_not_filtered_out():
    chunks = [make_chunk(1, "Paging maps virtual pages to physical frames.")]
    hits = bm25_search("paging", chunks)
    assert len(hits) == 1


def test_snippet_centres_on_a_query_term():
    text = "Introduction. " * 40 + "Deadlock is a circular wait. " + "Details. " * 40
    snippet = make_snippet(text, "deadlock", length=90)

    assert "Deadlock" in snippet
    assert snippet.startswith("…") or len(snippet) <= 90