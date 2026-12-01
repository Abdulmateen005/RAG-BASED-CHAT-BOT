from pathlib import Path

from streamlit.testing.v1 import AppTest


def test_frontend_renders_voice_input_for_active_document():
    app_path = Path(__file__).parents[1] / "frontend" / "app.py"
    app = AppTest.from_file(str(app_path))
    app.session_state["session_id"] = "s_test"
    app.session_state["uploaded_document"] = {
        "filename": "sample.pdf",
        "expires_at": "2099-01-01T00:00:00Z",
    }
    app.run(timeout=10)

    assert not app.exception
    assert app.title[0].value == "Voice RAG Study Assistant"
    assert any(
        getattr(element, "key", None) == "speech_input_0"
        for element in app.main.children.values()
    )
