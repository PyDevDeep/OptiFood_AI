import base64
import json
import struct
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from openai import APIError, RateLimitError

from app.core.services.ai_service import AIService


def make_chat_response(content: str) -> MagicMock:
    msg = MagicMock()
    msg.content = content
    choice = MagicMock()
    choice.message = msg
    response = MagicMock()
    response.choices = [choice]
    return response


def make_embedding_response(embedding: list[float]) -> MagicMock:
    data_item = MagicMock()
    data_item.embedding = embedding
    response = MagicMock()
    response.data = [data_item]
    return response


def make_api_error() -> APIError:
    request = MagicMock()
    return APIError(message="API Error", request=request, body=None)


def make_rate_limit_error() -> RateLimitError:
    response = MagicMock()
    response.headers = {}
    response.status_code = 429
    return RateLimitError(message="Rate limit", response=response, body=None)


@pytest.fixture(autouse=True)
def reset_ai_service_client():
    """Reset singleton client before each test."""
    original = AIService._client
    AIService._client = None
    AIService._cache = None
    yield
    AIService._client = original


class TestAnalyzeText:
    @pytest.mark.asyncio
    @patch("app.core.services.ai_service.AsyncOpenAI")
    @patch("app.core.services.ai_service.settings")
    async def test_returns_parsed_json(self, mock_settings, mock_openai_cls):
        mock_settings.OPENAI_API_KEY = MagicMock(get_secret_value=lambda: "test-key")
        mock_settings.LLM_TEXT_MODEL = "gpt-4o"

        mock_client = AsyncMock()
        mock_client.chat.completions.create.return_value = make_chat_response(
            json.dumps({"items": [{"name": "Курка"}]})
        )
        mock_openai_cls.return_value = mock_client

        result = await AIService.analyze_text("prompt")

        assert result == {"items": [{"name": "Курка"}]}

    @pytest.mark.asyncio
    @patch("app.core.services.ai_service.AsyncOpenAI")
    @patch("app.core.services.ai_service.settings")
    async def test_returns_none_when_empty_content(self, mock_settings, mock_openai_cls):
        mock_settings.OPENAI_API_KEY = MagicMock(get_secret_value=lambda: "test-key")
        mock_settings.LLM_TEXT_MODEL = "gpt-4o"

        mock_client = AsyncMock()
        mock_client.chat.completions.create.return_value = make_chat_response("")
        mock_openai_cls.return_value = mock_client

        result = await AIService.analyze_text("prompt")
        assert result is None

    @pytest.mark.asyncio
    @patch("app.core.services.ai_service.AsyncOpenAI")
    @patch("app.core.services.ai_service.settings")
    async def test_returns_none_on_rate_limit(self, mock_settings, mock_openai_cls):
        mock_settings.OPENAI_API_KEY = MagicMock(get_secret_value=lambda: "test-key")
        mock_settings.LLM_TEXT_MODEL = "gpt-4o"

        mock_client = AsyncMock()
        mock_client.chat.completions.create.side_effect = make_rate_limit_error()
        mock_openai_cls.return_value = mock_client

        result = await AIService.analyze_text("prompt")
        assert result is None

    @pytest.mark.asyncio
    @patch("app.core.services.ai_service.AsyncOpenAI")
    @patch("app.core.services.ai_service.settings")
    async def test_returns_none_on_api_error(self, mock_settings, mock_openai_cls):
        mock_settings.OPENAI_API_KEY = MagicMock(get_secret_value=lambda: "test-key")
        mock_settings.LLM_TEXT_MODEL = "gpt-4o"

        mock_client = AsyncMock()
        mock_client.chat.completions.create.side_effect = make_api_error()
        mock_openai_cls.return_value = mock_client

        result = await AIService.analyze_text("prompt")
        assert result is None

    @pytest.mark.asyncio
    @patch("app.core.services.ai_service.AsyncOpenAI")
    @patch("app.core.services.ai_service.settings")
    async def test_returns_none_on_generic_exception(self, mock_settings, mock_openai_cls):
        mock_settings.OPENAI_API_KEY = MagicMock(get_secret_value=lambda: "test-key")
        mock_settings.LLM_TEXT_MODEL = "gpt-4o"

        mock_client = AsyncMock()
        mock_client.chat.completions.create.side_effect = RuntimeError("unexpected")
        mock_openai_cls.return_value = mock_client

        result = await AIService.analyze_text("prompt")
        assert result is None


