from celery import Celery

from app.config import settings

# Формуємо URL для Redis брокера з налаштувань
redis_url = f"redis://{settings.REDIS_HOST}:{settings.REDIS_PORT}/0"

# Ініціалізація Celery додатку
celery_app = Celery(
    "optifood_worker",
    broker=redis_url,
    backend=redis_url,  # Використовуємо Redis і для збереження результатів (task.result)
    include=["app.worker.tasks"],  # Вказуємо, де шукати @shared_task
)

# Базові налаштування
celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
    task_track_started=True,
    task_time_limit=120,  # Жорсткий ліміт на виконання (щоб AI-запити не висіли вічно)
)
