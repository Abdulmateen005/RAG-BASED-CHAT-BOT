"""Build the persistent prebuilt Chroma collection."""

import json
from datetime import date
from pathlib import Path
from urllib.parse import urlparse

import chromadb
from google import genai

from backend.config import settings
from backend.ingest import chunk_pages, extract_pdf_pages


PROJECT_ROOT = Path(__file__).resolve().parents[1]
PDF_DIR = PROJECT_ROOT / "data" / "prebuilt_pdfs"
SOURCE_MANIFEST = PDF_DIR / "sources.json"


def load_source_manifest(manifest_path: Path) -> dict[str, dict[str, str]]:
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError(f"Could not read source manifest: {manifest_path}") from exc

    documents = manifest.get("documents") if isinstance(manifest, dict) else None
    if not isinstance(documents, list):
        raise ValueError("Source manifest must contain a 'documents' list")

    sources = {}
    for index, document in enumerate(documents, start=1):
        if not isinstance(document, dict):
            raise ValueError(f"Source manifest entry {index} must be an object")

        filename = document.get("filename")
        source_url = document.get("source_url")
        license_or_permission = document.get("license_or_permission")
        retrieved_on = document.get("retrieved_on")
        values = (filename, source_url, license_or_permission, retrieved_on)
        if not all(isinstance(value, str) and value.strip() for value in values):
            raise ValueError(
                f"Source manifest entry {index} requires filename, source_url, "
                "license_or_permission, and retrieved_on"
            )

        filename = filename.strip()
        source_url = source_url.strip()
        license_or_permission = license_or_permission.strip()
        retrieved_on = retrieved_on.strip()
        if Path(filename).name != filename or Path(filename).suffix.lower() != ".pdf":
            raise ValueError(f"Invalid PDF filename in source manifest entry {index}")

        parsed_url = urlparse(source_url)
        if parsed_url.scheme not in ("http", "https") or not parsed_url.netloc:
            raise ValueError(f"Invalid source URL in source manifest entry {index}")

        try:
            date.fromisoformat(retrieved_on)
        except ValueError as exc:
            raise ValueError(
                f"retrieved_on in source manifest entry {index} must use YYYY-MM-DD"
            ) from exc

        key = filename.casefold()
        if key in sources:
            raise ValueError(f"Duplicate source manifest entry for {filename}")
        sources[key] = {
            "filename": filename,
            "source_url": source_url,
            "license_or_permission": license_or_permission,
            "retrieved_on": retrieved_on,
        }

    return sources


def validate_source_files(
    pdf_files: list[Path],
    sources: dict[str, dict[str, str]],
) -> None:
    pdf_names = {path.name.casefold() for path in pdf_files}
    source_names = set(sources)
    missing_sources = sorted(pdf_names - source_names)
    missing_pdfs = sorted(source_names - pdf_names)
    if missing_sources or missing_pdfs:
        details = []
        if missing_sources:
            details.append(f"missing source metadata for: {', '.join(missing_sources)}")
        if missing_pdfs:
            details.append(f"manifest PDFs not found: {', '.join(missing_pdfs)}")
        raise ValueError("; ".join(details))


def main() -> None:
    pdf_files = sorted(path for path in PDF_DIR.glob("*.pdf") if path.is_file())
    if not pdf_files:
        print("No permitted prebuilt PDFs found in data/prebuilt_pdfs/")
        return
    sources = load_source_manifest(SOURCE_MANIFEST)
    validate_source_files(pdf_files, sources)
    if not settings.gemini_api_key:
        raise RuntimeError("Set GEMINI_API_KEY before ingesting the prebuilt library")

    chroma = chromadb.PersistentClient(path=str(settings.chroma_path))
    try:
        chroma.delete_collection("prebuilt")
    except Exception:
        pass
    collection = chroma.get_or_create_collection(
        name="prebuilt",
        metadata={"hnsw:space": "cosine"},
    )

    client = genai.Client(api_key=settings.gemini_api_key)
    total_chunks = 0
    for pdf_path in pdf_files:
        source = sources[pdf_path.name.casefold()]
        pages = extract_pdf_pages(pdf_path.read_bytes())
        extractable = [page for page in pages if page["text"]]
        if not extractable:
            print(f"Skipping {pdf_path.name}: no extractable text")
            continue

        chunks = chunk_pages(
            extractable,
            filename=pdf_path.name,
            collection="prebuilt",
        )
        for chunk in chunks:
            chunk["metadata"].update({
                "source_url": source["source_url"],
                "license_or_permission": source["license_or_permission"],
                "retrieved_on": source["retrieved_on"],
            })
        texts = [chunk["text"] for chunk in chunks]
        embeddings = []
        for index in range(0, len(texts), 100):
            response = client.models.embed_content(
                model=settings.gemini_embed_model,
                contents=texts[index:index + 100],
            )
            embeddings.extend([item.values for item in response.embeddings])

        collection.add(
            ids=[chunk["id"] for chunk in chunks],
            embeddings=embeddings,
            documents=texts,
            metadatas=[chunk["metadata"] for chunk in chunks],
        )
        total_chunks += len(chunks)
        print(f"Ingested {pdf_path.name}: {len(pages)} pages, {len(chunks)} chunks")

    print(f"Prebuilt collection ready: {total_chunks} chunks")


if __name__ == "__main__":
    main()

