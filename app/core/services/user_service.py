from app.core.constants import MAX_CALORIE_GOAL, MIN_CALORIE_GOAL
from app.core.exceptions import DomainError


class UserService:
    """Бізнес-логіка користувачів. Жодного ORM назовні."""

    @classmethod
    async def get_or_create_user(cls, uow, user_data: dict) -> tuple[dict, bool]:
        telegram_id = user_data["id"]

        user = await uow.users.get_by_telegram_id(telegram_id)
        if user:
            return {
                "id": user.id,
                "telegram_id": user.telegram_id,
                "language": user.language_code,
            }, False

        user = await uow.users.create(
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

    @classmethod
    async def update_calorie_goal(cls, uow, telegram_id: int, new_goal: int) -> None:
        user = await uow.users.get_by_telegram_id(telegram_id)
        if not user:
            raise DomainError("user_not_found")

        if new_goal < MIN_CALORIE_GOAL or new_goal > MAX_CALORIE_GOAL:
            raise DomainError("invalid_goal")

        user.daily_calorie_goal = new_goal
