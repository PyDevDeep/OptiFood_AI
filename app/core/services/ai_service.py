import base64
import hashlib
import io
import json
import logging
import struct
from typing import Literal, Optional

from openai import AsyncOpenAI
from openai.types.chat import ChatCompletionMessageParam

from app.config import settings
from app.infrastructure.cache.redis_client import redis_client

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
    async def generate_embedding(cls, text: str) -> list[float]:
        text_hash = hashlib.md5(text.encode("utf-8")).hexdigest()
        cache_key = f"emb:{text_hash}"

        cached_emb = await redis_client.get(cache_key)
        if cached_emb:
            # Декодуємо безпечний рядок base64 назад у байти
            raw_bytes = base64.b64decode(cached_emb)
            num_floats = len(raw_bytes) // 4
            return list(struct.unpack(f"{num_floats}f", raw_bytes))

        client = cls._get_client()
        response = await client.embeddings.create(
            input=text, model=settings.OPENAI_EMBEDDING_MODEL
        )
        embedding = response.data[0].embedding

        # Пакуємо в бінарник і кодуємо в base64 рядок для сумісності з Redis decode_responses=True
        packed_emb = struct.pack(f"{len(embedding)}f", *embedding)
        b64_emb = base64.b64encode(packed_emb).decode("ascii")
        await redis_client.setex(cache_key, 2592000, b64_emb)

        return embedding

    @classmethod
    async def analyze_image(
        cls,
        prompt: str,
        image_bytes: bytes,
        temperature: float = 0.1,
        quality: Optional[Literal["low", "high", "auto"]] = None,
    ) -> Optional[dict]:
        client = cls._get_client()
        base64_image = base64.b64encode(image_bytes).decode("utf-8")
        # Використовуємо якість з аргументів або з налаштувань
        img_detail = quality or settings.DETAIL_IMAGE_QUALITY

        # Явно вказуємо тип для Pylance/Ruff
        messages: list[ChatCompletionMessageParam] = [
            {
                "role": "user",
                "content": [
                    {"type": "text", "text": prompt},
                    {
                        "type": "image_url",
                        "image_url": {
                            "url": f"data:image/jpeg;base64,{base64_image}",
                            "detail": img_detail,
                        },
                    },
                ],
            }
        ]
        try:
            response = await client.chat.completions.create(
                model=settings.LLM_VISION_MODEL,
                messages=messages,
                temperature=temperature,
                response_format={"type": "json_object"},
            )

            result_text = response.choices[0].message.content
            if not result_text:
                return None

            return json.loads(result_text)

        except json.JSONDecodeError as e:
            logger.error(f"LLM повернув некоректний JSON: {e}")
            return None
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
