# Architecture

The application uses FastAPI for the API, Chroma for retrieval, Gemini for embeddings and
answer generation, gTTS for audio, and Streamlit for the interface.

## Default chunk settings

- Chunk size: 600 tokens
- Overlap: 80 tokens
- Top-k retrieval: 4

## Retrieval flow

Uploads are validated, parsed one page at a time, chunked in 600-word windows, embedded
with the configured Gemini embedding model, and stored in a temporary Chroma collection.
Questions are embedded and retrieved across the prebuilt and session collections. Answers
are generated only from the relevant retrieved context.

