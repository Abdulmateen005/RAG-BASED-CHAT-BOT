"""Chroma retrieval across prebuilt and session collections."""

import chromadb
from google import genai

from backend.config import settings
from backend.sessions import get_session


RELEVANCE_DISTANCE_THRESHOLD = 0.55


def embed_query(text: str) -> list[float]:
    if not settings.gemini_api_key:
        raise RuntimeError("GEMINI_API_KEY is not configured")
    client = genai.Client(api_key=settings.gemini_api_key)
    response = client.models.embed_content(
        model=settings.gemini_embed_model,
        contents=text,
    )
    return response.embeddings[0].values


def retrieve(question: str, scope: str, session_id: str | None, top_k: int) -> dict:
    if scope in ("session", "both"):
        if not session_id:
            raise ValueError("session_id is required for session scope")
        if get_session(session_id) is None:
            raise LookupError("Session is missing or expired")

    query_embedding = embed_query(question)
    chroma = chromadb.PersistentClient(path=str(settings.chroma_path))
    collection_names = []
    if scope in ("prebuilt", "both"):
        collection_names.append("prebuilt")
    if scope in ("session", "both"):
        collection_names.append(f"session_{session_id}")

    sources = []
    for collection_name in collection_names:
        try:
            collection = chroma.get_collection(collection_name)
        except Exception:
            continue

        result = collection.query(
            query_embeddings=[query_embedding],
            n_results=min(top_k, collection.count()),
            include=["documents", "metadatas", "distances"],
        )
        ids = result["ids"][0]
        documents = result["documents"][0]
        metadatas = result["metadatas"][0]
        distances = result["distances"][0]

        for chunk_id, document, metadata, distance in zip(
            ids, documents, metadatas, distances
        ):
            sources.append({
                "filename": metadata["filename"],
                "page": metadata["page"],
                "collection": metadata["collection"],
                "score": round(1.0 - float(distance), 4),
                "snippet": document,
                "_distance": float(distance),
                "_chunk_id": chunk_id,
            })

    sources.sort(key=lambda source: source["_distance"])
    sources = sources[:top_k]
    relevant = [
        source for source in sources
        if source["_distance"] <= RELEVANCE_DISTANCE_THRESHOLD
    ]
    return {
        "sources": [
            {key: value for key, value in source.items() if not key.startswith("_")}
            for source in relevant
        ],
        "not_found": not relevant,
    }

