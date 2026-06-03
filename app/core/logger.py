import logging
import os
from logging.handlers import RotatingFileHandler

from app.config import settings


def configure_logging(process_type: str = "api"):
    """Configure root logger for the given process type ('api' or 'worker')."""
    log_dir = "/app/logs"

    # Creates the directory only if absent; does not fix Docker permission issues.
    os.makedirs(log_dir, exist_ok=True)

    log_filename = f"{log_dir}/optifood.log" if process_type == "api" else f"{log_dir}/worker.log"
    log_level = getattr(logging, settings.LOG_LEVEL.upper(), logging.INFO)

    log_formatter = logging.Formatter("%(asctime)s - %(name)s - %(levelname)s - %(message)s")

    file_handler = RotatingFileHandler(
        log_filename,
        maxBytes=5 * 1024 * 1024,
        backupCount=3,
        encoding="utf-8",
    )
    file_handler.setFormatter(log_formatter)

    console_handler = logging.StreamHandler()
    console_handler.setFormatter(log_formatter)

    root_logger = logging.getLogger()
    root_logger.setLevel(log_level)
    root_logger.handlers.clear()
    root_logger.addHandler(file_handler)
    root_logger.addHandler(console_handler)

    # Force-intercept internal framework loggers
    loggers_to_intercept = []
    if process_type == "api":
        loggers_to_intercept = ["uvicorn", "uvicorn.error", "uvicorn.access", "fastapi"]
    elif process_type == "worker":
        loggers_to_intercept = ["taskiq"]

    for logger_name in loggers_to_intercept:
        target_logger = logging.getLogger(logger_name)
        target_logger.handlers = [file_handler, console_handler]
        target_logger.propagate = False  # Prevent double-logging via root

    # Suppress noisy third-party loggers
    noisy_loggers: dict[str, int] = {
        "urllib3": logging.WARNING,
        "httpcore": logging.INFO,
        "httpx": logging.INFO,
        "openai": logging.INFO,
        "aiogram": logging.INFO,
        "sentry_sdk": logging.WARNING,
        "taskiq.worker": logging.INFO,
        "watchfiles": logging.WARNING,
        "watchfiles.main": logging.WARNING,
    }

    for logger_name, level in noisy_loggers.items():
        logging.getLogger(logger_name).setLevel(level)
