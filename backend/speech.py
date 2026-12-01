"""Text-to-speech wrapper."""

from io import BytesIO

from gtts import gTTS


def synthesize_speech(text: str, lang: str = "en") -> bytes:
    output = BytesIO()
    gTTS(text=text, lang=lang).write_to_fp(output)
    return output.getvalue()

