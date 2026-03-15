import sentry_sdk
from taskiq import TaskiqMessage, TaskiqMiddleware, TaskiqResult
from taskiq_redis import ListQueueBroker, RedisAsyncResultBackend

from app.config import settings

# 1. Ініціалізація Sentry на рівні процесу воркера
if settings.SENTRY_DSN:
    sentry_sdk.init(
        dsn=settings.SENTRY_DSN,
        environment=settings.ENVIRONMENT,
        traces_sample_rate=1.0,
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
