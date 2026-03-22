import logging
import os
from logging.handlers import RotatingFileHandler

import sentry_sdk
from taskiq import TaskiqMessage, TaskiqMiddleware, TaskiqResult
from taskiq_redis import ListQueueBroker, RedisAsyncResultBackend

from app.config import settings

# --- КОНФІГУРАЦІЯ ЛОГУВАННЯ ВОРКЕРА ---
log_dir = "/app/logs"
if not os.path.exists(log_dir):
    os.makedirs(log_dir, exist_ok=True)


def setup_worker_logging():
    log_level = getattr(logging, settings.LOG_LEVEL.upper(), logging.INFO)

    root_logger = logging.getLogger()
    root_logger.setLevel(log_level)

    # Очищаємо старі хендлери, щоб уникнути дублювання при рестартах
    root_logger.handlers.clear()

    log_formatter = logging.Formatter(
        "%(asctime)s - %(name)s - %(levelname)s - %(message)s"
    )

    # 1. Файловий логгер (Rotating)
    file_handler = RotatingFileHandler(
        f"{log_dir}/worker.log",
        maxBytes=5 * 1024 * 1024,
        backupCount=3,
        encoding="utf-8",
    )
    file_handler.setFormatter(log_formatter)

    # 2. Консольний логгер
    console_handler = logging.StreamHandler()
    console_handler.setFormatter(log_formatter)

    root_logger.addHandler(file_handler)
    root_logger.addHandler(console_handler)

    # 3. ФІКС: ПРИГЛУШЕННЯ ШУМУ (Критично для воркера)
    # Прибирає "urllib3.connectionpool - DEBUG" (спам від Sentry та OpenAI)
    logging.getLogger("urllib3").setLevel(logging.WARNING)

    # Прибирає логування кожного HTTP-запиту (де видно хеші зображень та OpenAI payloads)
    logging.getLogger("httpcore").setLevel(logging.INFO)
    logging.getLogger("httpx").setLevel(logging.INFO)
    logging.getLogger("openai").setLevel(logging.INFO)

    # Прибирає внутрішні логі aiogram, якщо воркер їх зачіпає
    logging.getLogger("aiogram").setLevel(logging.INFO)

    # Прибирає технічний спам від Sentry
    logging.getLogger("sentry_sdk").setLevel(logging.WARNING)


# Викликаємо налаштування
setup_worker_logging()
logger = logging.getLogger(__name__)
# -----------------------------------------------


def before_send(event, hint):
    if "exc_info" in hint:
        exc_type, exc_value, tb = hint["exc_info"]
        # Можна додати імпорт HTTPException або просто перевіряти атрибут status_code
        if hasattr(exc_value, "status_code") and exc_value.status_code == 404:
            return None
    return event


# 1. Ініціалізація Sentry на рівні процесу воркера
if settings.SENTRY_DSN:
    sentry_sdk.init(
        dsn=settings.SENTRY_DSN,
        environment=settings.ENVIRONMENT,
        traces_sample_rate=1.0,
        before_send=before_send,
    )


# 2. Middleware для перехоплення помилок, які TaskIQ "ховає" під капотом
class SentryMiddleware(TaskiqMiddleware):
    def on_error(
        self,
        message: TaskiqMessage,
        result: TaskiqResult,
        exception: BaseException,
    ) -> None:
        """Спрацьовує, коли таска падає з системною або доменною помилкою."""
        if settings.SENTRY_DSN:
            with sentry_sdk.push_scope() as scope:
                scope.set_tag("task_id", message.task_id)
                scope.set_tag("task_name", message.task_name)
                # Відправляємо помилку в дашборд Sentry
                sentry_sdk.capture_exception(exception)


redis_url = f"redis://{settings.REDIS_HOST}:{settings.REDIS_PORT}/0"

result_backend = RedisAsyncResultBackend(redis_url=redis_url)
broker = ListQueueBroker(url=redis_url).with_result_backend(result_backend)

# 3. Реєструємо middleware у брокері
broker.add_middlewares(SentryMiddleware())
