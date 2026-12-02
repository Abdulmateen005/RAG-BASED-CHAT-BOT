import logging


from fastapi import FastAPI, File, UploadFile, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi import status
import chromadb
from google import genai

from backend.config import settings
from backend.ingest import chunk_pages, extract_pdf_pages
from backend.sessions import cleanup_sessions, create_session
from backend.retrieve import retrieve
from backend.generate import generate_answer
from backend.speech import synthesize_speech
from pydantic import BaseModel, Field
from fastapi.responses import Response
from pathlib import Path
from tempfile import NamedTemporaryFile

logger = logging.getLogger(__name__)

app = FastAPI(
    title="Voice RAG Study Assistant",
    version="0.1.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


class AskRequest(BaseModel):
    question: str = Field(min_length=1, max_length=2000)
    scope: str = "prebuilt"
    session_id: str | None = None
    top_k: int = Field(default=4, ge=1, le=20)


class SpeakRequest(BaseModel):
    text: str = Field(min_length=1, max_length=10000)
    lang: str = "en"


@app.get("/health")
def health():
    cleanup_sessions()
    prebuilt_loaded = False
    try:
        chroma = chromadb.PersistentClient(path=str(settings.chroma_path))
        chroma.get_collection("prebuilt")
        prebuilt_loaded = True
    except Exception:
        pass
    return {
        "status": "ok",
        "prebuilt_collection_loaded": prebuilt_loaded,
    }



@app.post("/upload")
async def upload(file: UploadFile = File(...)):
    cleanup_sessions()

    max_bytes = settings.max_upload_mb * 1024 * 1024
    temp_path = None

    try:
        # Save the PDF in chunks instead of loading it entirely into RAM.
        with NamedTemporaryFile(suffix=".pdf", delete=False) as temp:
            temp_path = Path(temp.name)
            total_bytes = 0
            pdf_header = b""

            while True:
                chunk = await file.read(1024 * 1024)

                if not chunk:
                    break

                if not pdf_header:
                    pdf_header = chunk[:5]

                total_bytes += len(chunk)

                if total_bytes > max_bytes:
                    return JSONResponse(
                        status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                        content={
                            "detail": (
                                f"File exceeds the "
                                f"{settings.max_upload_mb} MB upload limit"
                            )
                        },
                    )

                temp.write(chunk)

        if pdf_header != b"%PDF-":
            return JSONResponse(
                status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
                content={"detail": "File is not a PDF"},
            )

        pages = extract_pdf_pages(temp_path)

    except Exception:
        logger.exception("PDF upload or extraction failed")
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            content={"detail": "The PDF could not be parsed"},
        )

    finally:
        if temp_path:
            temp_path.unlink(missing_ok=True)

        await file.close()

    if len(pages) > settings.max_pages:
        return JSONResponse(
            status_code=422,
            content={
                "detail": f"PDF exceeds the {settings.max_pages}-page limit"
            },
        )

    extractable = [page for page in pages if page["text"]]

    if not extractable:
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            content={
                "detail": (
                    "No extractable text found; scanned PDFs are not supported"
                )
            },
        )

    if not settings.gemini_api_key:
        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            content={"detail": "GEMINI_API_KEY is not configured"},
        )

    session = create_session(file.filename or "uploaded.pdf")

    chunks = chunk_pages(
        extractable,
        filename=file.filename or "uploaded.pdf",
        collection="session",
        session_id=session["session_id"],
    )

    try:
        client = genai.Client(api_key=settings.gemini_api_key)
        texts = [chunk["text"] for chunk in chunks]
        embeddings = []

        for index in range(0, len(texts), 100):
            response = client.models.embed_content(
                model=settings.gemini_embed_model,
                contents=texts[index:index + 100],
            )
            embeddings.extend(
                [item.values for item in response.embeddings]
            )

    except Exception as exc:
        logger.exception(
            "Gemini embedding failed while processing PDF upload"
        )

        status_code = getattr(exc, "status_code", None)

        if status_code == 429:
            return JSONResponse(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                content={"detail": "Embedding quota reached"},
            )

        return JSONResponse(
            status_code=status.HTTP_502_BAD_GATEWAY,
            content={"detail": "Could not generate embeddings"},
        )

    chroma = chromadb.PersistentClient(path=str(settings.chroma_path))

    collection = chroma.get_or_create_collection(
        name=f"session_{session['session_id']}",
        metadata={"hnsw:space": "cosine"},
    )

    collection.add(
        ids=[chunk["id"] for chunk in chunks],
        embeddings=embeddings,
        documents=[chunk["text"] for chunk in chunks],
        metadatas=[chunk["metadata"] for chunk in chunks],
    )

    return {
        "session_id": session["session_id"],
        "filename": file.filename,
        "pages": len(pages),
        "chunks": len(chunks),
        "expires_at": session["expires_at"],
    }



@app.post("/ask")
def ask(request: AskRequest):
    cleanup_sessions()
    if request.scope not in ("prebuilt", "session", "both"):
        return JSONResponse(
            status_code=422,
            content={"detail": "scope must be prebuilt, session, or both"},
        )

    try:
        result = retrieve(
            request.question,
            request.scope,
            request.session_id,
            request.top_k,
        )
    except ValueError as exc:
        return JSONResponse(status_code=422, content={"detail": str(exc)})
    except LookupError as exc:
        return JSONResponse(status_code=404, content={"detail": str(exc)})
    except RuntimeError as exc:
        return JSONResponse(
            status_code=503,
            content={"detail": str(exc)},
        )
    except Exception as exc:
        status_code = getattr(exc, "status_code", None)
        if status_code == 429:
            return JSONResponse(
                status_code=429,
                content={"detail": "Embedding quota reached"},
            )
        return JSONResponse(
            status_code=502,
            content={"detail": "Could not retrieve an answer"},
        )

    if result["not_found"]:
        return {
            "answer": "The documents don't cover this question.",
            "sources": [],
            "not_found": True,
        }

    try:
        answer = generate_answer(request.question, result["sources"])
    except RuntimeError as exc:
        return JSONResponse(status_code=503, content={"detail": str(exc)})
    except Exception as exc:
        logger.exception("Answer generation failed with %s", settings.answer_provider)
        status_code = getattr(exc, "status_code", None)
        if status_code == 429:
            return JSONResponse(
                status_code=429,
                content={"detail": "Generation quota reached"},
            )
        return JSONResponse(
            status_code=502,
            content={"detail": "Could not generate an answer"},
        )

    return {
        "answer": answer,
        "sources": result["sources"],
        "not_found": False,
    }


@app.post("/speak")
def speak(request: SpeakRequest):
    try:
        audio = synthesize_speech(request.text, request.lang)
    except Exception:
        return JSONResponse(
            status_code=502,
            content={"detail": "Text-to-speech service failed"},
        )
    return Response(content=audio, media_type="audio/mpeg")

