from datetime import datetime, timedelta, timezone
from typing import Optional

from app.core.constants import MAX_CALORIE_GOAL, MIN_CALORIE_GOAL
from app.core.exceptions import DomainError
from app.core.ports.uow import IUnitOfWork


class UserService:
    """User business logic — no ORM exposure outside this class."""

    def __init__(self, uow: IUnitOfWork) -> None:
        self.uow = uow

    async def get_or_create_user(self, user_data: dict[str, object]) -> tuple[dict[str, object], bool]:
        """Return existing user or create a new one; second element indicates creation."""
        telegram_id = int(user_data["id"])  # type: ignore[arg-type]

        user = await self.uow.users.get_by_telegram_id(telegram_id)
        if user:
            return {
                "id": user.id,
                "telegram_id": user.telegram_id,
                "language": user.language_code,
            }, False

        user = await self.uow.users.create(
            telegram_id=telegram_id,
            username=str(user_data["username"]) if user_data.get("username") else None,
            first_name=str(user_data["first_name"]) if user_data.get("first_name") else None,
            language_code=str(user_data["language_code"]) if user_data.get("language_code") else None,
        )
        return {
            "id": user.id,
            "telegram_id": user.telegram_id,
            "language": user.language_code,
        }, True

    async def update_calorie_goal(self, telegram_id: int, new_goal: int) -> None:
        """Validate and update the user's daily calorie goal."""
        user = await self.uow.users.get_by_telegram_id(telegram_id)
        if not user:
            raise DomainError("user_not_found")

        if new_goal < MIN_CALORIE_GOAL or new_goal > MAX_CALORIE_GOAL:
            raise DomainError("invalid_goal")

        user.daily_calorie_goal = new_goal

    async def update_language(self, telegram_id: int, language_code: Optional[str]) -> None:
        """Update the user's locale; None resets onboarding state."""
        user = await self.uow.users.get_by_telegram_id(telegram_id)
        if not user:
            raise DomainError("user_not_found")

        user.language_code = language_code

    async def give_premium(
        self,
        days: int,
        target_id: Optional[int] = None,
        target_username: Optional[str] = None,
    ) -> datetime:
        """Grant premium for the specified number of days; stacks on existing subscription."""
        if target_id:
            user = await self.uow.users.get_by_telegram_id(target_id)
        elif target_username:
            user = await self.uow.users.get_by_username(target_username)
        else:
            raise DomainError("invalid_target")

        if not user:
            raise DomainError("user_not_found")

        now = datetime.now(timezone.utc)
        base_date = (
            user.premium_until
            if (user.premium_until and user.premium_until > now)
            else now
        )
        new_premium_date = base_date + timedelta(days=days)

        user.premium_until = new_premium_date  # commit is handled by UoW __aexit__

        return new_premium_date
