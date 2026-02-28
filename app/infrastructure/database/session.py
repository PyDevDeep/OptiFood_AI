from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession
from app.config import settings

# Створюємо асинхронний двигун (engine)
engine = create_async_engine(
    settings.database_url,
    echo=False,  # Зміни на True, якщо захочеш бачити згенеровані SQL-запити в консолі
    pool_pre_ping=True
)

# Створюємо фабрику сесій, яка буде генерувати об'єкти AsyncSession
AsyncSessionLocal = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autoflush=False
)