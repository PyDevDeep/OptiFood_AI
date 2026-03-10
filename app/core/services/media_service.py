import logging
import os
import uuid
from pathlib import Path

import aiofiles

logger = logging.getLogger(__name__)

# Спільна папка для API та Воркера
MEDIA_DIR = Path("/tmp/optifood_media")
MEDIA_DIR.mkdir(parents=True, exist_ok=True)


class MediaService:
    """
    Абстракція для роботи з файлами.
    Зараз використовує локальну файлову систему (Shared Volume).
    У майбутньому сюди легко інтегрувати aioboto3 для AWS S3.
    """

    @staticmethod
    async def save_file(file_bytes: bytes, extension: str) -> str:
        """Зберігає файл і повертає унікальний шлях до нього."""
        file_name = f"{uuid.uuid4().hex}.{extension}"
        file_path = MEDIA_DIR / file_name

        try:
            # Асинхронний запис на диск (щоб не блокувати Event Loop)
            async with aiofiles.open(file_path, "wb") as f:
                await f.write(file_bytes)
            return str(file_path)
        except Exception as e:
            logger.error(f"Failed to save media: {e}")
            raise

    @staticmethod
    async def get_file_bytes(file_path: str) -> bytes:
        """Читає файл. Використовується воркером."""
        try:
            async with aiofiles.open(file_path, "rb") as f:
                return await f.read()
        except Exception as e:
            logger.error(f"Failed to read media {file_path}: {e}")
            raise

    @staticmethod
    def delete_file(file_path: str) -> None:
        """Прибирає за собою після обробки."""
        try:
            if os.path.exists(file_path):
                os.remove(file_path)
        except Exception as e:
            logger.error(f"Failed to delete media {file_path}: {e}")
