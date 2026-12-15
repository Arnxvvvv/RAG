from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app


def make_client(tmp_path) -> TestClient:
    settings = Settings(
        data_dir=tmp_path / "data",
        provider="extractive",
        anthropic_api_key=None,
        openai_api_key=None,
    )
    return TestClient(create_app(settings))


def test_health_and_empty_stats(tmp_path):
    client = make_client(tmp_path)

    health = client.get("/api/health")
    assert health.status_code == 200
    assert health.json()["status"] == "ok"

    stats = client.get("/api/stats")
    assert stats.status_code == 200
    assert stats.json() == {
        "documents": 0,
        "chunks": 0,
        "provider": "extractive",
    }


def test_upload_index_and_chat_with_citations(tmp_path):
    client = make_client(tmp_path)
    notes = (
        b"Deadlock requires four conditions: mutual exclusion, hold and wait, "
        b"no preemption, and circular wait. Deadlock prevention breaks one condition."
    )

    upload = client.post(
        "/api/documents",
        files={"file": ("os-notes.txt", notes, "text/plain")},
    )
    assert upload.status_code == 201, upload.text
    document = upload.json()
    assert document["name"] == "os-notes.txt"
    assert document["chunk_count"] >= 1

    listing = client.get("/api/documents")
    assert listing.status_code == 200
    assert len(listing.json()) == 1

    response = client.post("/api/chat", json={"question": "What conditions cause deadlock?"})
    assert response.status_code == 200, response.text
    payload = response.json()

    assert "deadlock" in payload["answer"].lower()
    assert payload["sources"]
    assert payload["sources"][0]["id"] == "S1"
    assert payload["sources"][0]["text"]
    assert payload["sources"][0]["document_name"] == "os-notes.txt"
    assert payload["mode"] == "extractive"


def test_delete_document_removes_it_from_search(tmp_path):
    client = make_client(tmp_path)
    upload = client.post(
        "/api/documents",
        files={"file": ("paging.txt", b"Paging uses a page table and frames.", "text/plain")},
    )
    document_id = upload.json()["id"]

    deleted = client.delete(f"/api/documents/{document_id}")
    assert deleted.status_code == 204
    assert client.get("/api/documents").json() == []

    response = client.post("/api/chat", json={"question": "How does paging work?"})
    assert response.status_code == 200
    assert response.json()["sources"] == []
    assert "couldn't find" in response.json()["answer"]


def test_unsupported_file_type_is_rejected(tmp_path):
    client = make_client(tmp_path)
    response = client.post(
        "/api/documents",
        files={"file": ("photo.png", b"not really a png", "image/png")},
    )
    assert response.status_code == 415


def test_demo_endpoint_loads_sample_notes(tmp_path):
    client = make_client(tmp_path)
    response = client.post("/api/demo")

    assert response.status_code == 200, response.text
    assert response.json()["added"] == 3
    assert len(client.get("/api/documents").json()) == 3

    answer = client.post("/api/chat", json={"question": "What are the four Coffman conditions?"})
    assert answer.status_code == 200
    assert answer.json()["sources"]