import json

import pytest

from scripts.ingest_prebuilt import load_source_manifest, validate_source_files


def test_load_source_manifest_requires_attribution_fields(tmp_path):
    manifest_path = tmp_path / "sources.json"
    manifest_path.write_text(
        json.dumps({
            "documents": [{
                "filename": "notes.pdf",
                "source_url": "https://example.org/notes.pdf",
                "license_or_permission": "CC BY 4.0",
                "retrieved_on": "2026-12-01",
            }]
        }),
        encoding="utf-8",
    )

    sources = load_source_manifest(manifest_path)

    assert sources["notes.pdf"]["license_or_permission"] == "CC BY 4.0"
    assert sources["notes.pdf"]["retrieved_on"] == "2026-12-01"


def test_load_source_manifest_rejects_missing_permission(tmp_path):
    manifest_path = tmp_path / "sources.json"
    manifest_path.write_text(
        json.dumps({
            "documents": [{
                "filename": "notes.pdf",
                "source_url": "https://example.org/notes.pdf",
                "retrieved_on": "2026-12-01",
            }]
        }),
        encoding="utf-8",
    )

    with pytest.raises(ValueError, match="license_or_permission"):
        load_source_manifest(manifest_path)


def test_validate_source_files_rejects_unregistered_pdfs(tmp_path):
    pdf_path = tmp_path / "notes.pdf"

    with pytest.raises(ValueError, match="missing source metadata"):
        validate_source_files([pdf_path], {})