class TestGetClient:
    def test_raises_when_no_api_key(self):
        with patch("app.core.services.ai_service.settings") as mock_settings:
            mock_settings.OPENAI_API_KEY = None
            with pytest.raises(RuntimeError, match="OPENAI_API_KEY"):
                AIService._get_client()

    def test_reuses_existing_client(self):
        mock_client = MagicMock()
        AIService._client = mock_client
        result = AIService._get_client()
        assert result is mock_client


class TestInitializeCache:
    def test_sets_cache(self):
        mock_cache = MagicMock()
        AIService.initialize_cache(mock_cache)
        assert AIService._cache is mock_cache


class TestGenerateEmbedding:
    @pytest.mark.asyncio
    @patch("app.core.services.ai_service.AsyncOpenAI")
    @patch("app.core.services.ai_service.settings")
    async def test_returns_embedding_from_api(self, mock_settings, mock_openai_cls):
        mock_settings.OPENAI_API_KEY = MagicMock(get_secret_value=lambda: "test-key")
        mock_settings.OPENAI_EMBEDDING_MODEL = "text-embedding-3-small"

        mock_client = AsyncMock()
        mock_client.embeddings.create.return_value = make_embedding_response([0.1, 0.2, 0.3])
        mock_openai_cls.return_value = mock_client

        result = await AIService.generate_embedding("курка")
        assert result == [0.1, 0.2, 0.3]

    @pytest.mark.asyncio
    @patch("app.core.services.ai_service.AsyncOpenAI")
    @patch("app.core.services.ai_service.settings")
    async def test_returns_cached_embedding(self, mock_settings, mock_openai_cls):
        mock_settings.OPENAI_API_KEY = MagicMock(get_secret_value=lambda: "test-key")
        mock_settings.OPENAI_EMBEDDING_MODEL = "text-embedding-3-small"

        embedding = [0.5, 0.6]
        packed = struct.pack(f"{len(embedding)}f", *embedding)
        b64 = base64.b64encode(packed).decode("ascii")

        mock_cache = AsyncMock()
        mock_cache.get_embedding.return_value = b64
        AIService._cache = mock_cache

        mock_client = AsyncMock()
        mock_openai_cls.return_value = mock_client

        result = await AIService.generate_embedding("курка")
        assert result is not None
        assert len(result) == 2
        mock_client.embeddings.create.assert_not_called()

    @pytest.mark.asyncio
    @patch("app.core.services.ai_service.AsyncOpenAI")
    @patch("app.core.services.ai_service.settings")
    async def test_writes_to_cache_after_api_call(self, mock_settings, mock_openai_cls):
        mock_settings.OPENAI_API_KEY = MagicMock(get_secret_value=lambda: "test-key")
        mock_settings.OPENAI_EMBEDDING_MODEL = "text-embedding-3-small"

        mock_cache = AsyncMock()
        mock_cache.get_embedding.return_value = None
        AIService._cache = mock_cache

        mock_client = AsyncMock()
        mock_client.embeddings.create.return_value = make_embedding_response([0.1, 0.2])
        mock_openai_cls.return_value = mock_client

        await AIService.generate_embedding("банан")
        mock_cache.set_embedding.assert_called_once()

    @pytest.mark.asyncio
    @patch("app.core.services.ai_service.AsyncOpenAI")
    @patch("app.core.services.ai_service.settings")
    async def test_returns_none_on_rate_limit(self, mock_settings, mock_openai_cls):
        mock_settings.OPENAI_API_KEY = MagicMock(get_secret_value=lambda: "test-key")
        mock_settings.OPENAI_EMBEDDING_MODEL = "text-embedding-3-small"

        mock_client = AsyncMock()
        mock_client.embeddings.create.side_effect = make_rate_limit_error()
        mock_openai_cls.return_value = mock_client

        result = await AIService.generate_embedding("test")
        assert result is None

    @pytest.mark.asyncio
    @patch("app.core.services.ai_service.AsyncOpenAI")
    @patch("app.core.services.ai_service.settings")
    async def test_returns_none_on_api_error(self, mock_settings, mock_openai_cls):
        mock_settings.OPENAI_API_KEY = MagicMock(get_secret_value=lambda: "test-key")
        mock_settings.OPENAI_EMBEDDING_MODEL = "text-embedding-3-small"

        mock_client = AsyncMock()
        mock_client.embeddings.create.side_effect = make_api_error()
        mock_openai_cls.return_value = mock_client

        result = await AIService.generate_embedding("test")
        assert result is None

    @pytest.mark.asyncio
    @patch("app.core.services.ai_service.AsyncOpenAI")
    @patch("app.core.services.ai_service.settings")
    async def test_cache_read_error_falls_through_to_api(self, mock_settings, mock_openai_cls):
        mock_settings.OPENAI_API_KEY = MagicMock(get_secret_value=lambda: "test-key")
        mock_settings.OPENAI_EMBEDDING_MODEL = "text-embedding-3-small"

        mock_cache = AsyncMock()
        mock_cache.get_embedding.side_effect = Exception("redis down")
        AIService._cache = mock_cache

        mock_client = AsyncMock()
        mock_client.embeddings.create.return_value = make_embedding_response([0.9])
        mock_openai_cls.return_value = mock_client

        result = await AIService.generate_embedding("test")
        assert result == [0.9]

    @pytest.mark.asyncio
    @patch("app.core.services.ai_service.AsyncOpenAI")
    @patch("app.core.services.ai_service.settings")
    async def test_cache_write_error_still_returns_embedding(self, mock_settings, mock_openai_cls):
        mock_settings.OPENAI_API_KEY = MagicMock(get_secret_value=lambda: "test-key")
        mock_settings.OPENAI_EMBEDDING_MODEL = "text-embedding-3-small"

        mock_cache = AsyncMock()
        mock_cache.get_embedding.return_value = None
        mock_cache.set_embedding.side_effect = Exception("redis write down")
        AIService._cache = mock_cache

        mock_client = AsyncMock()
        mock_client.embeddings.create.return_value = make_embedding_response([0.7])
        mock_openai_cls.return_value = mock_client

        result = await AIService.generate_embedding("test")
        assert result == [0.7]

    @pytest.mark.asyncio
    @patch("app.core.services.ai_service.AsyncOpenAI")
    @patch("app.core.services.ai_service.settings")
    async def test_returns_none_on_generic_exception(self, mock_settings, mock_openai_cls):
        mock_settings.OPENAI_API_KEY = MagicMock(get_secret_value=lambda: "test-key")
        mock_settings.OPENAI_EMBEDDING_MODEL = "text-embedding-3-small"

        mock_client = AsyncMock()
        mock_client.embeddings.create.side_effect = RuntimeError("unexpected")
        mock_openai_cls.return_value = mock_client

        result = await AIService.generate_embedding("test")
        assert result is None


