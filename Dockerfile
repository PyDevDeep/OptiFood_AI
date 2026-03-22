FROM python:3.11-slim

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=off \
    PIP_DISABLE_PIP_VERSION_CHECK=on

WORKDIR /app

# 1. Встановлюємо системні залежності ОДНИМ шаром
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    libpq-dev \
    && rm -rf /var/lib/apt/lists/*

# 2. Створюємо користувача ТУТ, але не міняємо власника папок, які будуть монтуватися
RUN groupadd -r appuser && useradd -r -g appuser appuser

# 3. Створюємо папку для медіа. 
# ЯКЩО ти монтуєш її через docker-compose, chown у Dockerfile ПЕРЕКРИЄТЬСЯ правами хоста.
RUN mkdir -p /app/logs /app/assets/images /tmp/optifood_media
#    chown -R appuser:appuser /app /tmp/optifood_media
# 4. Спочатку тільки залежності (кешування)
COPY requirements.txt .
RUN pip install --no-cache-dir --upgrade pip && \
    pip install --no-cache-dir -r requirements.txt

# Завантажуємо дані NLTK у системну папку під час збірки
RUN python -m nltk.downloader wordnet omw-1.4 -d /usr/local/share/nltk_data

# Встановлюємо змінну оточення, щоб NLTK знав, де шукати дані
ENV NLTK_DATA=/usr/local/share/nltk_data
# 5. Копіюємо код
COPY . .

# 6. ВАЖЛИВО: Якщо ти розробляєш на Linux, UID твого хост-користувача має збігатися з appuser.
# Для розробки часто краще залишатися під root або забити на chown у Dockerfile, 
# бо bind mount (. : /app) все одно виставить права твого ПК.
RUN chown -R appuser:appuser /app /tmp/optifood_media /app/logs

USER appuser

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]