import base64
import hashlib
import io
import json
import logging
import struct
from typing import Any, Literal

from openai import APIError, AsyncOpenAI, RateLimitError
from openai.types.chat import ChatCompletionMessageParam

from app.config import settings
from app.core.ports.cache import IEmbeddingCache

logger = logging.getLogger(__name__)


class AIService:
    """Single integration point with the LLM. No direct AsyncOpenAI imports elsewhere."""

    _client: AsyncOpenAI | None = None
    _cache: IEmbeddingCache | None = None

    @classmethod
    def _get_client(cls) -> AsyncOpenAI:
        if cls._client is None:
            if not settings.OPENAI_API_KEY:
                raise RuntimeError("OPENAI_API_KEY is not configured.")
            cls._client = AsyncOpenAI(
                api_key=settings.OPENAI_API_KEY.get_secret_value()
            )
        return cls._client

    @classmethod
    def initialize_cache(cls, cache_adapter: IEmbeddingCache) -> None:
        """Inject the embedding cache dependency."""
        cls._cache = cache_adapter

    @classmethod
    async def analyze_text(
        cls, prompt: str, temperature: float = 0.1
    ) -> dict[str, Any] | None:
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
        except RateLimitError as e:
            logger.error(f"OpenAI rate limit (429) TEXT: quota or balance exceeded. {e}")
            return None
        except APIError as e:
            logger.error(f"OpenAI API error TEXT: {e}")
            return None
        except Exception as e:
            logger.error(f"LLM Text API error: {e}")
            return None

    @classmethod
    async def generate_embedding(cls, text: str) -> list[float] | None:
        text_hash = hashlib.md5(text.encode("utf-8")).hexdigest()
        cache_key = f"emb:{text_hash}"

        if cls._cache:
            try:
                cached_emb = await cls._cache.get_embedding(cache_key)
                if cached_emb:
                    raw_bytes = base64.b64decode(cached_emb)
                    num_floats = len(raw_bytes) // 4
                    return list(struct.unpack(f"{num_floats}f", raw_bytes))
            except Exception as e:
                logger.warning(f"Embedding cache read error: {e}")

        client = cls._get_client()
        try:
            response = await client.embeddings.create(
                input=text, model=settings.OPENAI_EMBEDDING_MODEL
            )
            embedding = response.data[0].embedding

            if cls._cache:
                try:
                    packed_emb = struct.pack(f"{len(embedding)}f", *embedding)
                    b64_emb = base64.b64encode(packed_emb).decode("ascii")
                    await cls._cache.set_embedding(cache_key, b64_emb, 2592000)
                except Exception as e:
                    logger.warning(f"Embedding cache write error: {e}")

            return embedding

        except RateLimitError as e:
            logger.error(f"OpenAI rate limit (429) EMBEDDING: quota or balance exceeded. {e}")
            return None
        except APIError as e:
            logger.error(f"OpenAI API error EMBEDDING: {e}")
            return None
        except Exception as e:
            logger.error(f"Embedding API error: {e}")
            return None

    @classmethod
    async def analyze_image(
        cls,
        prompt: str,
        image_bytes: bytes,
        temperature: float = 0.1,
        quality: Literal["low", "high", "auto"] | None = None,
    ) -> dict[str, Any] | None:
        client = cls._get_client()
        base64_image = base64.b64encode(image_bytes).decode("utf-8")
        img_detail = quality or settings.DETAIL_IMAGE_QUALITY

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
            logger.error(f"LLM returned invalid JSON: {e}")
            return None
        except RateLimitError as e:
            logger.error(f"OpenAI rate limit (429) VISION: quota or balance exceeded. {e}")
            return None
        except APIError as e:
            logger.error(f"OpenAI API error VISION: {e}")
            return None
        except Exception as e:
            logger.error(f"LLM Vision API error: {e}")
            return None

    @classmethod
    async def transcribe_voice(cls, voice_bytes: bytes, language: str) -> str | None:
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
        except RateLimitError as e:
            logger.error(f"OpenAI rate limit (429) VOICE: quota or balance exceeded. {e}")
            return None
        except APIError as e:
            logger.error(f"OpenAI API error VOICE: {e}")
            return None
        except Exception as e:
            logger.error(f"Whisper API error: {e}")
            return None

    @classmethod
    async def generate_mentor_advice(
        cls, system_prompt: str, user_data_json: str, temperature: float = 0.5
    ) -> dict[str, Any] | None:
        """Send a request to the AI mentor and return the parsed JSON response."""
        client = cls._get_client()
        try:
            response = await client.chat.completions.create(
                model=settings.LLM_TEXT_MODEL,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": f"DATA: {user_data_json}"},
                ],
                temperature=temperature,
                response_format={"type": "json_object"},
            )
            content = response.choices[0].message.content
            return json.loads(content) if content else None
        except RateLimitError as e:
            logger.error(f"OpenAI rate limit (429) MENTOR: quota or balance exceeded. {e}")
            return None
        except APIError as e:
            logger.error(f"OpenAI API error MENTOR: {e}")
            return None
        except json.JSONDecodeError as e:
            logger.error(f"LLM returned invalid JSON for mentor: {e}")
            return None
        except Exception as e:
            logger.error(f"LLM Mentor API error: {e}")
            return None