class TestAnalyzeImage:
    @pytest.mark.asyncio
    @patch("app.core.services.ai_service.AsyncOpenAI")
    @patch("app.core.services.ai_service.settings")
    async def test_returns_parsed_json(self, mock_settings, mock_openai_cls):
        mock_settings.OPENAI_API_KEY = MagicMock(get_secret_value=lambda: "test-key")
        mock_settings.LLM_VISION_MODEL = "gpt-4o"
        mock_settings.DETAIL_IMAGE_QUALITY = "low"

        mock_client = AsyncMock()
        mock_client.chat.completions.create.return_value = make_chat_response(
            json.dumps({"items": [{"name": "Піца"}]})
        )
        mock_openai_cls.return_value = mock_client

        result = await AIService.analyze_image("prompt", b"img")
        assert result == {"items": [{"name": "Піца"}]}

    @pytest.mark.asyncio
    @patch("app.core.services.ai_service.AsyncOpenAI")
    @patch("app.core.services.ai_service.settings")
    async def test_returns_none_when_empty_content(self, mock_settings, mock_openai_cls):
        mock_settings.OPENAI_API_KEY = MagicMock(get_secret_value=lambda: "test-key")
        mock_settings.LLM_VISION_MODEL = "gpt-4o"
        mock_settings.DETAIL_IMAGE_QUALITY = "low"

        mock_client = AsyncMock()
        mock_client.chat.completions.create.return_value = make_chat_response("")
        mock_openai_cls.return_value = mock_client

        result = await AIService.analyze_image("prompt", b"img")
        assert result is None

    @pytest.mark.asyncio
    @patch("app.core.services.ai_service.AsyncOpenAI")
    @patch("app.core.services.ai_service.settings")
    async def test_returns_none_on_json_decode_error(self, mock_settings, mock_openai_cls):
        mock_settings.OPENAI_API_KEY = MagicMock(get_secret_value=lambda: "test-key")
        mock_settings.LLM_VISION_MODEL = "gpt-4o"
        mock_settings.DETAIL_IMAGE_QUALITY = "low"

        mock_client = AsyncMock()
        mock_client.chat.completions.create.return_value = make_chat_response("not json{{")
        mock_openai_cls.return_value = mock_client

        result = await AIService.analyze_image("prompt", b"img")
        assert result is None

    @pytest.mark.asyncio
    @patch("app.core.services.ai_service.AsyncOpenAI")
    @patch("app.core.services.ai_service.settings")
    async def test_returns_none_on_rate_limit(self, mock_settings, mock_openai_cls):
        mock_settings.OPENAI_API_KEY = MagicMock(get_secret_value=lambda: "test-key")
        mock_settings.LLM_VISION_MODEL = "gpt-4o"
        mock_settings.DETAIL_IMAGE_QUALITY = "low"

        mock_client = AsyncMock()
        mock_client.chat.completions.create.side_effect = make_rate_limit_error()
        mock_openai_cls.return_value = mock_client

        result = await AIService.analyze_image("prompt", b"img")
        assert result is None

    @pytest.mark.asyncio
    @patch("app.core.services.ai_service.AsyncOpenAI")
    @patch("app.core.services.ai_service.settings")
    async def test_returns_none_on_api_error(self, mock_settings, mock_openai_cls):
        mock_settings.OPENAI_API_KEY = MagicMock(get_secret_value=lambda: "test-key")
        mock_settings.LLM_VISION_MODEL = "gpt-4o"
        mock_settings.DETAIL_IMAGE_QUALITY = "low"

        mock_client = AsyncMock()
        mock_client.chat.completions.create.side_effect = make_api_error()
        mock_openai_cls.return_value = mock_client

        result = await AIService.analyze_image("prompt", b"img")
        assert result is None

    @pytest.mark.asyncio
    @patch("app.core.services.ai_service.AsyncOpenAI")
    @patch("app.core.services.ai_service.settings")
    async def test_returns_none_on_generic_exception(self, mock_settings, mock_openai_cls):
        mock_settings.OPENAI_API_KEY = MagicMock(get_secret_value=lambda: "test-key")
        mock_settings.LLM_VISION_MODEL = "gpt-4o"
        mock_settings.DETAIL_IMAGE_QUALITY = "low"

        mock_client = AsyncMock()
        mock_client.chat.completions.create.side_effect = RuntimeError("unexpected")
        mock_openai_cls.return_value = mock_client

        result = await AIService.analyze_image("prompt", b"img")
        assert result is None

    @pytest.mark.asyncio
    @patch("app.core.services.ai_service.AsyncOpenAI")
    @patch("app.core.services.ai_service.settings")
    async def test_quality_override(self, mock_settings, mock_openai_cls):
        mock_settings.OPENAI_API_KEY = MagicMock(get_secret_value=lambda: "test-key")
        mock_settings.LLM_VISION_MODEL = "gpt-4o"
        mock_settings.DETAIL_IMAGE_QUALITY = "low"

        mock_client = AsyncMock()
        mock_client.chat.completions.create.return_value = make_chat_response(
            json.dumps({"items": []})
        )
        mock_openai_cls.return_value = mock_client

        await AIService.analyze_image("prompt", b"img", quality="high")

        call_kwargs = mock_client.chat.completions.create.call_args
        messages = call_kwargs.kwargs["messages"]
        image_url_block = messages[0]["content"][1]
        assert image_url_block["image_url"]["detail"] == "high"


