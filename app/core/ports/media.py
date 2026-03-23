from abc import ABC, abstractmethod


class IMediaStorage(ABC):
    """
    Абстрактний порт для операцій з медіафайлами.

    Визначає контракт зберігання, читання та видалення файлів.
    Поточна реалізація — LocalMediaStorage (Shared Docker Volume).
    Майбутня реалізація — S3MediaStorage (aioboto3/AWS S3) —
    підключається без зміни жодного рядка в core/ або bot/handlers/.

    Розміщення в core/ports/ гарантує:
      - Application та Presentation шари залежать від абстракції, не від aiofiles/os.
      - Реалізацію можна підмінити моком у тестах без файлової системи.
    """

    @abstractmethod
    async def save_file(self, file_bytes: bytes, extension: str) -> str:
        """Зберігає байти у сховище. Повертає унікальний ідентифікатор/шлях."""
        ...

    @abstractmethod
    async def get_file_bytes(self, file_path: str) -> bytes:
        """Читає файл за шляхом/ідентифікатором."""
        ...

    @abstractmethod
    def delete_file(self, file_path: str) -> None:
        """Видаляє файл. Синхронний — cleanup-операція після обробки."""
        ...