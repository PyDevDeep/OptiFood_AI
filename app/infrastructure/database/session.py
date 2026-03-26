from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.config import settings

engine = create_async_engine(
    settings.database_url,
    echo=False,
    pool_pre_ping=True,
    # ФІКС: явні параметри пулу замість дефолтних (pool_size=5 без overflow).
    # Значення керуються через .env — різні для api та worker процесів.
    # pool_recycle запобігає накопиченню "мертвих" з'єднань, які Postgres
    # або PgBouncer скидають після idle timeout (зазвичай 10–30 хв).
    pool_size=settings.DB_POOL_SIZE,
    max_overflow=settings.DB_MAX_OVERFLOW,
    pool_recycle=settings.DB_POOL_RECYCLE,
    connect_args={"statement_cache_size": 0},
)

AsyncSessionLocal = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autoflush=False,
)
