import logging
from typing import Any

import sentry_sdk
from sentry_sdk.types import Event, Hint
from taskiq import (  # type: ignore[import-untyped]
    TaskiqMessage,
    TaskiqMiddleware,
    TaskiqResult,
)
from taskiq_redis import (  # type: ignore[import-untyped]
    ListQueueBroker,
    RedisAsyncResultBackend,
)

from app.config import settings
from app.core.logger import configure_logging

configure_logging(process_type="worker")
logger = logging.getLogger(__name__)


def before_send(event: Event, hint: Hint) -> Event | None:
    if "exc_info" in hint:
        _, exc_value, _ = hint["exc_info"]
        # Check for HTTP 404 errors without importing HTTPException directly
        if hasattr(exc_value, "status_code") and exc_value.status_code == 404:
            return None
    return event


# 1. Initialize Sentry at the worker process level
if settings.SENTRY_DSN:
    sentry_sdk.init(
        dsn=settings.SENTRY_DSN,
        environment=settings.ENVIRONMENT,
        traces_sample_rate=1.0,
        before_send=before_send,
    )


# 2. Middleware to capture errors that TaskIQ silently swallows
class SentryMiddleware(TaskiqMiddleware):
    def on_error(
        self,
        message: TaskiqMessage,
        result: TaskiqResult[Any],
        exception: BaseException,
    ) -> None:
        """Triggered when a task fails with a system or domain error."""
        if settings.SENTRY_DSN:
            with sentry_sdk.push_scope() as scope:
                scope.set_tag("task_id", message.task_id)
                scope.set_tag("task_name", message.task_name)
                sentry_sdk.capture_exception(exception)


redis_url = f"redis://{settings.REDIS_HOST}:{settings.REDIS_PORT}/0"

result_backend: RedisAsyncResultBackend[Any] = RedisAsyncResultBackend(
    redis_url=redis_url
)
broker = ListQueueBroker(url=redis_url, queue_name="optiAItask").with_result_backend(
    result_backend
)

# 3. Register middleware with the broker
broker.add_middlewares(SentryMiddleware())
