import json
from typing import Optional

from app.core.constants import NUTRITION_MENTOR_PROMPT
from app.core.services.ai_service import AIService


async def get_mentor_verdict(stats_payload: dict, locale: str) -> Optional[dict]:
    """
    Скіл AI-ментора. Чиста доменна логіка: приймає сирі дані, повертає інсайт.
    """
    if not stats_payload or not stats_payload.get("has_meals"):
        return None

    # Формуємо контекст для LLM
    payload = {
        "target": {"calories": stats_payload.get("goal")},
        "current": {
            "calories": stats_payload.get("total_cal"),
            "protein": stats_payload.get("total_prot"),
            "fat": stats_payload.get("total_fat"),
            "carbs": stats_payload.get("total_carb"),
        },
        "metrics": {
            "alcohol": stats_payload.get("total_alcohol"),
            "fiber": stats_payload.get("total_fiber"),
            "net_carb": stats_payload.get("net_carb"),
        },
    }

    formatted_prompt = NUTRITION_MENTOR_PROMPT.format(user_language=locale)

    # Делегуємо мережевий виклик фасаду
    advice = await AIService.generate_mentor_advice(
        system_prompt=formatted_prompt, user_data_json=json.dumps(payload)
    )

    if not advice or not advice.get("verdict"):
        return None

    return advice
