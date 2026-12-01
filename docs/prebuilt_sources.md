# Prebuilt document sources

No prebuilt documents have been added yet. Add only PDFs that are licensed for
redistribution or covered by explicit permission. Register each local PDF in
`data/prebuilt_pdfs/sources.json`:

```json
{
  "documents": [
    {
      "filename": "example.pdf",
      "source_url": "https://example.org/example.pdf",
      "license_or_permission": "CC BY 4.0",
      "retrieved_on": "2026-12-01"
    }
  ]
}
```

The indexer checks that every PDF has a matching record, includes the provenance
fields in its Chroma metadata, and does not download documents automatically.

