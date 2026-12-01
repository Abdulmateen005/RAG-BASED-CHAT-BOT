# Voice RAG Study Assistant

Students spend too long searching long PDFs for specific answers. This app lets users ask
English questions by voice or text and receive cited answers from a document.

## Setup

1. Create a virtual environment:

   ```powershell
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   python -m pip install -r requirements.txt
   ```

2. Copy `.env.example` to `.env` and set `GEMINI_API_KEY`. Gemini
   `gemini-embedding-001` is used for embeddings. Answer generation uses Gemini
   by default; to use Groq, set `ANSWER_PROVIDER=groq` and provide `GROQ_API_KEY`.
   The Groq model is selected with `GROQ_MODEL`.
3. Run the API:

   ```powershell
   uvicorn backend.main:app --reload
   ```

4. Run the interface in a second terminal:

   ```powershell
   streamlit run frontend/app.py
   ```

## Status

The FastAPI API supports PDF upload, retrieval, cited answers, and text-to-speech. The
Streamlit interface supports uploading a PDF, asking text or browser voice questions,
reviewing cited passages, and playing generated speech. Voice recognition requires a
browser with Web Speech API support and microphone permission. Prebuilt indexing
supports permitted PDFs registered in `data/prebuilt_pdfs/sources.json`.

Set `RAG_API_URL` if the API is not running at `http://127.0.0.1:8000`.

