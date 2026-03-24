import logging
import os
from logging.handlers import RotatingFileHandler
from app.config import settings # Заміни на свій імпорт налаштувань

def configure_logging(process_type: str = "api"):
    """
    process_type: 'api' для FastAPI/Uvicorn, 'worker' для Taskiq
    """
    log_dir = "/app/logs"
    
    # Це лише створює папку, якщо її немає. Від кривих Docker-прав це НЕ ВРЯТУЄ.
    os.makedirs(log_dir, exist_ok=True)

    log_filename = f"{log_dir}/optifood.log" if process_type == "api" else f"{log_dir}/worker.log"
    log_level = getattr(logging, settings.LOG_LEVEL.upper(), logging.INFO)

    # Базове налаштування формату
    log_formatter = logging.Formatter(
        "%(asctime)s - %(name)s - %(levelname)s - %(message)s"
    )

    # Хендлери
    file_handler = RotatingFileHandler(
        log_filename,
        maxBytes=5 * 1024 * 1024,
        backupCount=3,
        encoding="utf-8",
    )
    file_handler.setFormatter(log_formatter)

    console_handler = logging.StreamHandler()
    console_handler.setFormatter(log_formatter)

    # Очищення root логера та додавання наших хендлерів
    root_logger = logging.getLogger()
    root_logger.setLevel(log_level)
    root_logger.handlers.clear()
    root_logger.addHandler(file_handler)
    root_logger.addHandler(console_handler)

    # ПРИМУСОВЕ ПЕРЕХОПЛЕННЯ ВНУТРІШНІХ ЛОГЕРІВ
    loggers_to_intercept = []
    if process_type == "api":
        loggers_to_intercept = ["uvicorn", "uvicorn.error", "uvicorn.access", "fastapi"]
    elif process_type == "worker":
        loggers_to_intercept = ["taskiq"]

    for logger_name in loggers_to_intercept:
        target_logger = logging.getLogger(logger_name)
        target_logger.handlers = [file_handler, console_handler]
        target_logger.propagate = False # Блокуємо передачу в root, щоб не двоїло логи

    # Приглушення стороннього шуму
    noisy_loggers = {
        "urllib3": logging.WARNING,
        "httpcore": logging.INFO,
        "httpx": logging.INFO,
        "openai": logging.INFO,
        "aiogram": logging.INFO,
        "sentry_sdk": logging.WARNING,
        "taskiq.worker": logging.INFO # Прибираємо спам від самого воркера, якщо треба
    }

    for logger_name, level in noisy_loggers.items():
        logging.getLogger(logger_name).setLevel(level)