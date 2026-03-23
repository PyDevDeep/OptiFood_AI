import logging
import os
import uuid
from pathlib import Path

import aiofiles

from app.core.ports.media import IMediaStorage

logger = logging.getLogger(__name__)

# Спільна папка між api та worker (Shared Docker Volume /tmp/optifood_media).
# При переході на S3 цей рядок зникає разом із класом — core не змінюється.
_MEDIA_DIR = Path("/tmp/optifood_media")
_MEDIA_DIR.mkdir(parents=True, exist_ok=True)


class LocalMediaStorage(IMediaStorage):
    """
    Конкретна реалізація IMediaStorage на базі локальної файлової системи.

    Використовує aiofiles для неблокуючого I/O та Shared Docker Volume
    для передачі файлів між api-процесом та worker-процесом.

    Для заміни на AWS S3:
      1. Створити S3MediaStorage(IMediaStorage) в цьому ж пакеті.
      2. Змінити прив'язку в Composition Root (main.py та worker/tasks.py).
      3. Жоден файл у core/ або bot/handlers/ не змінюється.
    """

    async def save_file(self, file_bytes: bytes, extension: str) -> str:
        """Зберігає файл і повертає абсолютний шлях."""
        file_name = f"{uuid.uuid4().hex}.{extension}"
        file_path = _MEDIA_DIR / file_name

        try:
            async with aiofiles.open(file_path, "wb") as f:
                await f.write(file_bytes)
            return str(file_path)
        except Exception as e:
            logger.error(f"Failed to save media: {e}")
            raise

    async def get_file_bytes(self, file_path: str) -> bytes:
        """Читає байти файлу за шляхом."""
        try:
            async with aiofiles.open(file_path, "rb") as f:
                return await f.read()
        except Exception as e:
            logger.error(f"Failed to read media {file_path}: {e}")
            raise

    def delete_file(self, file_path: str) -> None:
        """Видаляє файл після обробки (cleanup)."""
        try:
            if os.path.exists(file_path):
                os.remove(file_path)
        except Exception as e:
            logger.error(f"Failed to delete media {file_path}: {e}")