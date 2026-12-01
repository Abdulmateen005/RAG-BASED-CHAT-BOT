"""Upload session creation and expiry cleanup."""

from datetime import datetime, timedelta, timezone
from threading import Lock
from uuid import uuid4

import chromadb

from backend.config import settings


_sessions: dict[str, dict] = {}
_lock = Lock()


def create_session(filename: str) -> dict:
    now = datetime.now(timezone.utc)
    expires = now + timedelta(minutes=settings.session_ttl_minutes)
    session_id = f"s_{uuid4().hex[:12]}"

    with _lock:
        _sessions[session_id] = {
            "filename": filename,
            "created_at": now,
            "expires_at": expires,
            "last_access": now,
        }

    return {
        "session_id": session_id,
        "expires_at": expires.isoformat().replace("+00:00", "Z"),
    }


def touch_session(session_id: str) -> dict | None:
    now = datetime.now(timezone.utc)
    with _lock:
        session = _sessions.get(session_id)
        if session is None:
            return None
        if now >= session["expires_at"]:
            del _sessions[session_id]
            delete_session_collection(session_id)
            return None
        session["last_access"] = now
        session["expires_at"] = now + timedelta(minutes=settings.session_ttl_minutes)
        return session


def cleanup_sessions() -> int:
    now = datetime.now(timezone.utc)
    expired = []
    with _lock:
        for session_id, session in list(_sessions.items()):
            if now >= session["expires_at"]:
                expired.append(session_id)
                del _sessions[session_id]

    for session_id in expired:
        delete_session_collection(session_id)
    return len(expired)


def get_session(session_id: str) -> dict | None:
    return touch_session(session_id)


def delete_session_collection(session_id: str) -> None:
    client = chromadb.PersistentClient(path=str(settings.chroma_path))
    try:
        client.delete_collection(f"session_{session_id}")
    except Exception:
        pass

