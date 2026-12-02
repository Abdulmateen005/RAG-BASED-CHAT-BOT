
"""Text-to-speech wrapper."""

from io import BytesIO
from gtts import gTTS


def synthesize_speech(text: str, lang: str = "en") -> bytes:
    if not text.strip():
        raise ValueError("Text cannot be empty")

    max_chars = 3000
    chunks = []
    remaining = text.strip()

    while remaining:
        if len(remaining) <= max_chars:
            chunks.append(remaining)
            break

        # Prefer splitting at a sentence boundary.
        split_at = max(
            remaining.rfind(". ", 0, max_chars),
            remaining.rfind("? ", 0, max_chars),
            remaining.rfind("! ", 0, max_chars),
        )

        if split_at <= 0:
            split_at = remaining.rfind(" ", 0, max_chars)

        if split_at <= 0:
            split_at = max_chars
        else:
            split_at += 1

        chunks.append(remaining[:split_at].strip())
        remaining = remaining[split_at:].strip()

    combined_audio = BytesIO()

    for chunk in chunks:
        audio = BytesIO()
        gTTS(text=chunk, lang=lang).write_to_fp(audio)
        combined_audio.write(audio.getvalue())

    return combined_audio.getvalue()
