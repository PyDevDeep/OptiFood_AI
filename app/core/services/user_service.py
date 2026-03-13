from app.core.constants import MAX_CALORIE_GOAL, MIN_CALORIE_GOAL
from app.core.exceptions import DomainError
from app.infrastructure.database.uow import UnitOfWork


class UserService:
    """Бізнес-логіка користувачів. Жодного ORM."""

    @classmethod
    async def get_or_create_user(
        cls, user_data: dict, uow: UnitOfWork
    ) -> tuple[dict, bool]:
        telegram_id = user_data["id"]

        # Виклик через UoW
        user = await uow.users.get_by_telegram_id(telegram_id)

        if user:
            # Повертаємо чистий DTO, щоб не "світити" SQLAlchemy-об'єкт у хендлерах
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
    async def update_calorie_goal(cls, telegram_id: int, new_goal: int, uow: UnitOfWork) -> None:
        """Перевіряє бізнес-правила і віддає команду репозиторію."""
        user = await uow.users.get_by_telegram_id(telegram_id)
        if not user:
            raise DomainError("user_not_found")
            
        # Бізнес-валідація
        if new_goal < MIN_CALORIE_GOAL or new_goal > MAX_CALORIE_GOAL:
            raise DomainError("invalid_goal")
            
        user.daily_calorie_goal = new_goal
        # Завдяки UnitOfWork, flush/commit відбудеться автоматично при виході з блоку контексту
