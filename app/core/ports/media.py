from abc import ABC, abstractmethod


class IMediaStorage(ABC):
    """
    Abstract port for media file operations.

    Current implementation: LocalMediaStorage (shared Docker volume).
    Future implementation: S3MediaStorage — swap in the composition root with no
    changes to core/ or bot/handlers/.
    """

    @abstractmethod
    async def save_file(self, file_bytes: bytes, extension: str) -> str:
        """Persist bytes to storage and return the unique file path."""
        ...

    @abstractmethod
    async def get_file_bytes(self, file_path: str) -> bytes:
        """Read and return the raw bytes for the given file path."""
        ...

    @abstractmethod
    def delete_file(self, file_path: str) -> None:
        """Delete a file after processing (synchronous cleanup)."""
        ...
