from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from backend import generate
from backend.config import settings


def test_generate_answer_uses_groq_when_configured(monkeypatch):
    monkeypatch.setattr(settings, "answer_provider", "groq")
    monkeypatch.setattr(settings, "groq_api_key", "test-key")
    monkeypatch.setattr(settings, "groq_model", "test-model")
    response = Mock(status_code=200)
    response.json.return_value = {
        "choices": [{"message": {"content": "Answer with a citation."}}]
    }
    post = Mock(return_value=response)
    monkeypatch.setattr(generate.httpx, "post", post)

    answer = generate.generate_answer(
        "What is in the notes?",
        [{
            "filename": "notes.pdf",
            "page": 2,
            "snippet": "The answer is in this passage.",
        }],
    )

    assert answer == "Answer with a citation."
    post.assert_called_once()
    request = post.call_args.kwargs
    assert request["headers"]["Authorization"] == "Bearer test-key"
    assert request["json"]["model"] == "test-model"
    assert "notes.pdf, page 2" in request["json"]["messages"][0]["content"]


def test_generate_answer_requires_groq_key(monkeypatch):
    monkeypatch.setattr(settings, "answer_provider", "groq")
    monkeypatch.setattr(settings, "groq_api_key", "")

    with pytest.raises(RuntimeError, match="GROQ_API_KEY is not configured"):
        generate.generate_answer("Question", [{"filename": "notes.pdf", "page": 1, "snippet": "Text"}])


def test_generate_answer_preserves_gemini_provider(monkeypatch):
    monkeypatch.setattr(settings, "answer_provider", "gemini")
    monkeypatch.setattr(settings, "gemini_api_key", "test-key")

    class Model:
        def generate_content(self, **kwargs):
            assert kwargs["model"] == settings.gemini_model
            return SimpleNamespace(text=" Gemini answer ")

    monkeypatch.setattr(
        generate.genai,
        "Client",
        lambda **kwargs: SimpleNamespace(models=Model()),
    )

    answer = generate.generate_answer(
        "Question",
        [{"filename": "notes.pdf", "page": 1, "snippet": "Text"}],
    )

    assert answer == "Gemini answer"


def test_groq_rate_limit_has_429_status(monkeypatch):
    monkeypatch.setattr(settings, "answer_provider", "groq")
    monkeypatch.setattr(settings, "groq_api_key", "test-key")
    monkeypatch.setattr(generate.httpx, "post", lambda *args, **kwargs: Mock(status_code=429))

    with pytest.raises(generate.GroqRateLimitError) as error:
        generate.generate_answer(
            "Question",
            [{"filename": "notes.pdf", "page": 1, "snippet": "Text"}],
        )

    assert error.value.status_code == 429
