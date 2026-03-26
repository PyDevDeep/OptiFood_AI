from datetime import datetime, time, timedelta
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from app.core.exceptions import DomainError
from app.core.ports.uow import IUnitOfWork


class AnalyticsService:
    """Бізнес-логіка аналітики. Жодного ORM."""

    def __init__(self, uow: IUnitOfWork):
        self.uow = uow

    async def get_statistics(self, telegram_id: int, period: str = "day") -> dict:
        """Отримує статистику за вказаний період (day, week, month). Для week/month повертає середньоденні значення."""
        user = await self.uow.users.get_by_telegram_id(telegram_id)
        if not user:
            raise DomainError("user_not_found")

        goal = getattr(user, "daily_calorie_goal", 2000) or 2000

        user_tz_str = getattr(user, "timezone", "UTC") or "UTC"
        try:
            user_tz = ZoneInfo(user_tz_str)
        except (KeyError, ZoneInfoNotFoundError):
            user_tz = ZoneInfo("UTC")

        now_local = datetime.now(user_tz)

        # Розрахунок меж часу
        if period == "week":
            start_local = datetime.combine(
                (now_local - timedelta(days=6)).date(), time.min, tzinfo=user_tz
            )
            date_str = f"{(now_local - timedelta(days=6)).strftime('%d.%m')} - {now_local.strftime('%d.%m')}"
            title_key = "stats-title-week"
        elif period == "month":
            start_local = datetime.combine(
                (now_local - timedelta(days=29)).date(), time.min, tzinfo=user_tz
            )
            date_str = f"{(now_local - timedelta(days=29)).strftime('%d.%m')} - {now_local.strftime('%d.%m')}"
            title_key = "stats-title-month"
        else:  # day
            start_local = datetime.combine(now_local.date(), time.min, tzinfo=user_tz)
            date_str = now_local.strftime("%d.%m.%Y")
            title_key = "stats-title-day"

        end_local = datetime.combine(
            now_local.date(), time.min, tzinfo=user_tz
        ) + timedelta(days=1)

        start_utc = start_local.astimezone(ZoneInfo("UTC"))
        end_utc = end_local.astimezone(ZoneInfo("UTC"))

        totals = await self.uow.meals.get_period_totals(user.id, start_utc, end_utc)

        # Динамічний розрахунок дільника: ділимо тільки на дні, коли були записи
        if period in ("week", "month"):
            active_days = await self.uow.meals.count_active_days(
                user.id, start_utc, end_utc
            )
            divisor = active_days if active_days > 0 else 1
        else:
            divisor = 1

        # Обчислення середніх значень за день у межах періоду
        avg_cal = totals["cal"] / divisor
        avg_prot = totals["prot"] / divisor
        avg_fat = totals["fat"] / divisor
        avg_carb = totals["carb"] / divisor
        avg_fiber = totals["fiber"] / divisor
        avg_alcohol = totals["alcohol"] / divisor

        has_meals = totals["cal"] > 0
        percent = int((avg_cal / goal) * 100) if goal > 0 else 0
        percent = min(percent, 100)
        left_cal = max(0, goal - avg_cal)
        net_carb = max(0.0, avg_carb - avg_fiber)

        return {
            "has_meals": has_meals,
            "title_key": title_key,
            "date_str": date_str,
            "percent": percent,
            "total_cal": round(avg_cal, 1),
            "goal": goal,
            "left_cal": round(left_cal, 1),
            "total_prot": round(avg_prot, 1),
            "total_fat": round(avg_fat, 1),
            "total_carb": round(avg_carb, 1),
            "net_carb": round(net_carb, 1),
            "total_fiber": round(avg_fiber, 1),
            "total_alcohol": round(avg_alcohol, 1),
            "period": period,
        }
