# ══════════════════════════════════════════════════════════════════
# STAGE 1: builder
# Встановлює системні залежності для компіляції та збирає Python-пакети.
# build-essential та libpq-dev НЕ потрапляють у фінальний образ.
# ══════════════════════════════════════════════════════════════════
FROM python:3.11-slim AS builder

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=off \
    PIP_DISABLE_PIP_VERSION_CHECK=on

WORKDIR /app

# Системні залежності потрібні ЛИШЕ для збірки (asyncpg компілює C-extension)
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    libpq-dev \
    && rm -rf /var/lib/apt/lists/*

# Спочатку тільки залежності — шар кешується при незмінному requirements.txt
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

# Завантажуємо NLTK-дані під час збірки (не в рантаймі)
RUN python -m nltk.downloader wordnet omw-1.4 -d /usr/local/share/nltk_data


# ══════════════════════════════════════════════════════════════════
# STAGE 2: runtime
# Чистий slim-образ без build-essential.
# Копіюємо тільки встановлені пакети та код — build-сміття відсутнє.
# Менший розмір образу → менша attack surface у production.
# ══════════════════════════════════════════════════════════════════
FROM python:3.11-slim AS runtime

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    NLTK_DATA=/usr/local/share/nltk_data

WORKDIR /app

# Runtime-залежність asyncpg потребує libpq (без build-essential)
RUN apt-get update && apt-get install -y --no-install-recommends \
    libpq5 \
    && rm -rf /var/lib/apt/lists/*

# Non-root користувач
RUN groupadd -r appuser && useradd -r -g appuser appuser

# Копіюємо встановлені Python-пакети зі stage builder
COPY --from=builder /usr/local/lib/python3.11/site-packages /usr/local/lib/python3.11/site-packages
COPY --from=builder /usr/local/bin /usr/local/bin
COPY --from=builder /usr/local/share/nltk_data /usr/local/share/nltk_data

# Створюємо директорії та копіюємо код
RUN mkdir -p /app/logs /app/assets/images /tmp/optifood_media

COPY . .

RUN chown -R appuser:appuser /app /tmp/optifood_media /app/logs

USER appuser

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
