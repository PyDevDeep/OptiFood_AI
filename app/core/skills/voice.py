from typing import Optional

from app.core.services.ai_service import AIService


async def transcribe_voice(voice_bytes: bytes, user_language: str) -> Optional[str]:
    """Транскрибація голосу через єдиний AIService."""
    return await AIService.transcribe_voice(
        voice_bytes=voice_bytes, language=user_language
    )
