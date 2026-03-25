from datetime import datetime, time, timedelta
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from app.core.exceptions import DomainError
from app.core.ports.uow import IUnitOfWork


class AnalyticsService:
    """Бізнес-логіка аналітики. Жодного ORM."""

    def __init__(self, uow: IUnitOfWork):
        self.uow = uow

    async def get_daily_statistics(self, telegram_id: int) -> dict:
        user = await self.uow.users.get_by_telegram_id(telegram_id)
        if not user:
            raise DomainError("user_not_found")

        goal = getattr(user, "daily_calorie_goal", 2000) or 2000

        # 1. Беремо часовий пояс користувача (з fallback на UTC).
        # ZoneInfoNotFoundError/KeyError — єдині очікувані винятки при невалідному
        # рядку часового поясу (напр. пошкоджений запис у БД).
        # Broad `except Exception` замінено: він міг проковтнути KeyboardInterrupt
        # та SystemExit, маскуючи системні сигнали завершення процесу.
        user_tz_str = getattr(user, "timezone", "UTC") or "UTC"
        try:
            user_tz = ZoneInfo(user_tz_str)
        except (KeyError, ZoneInfoNotFoundError):
            user_tz = ZoneInfo("UTC")

        # 2. Визначаємо поточний час саме в локації користувача
        now_local = datetime.now(user_tz)

        # 3. Формуємо межі його локального дня
        start_of_day_local = datetime.combine(
            now_local.date(), time.min, tzinfo=user_tz
        )
        end_of_day_local = start_of_day_local + timedelta(days=1)

        # 4. Конвертуємо локальні межі в абсолютний UTC для ідеального SQL-запиту
        start_utc = start_of_day_local.astimezone(ZoneInfo("UTC"))
        end_utc = end_of_day_local.astimezone(ZoneInfo("UTC"))

        # 5. Відправляємо UTC межі в БД
        totals = await self.uow.meals.get_daily_totals(user.id, start_utc, end_utc)

        has_meals = totals["cal"] > 0
        percent = int((totals["cal"] / goal) * 100) if goal > 0 else 0
        percent = min(percent, 100)
        left_cal = max(0, goal - totals["cal"])
        
        # Обчислюємо Net Carbs (Загальні вуглеводи мінус Клітковина)
        net_carb = max(0.0, totals["carb"] - totals["fiber"])

        return {
            "has_meals": has_meals,
            "date_str": now_local.strftime("%d.%m.%Y"),
            "percent": percent,
            "total_cal": round(totals["cal"], 1),
            "goal": goal,
            "left_cal": round(left_cal, 1),
            "total_prot": round(totals["prot"], 1),
            "total_fat": round(totals["fat"], 1),
            "total_carb": round(totals["carb"], 1),
            "net_carb": round(net_carb, 1),
            "total_fiber": round(totals["fiber"], 1),
            "total_alcohol": round(totals["alcohol"], 1),
        }