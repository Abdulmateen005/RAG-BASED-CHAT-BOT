# Prebuilt PDFs

Only add PDFs that may be redistributed. For each PDF placed in this directory,
add a matching entry to `sources.json` with its source URL, redistribution
license or permission, and retrieval date (`YYYY-MM-DD`). The indexer refuses
to run when PDFs and source records do not match.

Run the indexer from the project root:

```powershell
.\.venv\Scripts\python.exe -m scripts.ingest_prebuilt
```

