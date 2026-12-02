"""PDF extraction and chunk generation."""
from pathlib import Path
from io import BytesIO
from uuid import uuid4
from datetime import datetime, timezone

import pdfplumber


from pathlib import Path
from io import BytesIO

def extract_pdf_pages(pdf_source: bytes | str | Path) -> list[dict]:
    pages = []

    source = (
        BytesIO(pdf_source)
        if isinstance(pdf_source, bytes)
        else pdf_source
    )

    with pdfplumber.open(source) as pdf:
        for page_number, page in enumerate(pdf.pages, start=1):
            text = (page.extract_text() or "").strip()
            pages.append({
                "page": page_number,
                "text": text,
            })

    return pages


def chunk_pages(
    pages: list[dict],
    filename: str,
    collection: str,
    session_id: str | None = None,
    chunk_size: int = 600,
    overlap: int = 80,
) -> list[dict]:
    chunks = []
    created_at = datetime.now(timezone.utc).isoformat()

    for page in pages:
        words = page["text"].split()
        if not words:
            continue

        start = 0
        while start < len(words):
            end = min(start + chunk_size, len(words))
            chunk_text = " ".join(words[start:end])
            char_start = len(" ".join(words[:start]))
            if start:
                char_start += 1
            char_end = char_start + len(chunk_text)
            chunk_id = f"{uuid4().hex}"

            metadata = {
                "chunk_id": chunk_id,
                "filename": filename,
                "page": page["page"],
                "char_start": char_start,
                "char_end": char_end,
                "collection": collection,
                "created_at": created_at,
            }
            if session_id:
                metadata["session_id"] = session_id

            chunks.append({"id": chunk_id, "text": chunk_text, "metadata": metadata})

            if end == len(words):
                break
            start = max(end - overlap, start + 1)

    return chunks

