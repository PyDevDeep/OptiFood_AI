# Використовуємо офіційний легкий образ Python
FROM python:3.11-slim

# Встановлюємо змінні середовища для Python
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1

WORKDIR /app

# Створюємо непривілейованого користувача для безпеки
RUN groupadd -r appuser && useradd -r -g appuser appuser

# Встановлюємо системні залежності для збірки
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    && rm -rf /var/lib/apt/lists/*

# Копіюємо та встановлюємо залежності
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Копіюємо код
COPY . .

# Передаємо права власності
RUN chown -R appuser:appuser /app

# Перемикаємось на безпечного користувача
USER appuser

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]