from app.core.ports.media import IMediaStorage


class MediaService:
    """
    Thin facade over IMediaStorage.

    Instance is created in the api lifespan (passed via dp.workflow_data) and in
    WORKER_STARTUP (stored in module-level _media_service). No global class state —
    each test can construct MediaService(MockStorage()) in full isolation.
    """

    def __init__(self, storage: IMediaStorage) -> None:
        self._storage = storage

    async def save_file(self, file_bytes: bytes, extension: str) -> str:
        return await self._storage.save_file(file_bytes, extension)

    async def get_file_bytes(self, file_path: str) -> bytes:
        return await self._storage.get_file_bytes(file_path)

    def delete_file(self, file_path: str) -> None:
        self._storage.delete_file(file_path)
