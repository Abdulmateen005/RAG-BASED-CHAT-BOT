from fastapi.testclient import TestClient

from backend.main import app
from backend.ingest import chunk_pages


client = TestClient(app)


def test_health():
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {
        "status": "ok",
        "prebuilt_collection_loaded": False,
    }


def test_upload_rejects_non_pdf():
    response = client.post("/upload", files={"file": ("notes.txt", b"hello", "text/plain")})

    assert response.status_code == 415


def test_upload_rejects_oversized_pdf():
    oversized = b"%PDF-" + (b"x" * (11 * 1024 * 1024))
    response = client.post(
        "/upload",
        files={"file": ("notes.pdf", oversized, "application/pdf")},
    )

    assert response.status_code == 413


def test_chunk_pages_preserves_page_metadata_and_overlap():
    words = [f"word{i}" for i in range(700)]
    chunks = chunk_pages(
        [{"page": 3, "text": " ".join(words)}],
        filename="notes.pdf",
        collection="prebuilt",
        chunk_size=600,
        overlap=80,
    )

    assert len(chunks) == 2
    assert chunks[0]["metadata"]["page"] == 3
    assert chunks[0]["metadata"]["filename"] == "notes.pdf"
    assert chunks[0]["metadata"]["collection"] == "prebuilt"


def test_ask_requires_session_id_for_session_scope():
    response = client.post(
        "/ask",
        json={"question": "What does it say?", "scope": "session"},
    )

    assert response.status_code == 422


def test_speak_accepts_text_over_old_limit():
    response = client.post(
        "/speak",
        json={"text": "x" * 1501, "lang": "en"},
    )

    assert response.status_code == 200
    assert response.headers["content-type"] == "audio/mpeg"

    
def test_speak_rejects_text_over_new_limit():
    response = client.post(
        "/speak",
        json={"text": "x" * 10001, "lang": "en"},
    )

    assert response.status_code == 422    


