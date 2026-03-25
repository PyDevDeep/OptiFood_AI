from datetime import datetime, timedelta, timezone

from app.core.constants import MAX_CALORIE_GOAL, MIN_CALORIE_GOAL
from app.core.exceptions import DomainError
from app.core.ports.uow import IUnitOfWork


class UserService:
    """Бізнес-логіка користувачів. Жодного ORM назовні."""

    def __init__(self, uow: IUnitOfWork):
        self.uow = uow

    async def get_or_create_user(self, user_data: dict) -> tuple[dict, bool]:
        telegram_id = user_data["id"]

        user = await self.uow.users.get_by_telegram_id(telegram_id)
        if user:
            return {
                "id": user.id,
                "telegram_id": user.telegram_id,
                "language": user.language_code,
            }, False

        user = await self.uow.users.create(
            telegram_id=telegram_id,
            username=user_data.get("username"),
            first_name=user_data.get("first_name"),
            language_code=user_data.get("language_code"),
        )
        return {
            "id": user.id,
            "telegram_id": user.telegram_id,
            "language": user.language_code,
        }, True

    async def update_calorie_goal(self, telegram_id: int, new_goal: int) -> None:
        user = await self.uow.users.get_by_telegram_id(telegram_id)
        if not user:
            raise DomainError("user_not_found")

        if new_goal < MIN_CALORIE_GOAL or new_goal > MAX_CALORIE_GOAL:
            raise DomainError("invalid_goal")

        user.daily_calorie_goal = new_goal

    async def update_language(self, telegram_id: int, language_code: str | None) -> None:
        """Атомарне оновлення локалі користувача (допускає None для скидання онбордингу)."""
        user = await self.uow.users.get_by_telegram_id(telegram_id)
        if not user:
            raise DomainError("user_not_found")
        
        user.language_code = language_code

    async def give_premium(
        self,
        days: int,
        target_id: int | None = None,
        target_username: str | None = None,
    ) -> datetime:
        # 1. Шукаємо юзера за доступним ідентифікатором
        if target_id:
            user = await self.uow.users.get_by_telegram_id(target_id)
        elif target_username:
            user = await self.uow.users.get_by_username(target_username)
        else:
            raise DomainError("invalid_target")

        if not user:
            raise DomainError("user_not_found")

        # 2. Логіка нарахування днів (Domain Logic)
        now = datetime.now(timezone.utc)
        base_date = (
            user.premium_until
            if (user.premium_until and user.premium_until > now)
            else now
        )
        new_premium_date = base_date + timedelta(days=days)

        # 3. Змінюємо стан моделі (коміт зробить UoW через __aexit__)
        user.premium_until = new_premium_date

        return new_premium_date
