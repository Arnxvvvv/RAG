from app.chunking import chunk_pages, chunk_text


def test_chunks_respect_size_and_keep_page_numbers():
    text = "Deadlock requires mutual exclusion. " * 80
    chunks = chunk_text(text, page=7, max_chars=240, overlap_chars=60)

    assert len(chunks) > 3
    assert all(chunk.page == 7 for chunk in chunks)
    assert all(len(chunk.text) <= 240 for chunk in chunks)
    assert [chunk.index for chunk in chunks] == list(range(len(chunks)))


def test_chunks_overlap_between_neighbours():
    text = " ".join(f"Sentence number {index} explains a concept." for index in range(60))
    chunks = chunk_text(text, page=1, max_chars=260, overlap_chars=80)

    assert len(chunks) > 2
    second_words = set(chunks[1].text.split())
    first_words = set(chunks[0].text.split())
    assert second_words & first_words


def test_pages_are_chunked_independently():
    chunks = chunk_pages(
        [(1, "Page one has a short note about paging."), (2, "Page two discusses TCP.")],
        max_chars=500,
        overlap_chars=50,
    )

    assert [chunk.page for chunk in chunks] == [1, 2]
    assert "paging" in chunks[0].text
    assert "TCP" in chunks[1].text


def test_empty_text_produces_no_chunks():
    assert chunk_text("   \n\n  ", page=1) == []