from unittest.mock import AsyncMock, patch

import pytest

from app.core.skills.mentor import get_mentor_verdict
from app.core.skills.ocr import analyze_food_image
from app.core.skills.voice import transcribe_voice
from app.schemas.food import FoodItemDTO


def make_vision_item(**kwargs) -> dict:
    base = {
        "name": "Курка",
        "amount": 150.0,
        "unit": "г",
        "calories_per_100g": 165.0,
        "protein_per_100g": 31.0,
        "fat_per_100g": 3.6,
        "carbs_per_100g": 0.0,
    }
    base.update(kwargs)
    return base


class TestTranscribeVoice:
    @pytest.mark.asyncio
    @patch("app.core.skills.voice.AIService.transcribe_voice", new_callable=AsyncMock)
    async def test_returns_transcription(self, mock_transcribe):
        mock_transcribe.return_value = "двісті грам курки"
        result = await transcribe_voice(b"audio_data", "uk")
        assert result == "двісті грам курки"
        mock_transcribe.assert_called_once_with(voice_bytes=b"audio_data", language="uk")

    @pytest.mark.asyncio
    @patch("app.core.skills.voice.AIService.transcribe_voice", new_callable=AsyncMock)
    async def test_returns_none_when_ai_fails(self, mock_transcribe):
        mock_transcribe.return_value = None
        result = await transcribe_voice(b"bad_audio", "uk")
        assert result is None


class TestAnalyzeFoodImage:
    @pytest.mark.asyncio
    @patch("app.core.skills.ocr.AIService.analyze_image", new_callable=AsyncMock)
    async def test_returns_valid_items(self, mock_analyze):
        mock_analyze.return_value = {"items": [make_vision_item()]}
        result = await analyze_food_image(b"img_bytes", user_language="uk")
        assert result is not None
        assert len(result) == 1
        assert result[0].name == "Курка"
        assert result[0].source == "openai_vision"

    @pytest.mark.asyncio
    @patch("app.core.skills.ocr.AIService.analyze_image", new_callable=AsyncMock)
    async def test_returns_none_when_no_items(self, mock_analyze):
        mock_analyze.return_value = {"items": []}
        result = await analyze_food_image(b"img_bytes", user_language="uk")
        assert result is None

    @pytest.mark.asyncio
    @patch("app.core.skills.ocr.AIService.analyze_image", new_callable=AsyncMock)
    async def test_returns_none_when_ai_returns_none(self, mock_analyze):
        mock_analyze.return_value = None
        result = await analyze_food_image(b"img_bytes", user_language="uk")
        assert result is None

    @pytest.mark.asyncio
    @patch("app.core.skills.ocr.AIService.analyze_image", new_callable=AsyncMock)
    async def test_discards_item_exceeding_macro_limits(self, mock_analyze):
        mock_analyze.return_value = {
            "items": [
                make_vision_item(protein_per_100g=80.0, fat_per_100g=50.0, carbs_per_100g=40.0)
            ]
        }
        result = await analyze_food_image(b"img_bytes", user_language="uk")
        assert result is None

    @pytest.mark.asyncio
    @patch("app.core.skills.ocr.AIService.analyze_image", new_callable=AsyncMock)
    async def test_discards_item_with_validation_error(self, mock_analyze):
        mock_analyze.return_value = {
            "items": [{"name": "Невалідний", "amount": -10.0, "unit": "г"}]
        }
        result = await analyze_food_image(b"img_bytes", user_language="uk")
        assert result is None

    @pytest.mark.asyncio
    @patch("app.core.skills.ocr.AIService.analyze_image", new_callable=AsyncMock)
    async def test_gibberish_name_filtered_with_vowels(self, mock_analyze):
        mock_analyze.return_value = {"items": [make_vision_item(name="xzxzxzx")]}
        result = await analyze_food_image(b"img_bytes", user_language="uk", vowels="аеіоуюяєї")
        assert result is None


class TestGetMentorVerdict:
    @pytest.mark.asyncio
    async def test_returns_none_when_no_meals(self):
        result = await get_mentor_verdict({"has_meals": False, "total_cal": 0}, "uk")
        assert result is None

    @pytest.mark.asyncio
    async def test_returns_none_for_empty_payload(self):
        result = await get_mentor_verdict({}, "uk")
        assert result is None

    @pytest.mark.asyncio
    @patch("app.core.skills.mentor.AIService.generate_mentor_advice", new_callable=AsyncMock)
    async def test_returns_advice_when_has_meals(self, mock_advice):
        mock_advice.return_value = {
            "verdict": "Непогано",
            "cold_truth": "Ти з'їв забагато жирів",
            "next_step": "Більше білка",
        }
        payload = {
            "has_meals": True,
            "goal": 2000,
            "total_cal": 1800,
            "total_prot": 80,
            "total_fat": 70,
            "total_carb": 200,
            "total_alcohol": 0,
            "total_fiber": 15,
            "net_carb": 185,
        }
        result = await get_mentor_verdict(payload, "uk")
        assert result is not None
        assert result["verdict"] == "Непогано"

    @pytest.mark.asyncio
    @patch("app.core.skills.mentor.AIService.generate_mentor_advice", new_callable=AsyncMock)
    async def test_returns_none_when_advice_empty(self, mock_advice):
        mock_advice.return_value = {}
        payload = {"has_meals": True, "goal": 2000, "total_cal": 1000}
        result = await get_mentor_verdict(payload, "uk")
        assert result is None

    @pytest.mark.asyncio
    @patch("app.core.skills.mentor.AIService.generate_mentor_advice", new_callable=AsyncMock)
    async def test_returns_none_when_advice_is_none(self, mock_advice):
        mock_advice.return_value = None
        payload = {"has_meals": True, "goal": 2000, "total_cal": 1000}
        result = await get_mentor_verdict(payload, "uk")
        assert result is None