class TestTranscribeVoice:
    @pytest.mark.asyncio
    @patch("app.core.services.ai_service.AsyncOpenAI")
    @patch("app.core.services.ai_service.settings")
    async def test_returns_transcription(self, mock_settings, mock_openai_cls):
        mock_settings.OPENAI_API_KEY = MagicMock(get_secret_value=lambda: "test-key")
        mock_settings.LLM_VOICE_MODEL = "whisper-1"

        mock_transcription = MagicMock()
        mock_transcription.text = "двісті грам курки"

        mock_client = AsyncMock()
        mock_client.audio.transcriptions.create.return_value = mock_transcription
        mock_openai_cls.return_value = mock_client

        result = await AIService.transcribe_voice(b"audio", "uk")
        assert result == "двісті грам курки"

    @pytest.mark.asyncio
    @patch("app.core.services.ai_service.AsyncOpenAI")
    @patch("app.core.services.ai_service.settings")
    async def test_returns_none_on_rate_limit(self, mock_settings, mock_openai_cls):
        mock_settings.OPENAI_API_KEY = MagicMock(get_secret_value=lambda: "test-key")
        mock_settings.LLM_VOICE_MODEL = "whisper-1"

        mock_client = AsyncMock()
        mock_client.audio.transcriptions.create.side_effect = make_rate_limit_error()
        mock_openai_cls.return_value = mock_client

        result = await AIService.transcribe_voice(b"audio", "uk")
        assert result is None

    @pytest.mark.asyncio
    @patch("app.core.services.ai_service.AsyncOpenAI")
    @patch("app.core.services.ai_service.settings")
    async def test_returns_none_on_api_error(self, mock_settings, mock_openai_cls):
        mock_settings.OPENAI_API_KEY = MagicMock(get_secret_value=lambda: "test-key")
        mock_settings.LLM_VOICE_MODEL = "whisper-1"

        mock_client = AsyncMock()
        mock_client.audio.transcriptions.create.side_effect = make_api_error()
        mock_openai_cls.return_value = mock_client

        result = await AIService.transcribe_voice(b"audio", "uk")
        assert result is None

    @pytest.mark.asyncio
    @patch("app.core.services.ai_service.AsyncOpenAI")
    @patch("app.core.services.ai_service.settings")
    async def test_returns_none_on_generic_exception(self, mock_settings, mock_openai_cls):
        mock_settings.OPENAI_API_KEY = MagicMock(get_secret_value=lambda: "test-key")
        mock_settings.LLM_VOICE_MODEL = "whisper-1"

        mock_client = AsyncMock()
        mock_client.audio.transcriptions.create.side_effect = RuntimeError("unexpected")
        mock_openai_cls.return_value = mock_client

        result = await AIService.transcribe_voice(b"audio", "uk")
        assert result is None


