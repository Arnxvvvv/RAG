from app.config import Settings
from app.llm import _extractive_answer
from app.retrieval import ChunkRecord, SearchHit


def test_extractive_answer_keeps_numbered_lists_intact(tmp_path):
    text = (
        "A deadlock requires all four Coffman conditions: "
        "1. Mutual exclusion: at least one resource is held. "
        "2. Hold and wait: a process holds a resource. "
        "3. No preemption: resources cannot be taken. "
        "4. Circular wait: a cycle exists. "
        "Deadlock prevention breaks one condition."
    )
    chunk = ChunkRecord(
        id=1,
        document_id="doc-1",
        document_name="os-notes.md",
        page=1,
        chunk_index=0,
        text=text,
        tokens="deadlock coffman conditions mutual exclusion hold wait preemption circular",
    )
    hit = SearchHit(chunk=chunk, score=5.0, matched_terms=("deadlock", "coffman"))

    result = _extractive_answer("What are the Coffman conditions?", [hit])

    assert "Mutual exclusion" in result.text
    assert "Circular wait" in result.text
    assert "[S1]" in result.text
    assert "##" not in result.text


def test_settings_default_to_extractive_without_keys(tmp_path):
    settings = Settings(
        data_dir=tmp_path,
        provider="auto",
        anthropic_api_key=None,
        openai_api_key=None,
    )
    assert settings.resolved_provider == "extractive"