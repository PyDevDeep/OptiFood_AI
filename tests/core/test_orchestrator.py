from unittest.mock import AsyncMock

import pytest

from app.core.orchestrator.food_orchestrator import FoodOrchestrator
from app.schemas.food import FoodItemDTO, OrchestratorResult


def make_item(name: str = "Курка") -> FoodItemDTO:
    return FoodItemDTO(name=name, brand=None, source="openai_text", amount=100.0)


class TestFoodOrchestrator:
    @pytest.mark.asyncio
    async def test_process_text_log_returns_orchestrator_result(self):
        text_pipeline = AsyncMock()
        image_pipeline = AsyncMock()
        text_pipeline.execute.return_value = [make_item("Гречка")]

        orchestrator = FoodOrchestrator(text_pipeline, image_pipeline)
        result = await orchestrator.process_text_log("200г гречки", "uk")

        assert isinstance(result, OrchestratorResult)
        assert len(result.items) == 1
        assert result.items[0].name == "Гречка"
        text_pipeline.execute.assert_called_once_with("200г гречки", "uk")

    @pytest.mark.asyncio
    async def test_process_text_log_empty_result(self):
        text_pipeline = AsyncMock()
        image_pipeline = AsyncMock()
        text_pipeline.execute.return_value = []

        orchestrator = FoodOrchestrator(text_pipeline, image_pipeline)
        result = await orchestrator.process_text_log("щось", "uk")

        assert isinstance(result, OrchestratorResult)
        assert result.items == []

    @pytest.mark.asyncio
    async def test_process_image_log_delegates_to_pipeline(self):
        text_pipeline = AsyncMock()
        image_pipeline = AsyncMock()
        expected = OrchestratorResult(items=[make_item("Піца")])
        image_pipeline.execute.return_value = expected

        orchestrator = FoodOrchestrator(text_pipeline, image_pipeline)
        result = await orchestrator.process_image_log(b"fake_bytes", "uk")

        assert result is expected
        image_pipeline.execute.assert_called_once_with(b"fake_bytes", "uk")
