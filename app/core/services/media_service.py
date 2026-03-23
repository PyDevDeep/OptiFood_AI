from app.core.ports.media import IMediaStorage


class MediaService:
    """
    Тонкий фасад над IMediaStorage.

    SINGLETON REMOVED: клас більше не використовує ClassVar/_storage глобальний стан.
    Замість цього — звичайний інстанс з ін'єкцією через конструктор.

    API-процес: екземпляр створюється у lifespan та передається через
    dp.workflow_data["media_service"]. Хендлери отримують його як параметр.

    Worker-процес: екземпляр створюється у WORKER_STARTUP та зберігається
    в модульній змінній _media_service (аналогічно _orchestrator).

    Паралельне тестування: кожен тест створює власний MediaService(MockStorage())
    без глобального стану — ізоляція повна.

    Не містить жодної інфраструктурної логіки — лише делегування до IMediaStorage.
    """

    def __init__(self, storage: IMediaStorage) -> None:
        self._storage = storage

    async def save_file(self, file_bytes: bytes, extension: str) -> str:
        return await self._storage.save_file(file_bytes, extension)

    async def get_file_bytes(self, file_path: str) -> bytes:
        return await self._storage.get_file_bytes(file_path)

    def delete_file(self, file_path: str) -> None:
        self._storage.delete_file(file_path)