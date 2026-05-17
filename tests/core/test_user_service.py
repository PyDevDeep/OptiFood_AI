from datetime import UTC, datetime, timedelta, timezone
from unittest.mock import AsyncMock, MagicMock

import pytest

from app.core.exceptions import DomainError
from app.core.services.user_service import UserService


def make_uow(**kwargs) -> AsyncMock:
    uow = AsyncMock()
    uow.users.get_by_telegram_id.return_value = kwargs.get("user", make_user())
    uow.users.get_by_username.return_value = kwargs.get("user", make_user())
    uow.users.create.return_value = kwargs.get("created_user", make_user())
    return uow


def make_user(
    user_id: int = 1,
    telegram_id: int = 12345,
    language_code: str = "uk",
    premium_until: datetime | None = None,
) -> MagicMock:
    user = MagicMock()
    user.id = user_id
    user.telegram_id = telegram_id
    user.language_code = language_code
    user.premium_until = premium_until
    user.daily_calorie_goal = 2000
    return user


class TestGetOrCreateUser:
    @pytest.mark.asyncio
    async def test_returns_existing_user(self):
        user = make_user(user_id=7, telegram_id=111)
        uow = make_uow(user=user)
        svc = UserService(uow)

        result, created = await svc.get_or_create_user({"id": 111})
        assert created is False
        assert result["telegram_id"] == 111
        uow.users.create.assert_not_called()

    @pytest.mark.asyncio
    async def test_creates_new_user_when_not_found(self):
        uow = make_uow()
        uow.users.get_by_telegram_id.return_value = None
        new_user = make_user(user_id=99, telegram_id=222, language_code="en")
        uow.users.create.return_value = new_user
        svc = UserService(uow)

        result, created = await svc.get_or_create_user(
            {
                "id": 222,
                "username": "testuser",
                "first_name": "Test",
                "language_code": "en",
            }
        )
        assert created is True
        assert result["telegram_id"] == 222
        assert result["language"] == "en"
        uow.users.create.assert_called_once_with(
            telegram_id=222,
            username="testuser",
            first_name="Test",
            language_code="en",
        )

    @pytest.mark.asyncio
    async def test_creates_user_with_none_optional_fields(self):
        uow = make_uow()
        uow.users.get_by_telegram_id.return_value = None
        uow.users.create.return_value = make_user(user_id=5, telegram_id=333)
        svc = UserService(uow)

        _result, created = await svc.get_or_create_user({"id": 333})
        assert created is True
        uow.users.create.assert_called_once_with(
            telegram_id=333,
            username=None,
            first_name=None,
            language_code=None,
        )


class TestUpdateCalorieGoal:
    @pytest.mark.asyncio
    async def test_raises_user_not_found(self):
        uow = make_uow()
        uow.users.get_by_telegram_id.return_value = None
        svc = UserService(uow)

        with pytest.raises(DomainError) as exc:
            await svc.update_calorie_goal(999, 2000)
        assert str(exc.value) == "user_not_found"


class TestUpdateLanguage:
    @pytest.mark.asyncio
    async def test_updates_language_code(self):
        user = make_user()
        uow = make_uow(user=user)
        svc = UserService(uow)

        await svc.update_language(12345, "en")
        assert user.language_code == "en"

    @pytest.mark.asyncio
    async def test_sets_none_language(self):
        user = make_user()
        uow = make_uow(user=user)
        svc = UserService(uow)

        await svc.update_language(12345, None)
        assert user.language_code is None

    @pytest.mark.asyncio
    async def test_raises_user_not_found(self):
        uow = make_uow()
        uow.users.get_by_telegram_id.return_value = None
        svc = UserService(uow)

        with pytest.raises(DomainError) as exc:
            await svc.update_language(999, "en")
        assert str(exc.value) == "user_not_found"


class TestGivePremium:
    @pytest.mark.asyncio
    async def test_grants_premium_by_telegram_id(self):
        user = make_user()
        user.premium_until = None
        uow = make_uow(user=user)
        svc = UserService(uow)

        result = await svc.give_premium(days=30, target_id=12345)
        assert isinstance(result, datetime)
        assert user.premium_until == result
        uow.users.get_by_telegram_id.assert_called_once_with(12345)

    @pytest.mark.asyncio
    async def test_grants_premium_by_username(self):
        user = make_user()
        user.premium_until = None
        uow = make_uow(user=user)
        svc = UserService(uow)

        result = await svc.give_premium(days=7, target_username="someuser")
        assert isinstance(result, datetime)
        uow.users.get_by_username.assert_called_once_with("someuser")

    @pytest.mark.asyncio
    async def test_stacks_on_existing_active_premium(self):
        future = datetime.now(UTC) + timedelta(days=10)
        user = make_user(premium_until=future)
        uow = make_uow(user=user)
        svc = UserService(uow)

        result = await svc.give_premium(days=30, target_id=12345)
        expected = future + timedelta(days=30)
        assert abs((result - expected).total_seconds()) < 1

    @pytest.mark.asyncio
    async def test_starts_from_now_when_premium_expired(self):
        past = datetime.now(UTC) - timedelta(days=5)
        user = make_user(premium_until=past)
        uow = make_uow(user=user)
        svc = UserService(uow)

        before = datetime.now(UTC)
        result = await svc.give_premium(days=30, target_id=12345)
        expected_min = before + timedelta(days=30)
        assert result >= expected_min

    @pytest.mark.asyncio
    async def test_raises_invalid_target_when_no_args(self):
        uow = make_uow()
        svc = UserService(uow)

        with pytest.raises(DomainError) as exc:
            await svc.give_premium(days=30)
        assert str(exc.value) == "invalid_target"

    @pytest.mark.asyncio
    async def test_raises_user_not_found_when_user_missing(self):
        uow = make_uow()
        uow.users.get_by_telegram_id.return_value = None
        svc = UserService(uow)

        with pytest.raises(DomainError) as exc:
            await svc.give_premium(days=30, target_id=999)
        assert str(exc.value) == "user_not_found"
