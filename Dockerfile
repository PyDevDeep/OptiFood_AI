# Використовуємо офіційний легкий образ Python
FROM python:3.11-slim

# Встановлюємо змінні середовища для Python
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=off \
    PIP_DISABLE_PIP_VERSION_CHECK=on

WORKDIR /app
# Створюємо непривілейованого користувача для безпеки
RUN groupadd -r appuser && useradd -r -g appuser appuser
RUN mkdir -p /tmp/optifood_media && chown appuser:appuser /tmp/optifood_media
# Встановлюємо системні залежності для збірки
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    libpq-dev \
    && rm -rf /var/lib/apt/lists/*

# Копіюємо та встановлюємо залежності
COPY --chown=appuser:appuser requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Копіюємо код
COPY --chown=appuser:appuser . .

# Передаємо права власності

# Перемикаємось на безпечного користувача
USER appuser

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]