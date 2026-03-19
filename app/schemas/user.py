from pydantic import BaseModel


class UserDTO(BaseModel):
    id: int
    telegram_id: int
    timezone: str
    language_code: str | None
    daily_calorie_goal: int
    is_premium: bool
