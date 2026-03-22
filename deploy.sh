#!/bin/bash

# Зупиняємо виконання скрипта при першій же помилці.
# Якщо git pull впаде через конфлікти, Docker не почне збирати битий код.
set -e 

echo "=== [1/4] Завантаження оновлень з репозиторію ==="
git pull origin main

echo "=== [2/4] Оновлення конфігурації Nginx ==="
# Копіюємо конфіг з репозиторію в системну директорію
sudo cp infra/nginx/optifood.conf /etc/nginx/sites-available/default

# Жорстка перевірка синтаксису. Якщо ти зробив помилку в конфігу, скрипт зупиниться тут.
sudo nginx -t 
sudo systemctl reload nginx

echo "=== [3/4] Збірка та запуск інфраструктури (Docker) ==="
# Використовуємо Override Pattern. Prod-конфіг затирає небезпечні налаштування базового.
docker compose -f docker-compose.yml -f docker-compose.prod.yml up -d --build

echo "=== [4/4] Очищення сміття ==="
# Видаляємо старі образи (dangling images), щоб не забити диск на сервері.
docker image prune -f

echo "=== Деплой OptiFood AI завершено ==="