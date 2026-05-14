import logging
import os
import tempfile
import uuid
from pathlib import Path

import aiofiles

from app.core.ports.media import IMediaStorage

logger = logging.getLogger(__name__)

# Shared directory between api and worker processes via Docker volume /tmp/optifood_media.
# Switching to S3 only requires replacing this class and its binding in the composition root.
_MEDIA_DIR = Path(tempfile.gettempdir()) / "optifood_media"
_MEDIA_DIR.mkdir(parents=True, exist_ok=True)


class LocalMediaStorage(IMediaStorage):
    """
    Local filesystem implementation of IMediaStorage using aiofiles.

    Files are written to a shared Docker volume so the api and worker processes
    can exchange them. To migrate to S3, implement S3MediaStorage(IMediaStorage)
    and update the composition root binding — no core or handler code changes.
    """

    async def save_file(self, file_bytes: bytes, extension: str) -> str:
        """Save bytes to a uniquely named file and return its absolute path."""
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
        """Read and return the raw bytes of a file at the given path."""
        try:
            async with aiofiles.open(file_path, "rb") as f:
                return await f.read()
        except Exception as e:
            logger.error(f"Failed to read media {file_path}: {e}")
            raise

    def delete_file(self, file_path: str) -> None:
        """Delete a media file after processing."""
        try:
            if os.path.exists(file_path):
                os.remove(file_path)
        except Exception as e:
            logger.error(f"Failed to delete media {file_path}: {e}")
