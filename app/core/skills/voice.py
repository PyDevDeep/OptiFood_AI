import io
from openai import AsyncOpenAI
from app.config import settings

async def transcribe_voice(voice_bytes: bytes) -> str | None:
    """
    Скіл: Використовує OpenAI Whisper для перетворення голосового повідомлення в текст.
    """
    if not settings.OPENAI_API_KEY:
        print("Відсутній OPENAI_API_KEY")
        return None
        
    client = AsyncOpenAI(api_key=settings.OPENAI_API_KEY.get_secret_value())
    
    # OpenAI API вимагає, щоб об'єкт файлу мав атрибут 'name' із розширенням
    audio_file = io.BytesIO(voice_bytes)
    audio_file.name = "voice.ogg"
    
    try:
        transcription = await client.audio.transcriptions.create(
            model="whisper-1",
            file=audio_file,
            language="uk" # Підказуємо моделі очікувану мову для кращої точності
        )
        return transcription.text
        
    except Exception as e:
        print(f"Помилка OpenAI Whisper: {e}")
        return None