class TestGenerateMentorAdvice:
    @pytest.mark.asyncio
    @patch("app.core.services.ai_service.AsyncOpenAI")
    @patch("app.core.services.ai_service.settings")
    async def test_returns_parsed_json(self, mock_settings, mock_openai_cls):
        mock_settings.OPENAI_API_KEY = MagicMock(get_secret_value=lambda: "test-key")
        mock_settings.LLM_TEXT_MODEL = "gpt-4o"

        mock_client = AsyncMock()
        mock_client.chat.completions.create.return_value = make_chat_response(
            json.dumps({"verdict": "Добре", "cold_truth": "...", "next_step": "..."})
        )
        mock_openai_cls.return_value = mock_client

        result = await AIService.generate_mentor_advice("sys_prompt", '{"data": 1}')
        assert result is not None
        assert result["verdict"] == "Добре"

    @pytest.mark.asyncio
    @patch("app.core.services.ai_service.AsyncOpenAI")
    @patch("app.core.services.ai_service.settings")
    async def test_returns_none_when_empty_content(self, mock_settings, mock_openai_cls):
        mock_settings.OPENAI_API_KEY = MagicMock(get_secret_value=lambda: "test-key")
        mock_settings.LLM_TEXT_MODEL = "gpt-4o"

        mock_client = AsyncMock()
        mock_client.chat.completions.create.return_value = make_chat_response("")
        mock_openai_cls.return_value = mock_client

        result = await AIService.generate_mentor_advice("sys", "{}")
        assert result is None

    @pytest.mark.asyncio
    @patch("app.core.services.ai_service.AsyncOpenAI")
    @patch("app.core.services.ai_service.settings")
    async def test_returns_none_on_json_decode_error(self, mock_settings, mock_openai_cls):
        mock_settings.OPENAI_API_KEY = MagicMock(get_secret_value=lambda: "test-key")
        mock_settings.LLM_TEXT_MODEL = "gpt-4o"

        mock_client = AsyncMock()
        mock_client.chat.completions.create.return_value = make_chat_response("bad{{json")
        mock_openai_cls.return_value = mock_client

        result = await AIService.generate_mentor_advice("sys", "{}")
        assert result is None

    @pytest.mark.asyncio
    @patch("app.core.services.ai_service.AsyncOpenAI")
    @patch("app.core.services.ai_service.settings")
    async def test_returns_none_on_rate_limit(self, mock_settings, mock_openai_cls):
        mock_settings.OPENAI_API_KEY = MagicMock(get_secret_value=lambda: "test-key")
        mock_settings.LLM_TEXT_MODEL = "gpt-4o"

        mock_client = AsyncMock()
        mock_client.chat.completions.create.side_effect = make_rate_limit_error()
        mock_openai_cls.return_value = mock_client

        result = await AIService.generate_mentor_advice("sys", "{}")
        assert result is None

    @pytest.mark.asyncio
    @patch("app.core.services.ai_service.AsyncOpenAI")
    @patch("app.core.services.ai_service.settings")
    async def test_returns_none_on_api_error(self, mock_settings, mock_openai_cls):
        mock_settings.OPENAI_API_KEY = MagicMock(get_secret_value=lambda: "test-key")
        mock_settings.LLM_TEXT_MODEL = "gpt-4o"

        mock_client = AsyncMock()
        mock_client.chat.completions.create.side_effect = make_api_error()
        mock_openai_cls.return_value = mock_client

        result = await AIService.generate_mentor_advice("sys", "{}")
        assert result is None

    @pytest.mark.asyncio
    @patch("app.core.services.ai_service.AsyncOpenAI")
    @patch("app.core.services.ai_service.settings")
    async def test_returns_none_on_generic_exception(self, mock_settings, mock_openai_cls):
        mock_settings.OPENAI_API_KEY = MagicMock(get_secret_value=lambda: "test-key")
        mock_settings.LLM_TEXT_MODEL = "gpt-4o"

        mock_client = AsyncMock()
        mock_client.chat.completions.create.side_effect = RuntimeError("unexpected")
        mock_openai_cls.return_value = mock_client

        result = await AIService.generate_mentor_advice("sys", "{}")
        assert result is None
