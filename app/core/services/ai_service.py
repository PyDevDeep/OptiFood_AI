import base64
import io
import json
import logging
from typing import Optional

from openai import AsyncOpenAI

from app.config import settings

logger = logging.getLogger(__name__)


class AIService:
    """
    Єдина точка інтеграції з LLM.
    Жодних прямих імпортів AsyncOpenAI поза цим сервісом.
    """

    _client: AsyncOpenAI | None = None

    @classmethod
    def _get_client(cls) -> AsyncOpenAI:
        if cls._client is None:
            if not settings.OPENAI_API_KEY:
                raise RuntimeError("Критична помилка: OPENAI_API_KEY не налаштовано.")
            cls._client = AsyncOpenAI(
                api_key=settings.OPENAI_API_KEY.get_secret_value()
            )
        return cls._client

    @classmethod
    async def analyze_text(
        cls, prompt: str, temperature: float = 0.1
    ) -> Optional[dict]:
        client = cls._get_client()
        try:
            response = await client.chat.completions.create(
                model=settings.LLM_TEXT_MODEL,
                messages=[{"role": "system", "content": prompt}],
                temperature=temperature,
                response_format={"type": "json_object"},
            )
            result_text = response.choices[0].message.content
            return json.loads(result_text) if result_text else None
        except Exception as e:
            logger.error(f"Помилка LLM Text API: {e}")
            return None

    @classmethod
    async def generate_embedding(cls, text: str) -> Optional[list[float]]:
        """Генерує векторне представлення тексту для семантичного пошуку."""
        client = cls._get_client()
        try:
            response = await client.embeddings.create(
                model=settings.LLM_EMBEDDING_MODEL,
                input=text,
                encoding_format="float",
            )
            return response.data[0].embedding
        except Exception as e:
            logger.error(f"Помилка LLM Embedding API: {e}")
            return None

    @classmethod
    async def analyze_image(
        cls, prompt: str, image_bytes: bytes, temperature: float = 0.1
    ) -> Optional[dict]:
        client = cls._get_client()
        base64_image = base64.b64encode(image_bytes).decode("utf-8")
        try:
            response = await client.chat.completions.create(
                model=settings.LLM_VISION_MODEL,
                messages=[
                    {
                        "role": "user",
                        "content": [
                            {"type": "text", "text": prompt},
                            {
                                "type": "image_url",
                                "image_url": {
                                    "url": f"data:image/jpeg;base64,{base64_image}",
                                    "detail": "low",
                                },
                            },
                        ],
                    }
                ],
                temperature=temperature,
                response_format={"type": "json_object"},
            )
            result_text = response.choices[0].message.content
            return json.loads(result_text) if result_text else None
        except Exception as e:
            logger.error(f"Помилка LLM Vision API: {e}")
            return None

    @classmethod
    async def transcribe_voice(cls, voice_bytes: bytes, language: str) -> Optional[str]:
        client = cls._get_client()
        audio_file = io.BytesIO(voice_bytes)
        audio_file.name = "voice.ogg"
        try:
            transcription = await client.audio.transcriptions.create(
                model=settings.LLM_VOICE_MODEL,
                file=audio_file,
                language=language,
            )
            return transcription.text
        except Exception as e:
            logger.error(f"Помилка LLM Voice API (Whisper): {e}")
            return None
