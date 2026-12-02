import os
from pathlib import Path

import httpx
import streamlit as st
import streamlit.components.v1 as components


API_BASE_URL = os.getenv("RAG_API_URL", "http://127.0.0.1:8000").rstrip("/")
speech_input = components.declare_component(
    "browser_speech_input",
    path=str(Path(__file__).parent / "mic_component"),
)


def api_request(
    method: str,
    path: str,
    *,
    timeout: float = 300.0,
    **kwargs,
) -> httpx.Response:
    try:
        with httpx.Client(timeout=timeout) as client:
            response = client.request(method, f"{API_BASE_URL}{path}", **kwargs)
    except httpx.RequestError as exc:
        raise RuntimeError(
            f"Could not reach the API at {API_BASE_URL}. Make sure the backend is running."
        ) from exc

    if not response.is_success:
        try:
            detail = response.json().get("detail", response.text)
        except ValueError:
            detail = response.text or "The API returned an error."
        raise RuntimeError(f"API error ({response.status_code}): {detail}")

    return response


st.set_page_config(page_title="Voice RAG Study Assistant", page_icon="📖")
st.title("Voice RAG Study Assistant")
st.caption("Ask questions about your PDFs and review the cited passages.")

st.session_state.setdefault("session_id", None)
st.session_state.setdefault("uploaded_document", None)
st.session_state.setdefault("last_result", None)
st.session_state.setdefault("question_text", "")
st.session_state.setdefault("speech_component_instance", 0)

prebuilt_loaded = False
with st.sidebar:
    st.header("Documents")
    try:
        health = api_request("GET", "/health", timeout=2.0).json()
        prebuilt_loaded = health.get("prebuilt_collection_loaded", False)
        if prebuilt_loaded:
            st.success("Prebuilt library is ready.")
        else:
            st.info("No prebuilt documents are indexed yet.")
    except RuntimeError as exc:
        st.error(str(exc))

    uploaded_file = st.file_uploader("Upload a PDF", type=["pdf"])
    if st.button("Index PDF", disabled=uploaded_file is None, use_container_width=True):
        try:
            response = api_request(
                "POST",
                "/upload",
                timeout=180.0,
                files={
                    "file": (
                        uploaded_file.name,
                        uploaded_file.getvalue(),
                        "application/pdf",
                    )
                },
            )
            document = response.json()
            st.session_state.session_id = document["session_id"]
            st.session_state.uploaded_document = document
            st.session_state.last_result = None
            st.success(
                f"Indexed {document['filename']}: {document['pages']} pages, "
                f"{document['chunks']} text chunks."
            )
        except RuntimeError as exc:
            st.error(str(exc))

    document = st.session_state.uploaded_document
    if document:
        st.caption(
            f"Active PDF: {document['filename']} "
            f"(expires {document['expires_at']})"
        )

has_session_document = st.session_state.session_id is not None
if not prebuilt_loaded and not has_session_document:
    st.info("Upload a PDF in the sidebar to get started.")

scope_options = {}
if has_session_document:
    scope_options["Uploaded PDF"] = "session"
if prebuilt_loaded:
    scope_options["Prebuilt library"] = "prebuilt"
    if has_session_document:
        scope_options["Both"] = "both"

if scope_options:
    st.subheader("Ask a question")
    transcript = speech_input(
        key=f"speech_input_{st.session_state.speech_component_instance}",
        height=100,
    )
    if transcript:
        st.session_state.question_text = transcript
        st.session_state.speech_component_instance += 1
        st.success("Voice transcript added. Review it before submitting.")

    with st.form("ask_question"):
        selected_scope = st.selectbox("Search in", list(scope_options))
        question = st.text_area(
            "Your question",
            placeholder="Ask a question about the selected documents...",
            max_chars=2000,
            key="question_text",
        )
        submitted = st.form_submit_button("Ask")

    if submitted:
        if not question.strip():
            st.warning("Enter a question first.")
        else:
            try:
                result = api_request(
                    "POST",
                    "/ask",
                    timeout=90.0,
                    json={
                        "question": question.strip(),
                        "scope": scope_options[selected_scope],
                        "session_id": st.session_state.session_id,
                    },
                ).json()
                st.session_state.last_result = result
            except RuntimeError as exc:
                st.error(str(exc))

result = st.session_state.last_result
if result:
    st.subheader("Answer")
    st.write(result["answer"])

    if result.get("sources"):
        st.subheader("Sources")
        for index, source in enumerate(result["sources"], start=1):
            st.caption(
                f"{index}. {source['filename']} · page {source['page']} "
                f"· relevance {source['score']:.2f}"
            )
            with st.expander(f"View passage {index}"):
                st.text(source["snippet"])

    if st.button("Read answer aloud"):
        try:
            audio_response = api_request(
                "POST",
                "/speak",
                timeout=60.0,
                json={"text": result["answer"]},
            )
            st.audio(audio_response.content, format="audio/mpeg")
        except RuntimeError as exc:
            st.error(str(exc))
