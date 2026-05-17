from datetime import UTC
from unittest.mock import AsyncMock, MagicMock

import pytest

from app.core.exceptions import (
    AccessDeniedError,
    DomainError,
    ItemNotFoundError,
    MealNotFoundError,
    RecognitionFailedError,
    UserNotFoundError,
)
from app.core.services.nutrition_service import MealService
from app.schemas.food import FoodItemDTO, ItemUpdateContextDTO, MealResponseDTO


def make_food_item(
    name: str = "Курка",
    source: str = "ai",
    calories_per_100g: float = 165.0,
    protein_per_100g: float = 31.0,
    fat_per_100g: float = 3.6,
    carbs_per_100g: float = 0.0,
    amount: float = 200.0,
    unit: str = "г",
    grams_per_unit: float = 1.0,
    barcode: str | None = None,
) -> FoodItemDTO:
    return FoodItemDTO(
        name=name,
        source=source,  # type: ignore[arg-type]
        calories_per_100g=calories_per_100g,
        protein_per_100g=protein_per_100g,
        fat_per_100g=fat_per_100g,
        carbs_per_100g=carbs_per_100g,
        amount=amount,
        unit=unit,
        grams_per_unit=grams_per_unit,
        barcode=barcode,
    )


def make_user(user_id: int = 1, telegram_id: int = 12345) -> MagicMock:
    user = MagicMock()
    user.id = user_id
    user.telegram_id = telegram_id
    user.timezone = "UTC"
    return user


def make_meal_orm(meal_id: int = 1, user_id: int = 1, items: list | None = None) -> MagicMock:
    meal = MagicMock()
    meal.id = meal_id
    meal.user_id = user_id
    meal.total_calories = 330.0
    meal.total_protein = 62.0
    meal.total_fat = 7.2
    meal.total_carbs = 0.0
    meal.items = items if items is not None else [make_meal_item_orm()]
    return meal


def make_meal_item_orm(item_id: int = 10) -> MagicMock:
    item = MagicMock()
    item.id = item_id
    item.food_name = "Курка"
    item.grams = 200.0
    item.calculated_calories = 330.0
    item.calculated_protein = 62.0
    item.calculated_fat = 7.2
    item.calculated_carbs = 0.0
    item.calculated_fiber = 0.0
    item.calculated_alcohol = 0.0
    return item


def make_item_ctx(meal_id: int = 1, user_id: int = 1) -> ItemUpdateContextDTO:
    return ItemUpdateContextDTO(
        meal_id=meal_id,
        user_id=user_id,
        food_name="Курка",
        old_cal=330.0,
        old_prot=62.0,
        old_fat=7.2,
        old_carb=0.0,
        product_cal=165.0,
        product_prot=31.0,
        product_fat=3.6,
        product_carb=0.0,
    )


def make_uow(user=None, meal=None, item_ctx=None, products_map=None) -> AsyncMock:
    uow = AsyncMock()
    uow.users.get_by_telegram_id.return_value = user or make_user()
    uow.meals.get_full_meal.return_value = meal or make_meal_orm()
    uow.meals.get_item_and_product_data.return_value = item_ctx or make_item_ctx()
    uow.products.get_or_create_bulk.return_value = products_map or {"nm_Курка": MagicMock(id=99)}
    uow.meals.create_meal_with_items.return_value = make_meal_orm()
    return uow


# ── _resolve_user ──────────────────────────────────────────────────────────────


class TestResolveUser:
    @pytest.mark.asyncio
    async def test_raises_user_not_found(self):
        uow = make_uow()
        uow.users.get_by_telegram_id.return_value = None
        svc = MealService(uow)
        with pytest.raises(UserNotFoundError):
            await svc._resolve_user(999)


# ── _verify_item_ownership ────────────────────────────────────────────────────


class TestVerifyItemOwnership:
    @pytest.mark.asyncio
    async def test_raises_item_not_found(self):
        uow = make_uow()
        uow.meals.get_item_and_product_data.return_value = None
        svc = MealService(uow)
        with pytest.raises(ItemNotFoundError):
            await svc._verify_item_ownership(user_internal_id=1, item_id=999)

    @pytest.mark.asyncio
    async def test_raises_access_denied_for_wrong_user(self):
        uow = make_uow(item_ctx=make_item_ctx(user_id=99))
        svc = MealService(uow)
        with pytest.raises(AccessDeniedError):
            await svc._verify_item_ownership(user_internal_id=1, item_id=10)


# ── get_meal ──────────────────────────────────────────────────────────────────


class TestGetMeal:
    @pytest.mark.asyncio
    async def test_returns_meal_dto(self):
        uow = make_uow()
        svc = MealService(uow)
        result = await svc.get_meal(12345, meal_id=1)
        assert isinstance(result, MealResponseDTO)
        assert result.meal_id == 1

    @pytest.mark.asyncio
    async def test_raises_meal_not_found(self):
        uow = make_uow()
        uow.meals.get_full_meal.return_value = None
        svc = MealService(uow)
        with pytest.raises(DomainError, match="meal_not_found"):
            await svc.get_meal(12345, meal_id=999)

    @pytest.mark.asyncio
    async def test_raises_access_denied_for_wrong_owner(self):
        uow = make_uow(meal=make_meal_orm(user_id=99))
        svc = MealService(uow)
        with pytest.raises(DomainError, match="access_denied"):
            await svc.get_meal(12345, meal_id=1)


# ── process_and_save_meal ─────────────────────────────────────────────────────


class TestProcessAndSaveMeal:
    @pytest.mark.asyncio
    async def test_saves_meal_and_returns_dto(self):
        uow = make_uow()
        svc = MealService(uow)
        result = await svc.process_and_save_meal(12345, [make_food_item()])
        assert isinstance(result, MealResponseDTO)
        uow.meals.create_meal_with_items.assert_called_once()

    @pytest.mark.asyncio
    async def test_raises_user_not_found(self):
        uow = make_uow()
        uow.users.get_by_telegram_id.return_value = None
        svc = MealService(uow)
        with pytest.raises(UserNotFoundError):
            await svc.process_and_save_meal(999, [make_food_item()])

    @pytest.mark.asyncio
    async def test_raises_recognition_failed_when_no_items(self):
        uow = make_uow()
        svc = MealService(uow)
        with pytest.raises(RecognitionFailedError):
            await svc.process_and_save_meal(12345, [])

    @pytest.mark.asyncio
    async def test_uses_barcode_key_when_barcode_present(self):
        uow = make_uow()
        uow.products.get_or_create_bulk.return_value = {"bc_1234567890": MagicMock(id=55)}
        svc = MealService(uow)
        item = make_food_item(barcode="1234567890")
        result = await svc.process_and_save_meal(12345, [item])
        assert isinstance(result, MealResponseDTO)

    @pytest.mark.asyncio
    async def test_product_not_in_map_sets_none_product_id(self):
        uow = make_uow()
        uow.products.get_or_create_bulk.return_value = {}  # empty map
        svc = MealService(uow)
        result = await svc.process_and_save_meal(12345, [make_food_item()])
        assert isinstance(result, MealResponseDTO)
        item_dto = uow.meals.create_meal_with_items.call_args[0][0].items[0]
        assert item_dto.product_id is None


# ── update_item_weight ────────────────────────────────────────────────────────


class TestUpdateItemWeight:
    @pytest.mark.asyncio
    async def test_updates_weight_and_returns_dto(self):
        uow = make_uow()
        svc = MealService(uow)
        result = await svc.update_item_weight(12345, item_id=10, new_weight=300.0)
        assert isinstance(result, MealResponseDTO)
        uow.meals.apply_weight_update.assert_called_once()

    @pytest.mark.asyncio
    async def test_raises_meal_not_found_when_meal_gone(self):
        uow = make_uow()
        uow.meals.get_full_meal.return_value = None
        svc = MealService(uow)
        with pytest.raises(MealNotFoundError):
            await svc.update_item_weight(12345, item_id=10, new_weight=300.0)

    @pytest.mark.asyncio
    async def test_raises_access_denied(self):
        uow = make_uow(item_ctx=make_item_ctx(user_id=99))
        svc = MealService(uow)
        with pytest.raises(AccessDeniedError):
            await svc.update_item_weight(12345, item_id=10, new_weight=300.0)


# ── delete_item ───────────────────────────────────────────────────────────────


class TestDeleteItem:
    @pytest.mark.asyncio
    async def test_returns_updated_meal_dto(self):
        uow = make_uow()
        svc = MealService(uow)
        result = await svc.delete_item(12345, item_id=10)
        assert isinstance(result, MealResponseDTO)
        uow.meals.remove_item.assert_called_once()

    @pytest.mark.asyncio
    async def test_returns_none_and_deletes_meal_when_empty(self):
        uow = make_uow(meal=make_meal_orm(items=[]))
        svc = MealService(uow)
        result = await svc.delete_item(12345, item_id=10)
        assert result is None
        uow.meals.delete_meal.assert_called_once()

    @pytest.mark.asyncio
    async def test_raises_meal_not_found_when_meal_gone(self):
        uow = make_uow()
        uow.meals.get_full_meal.return_value = None
        svc = MealService(uow)
        with pytest.raises(MealNotFoundError):
            await svc.delete_item(12345, item_id=10)

    @pytest.mark.asyncio
    async def test_raises_access_denied(self):
        uow = make_uow(item_ctx=make_item_ctx(user_id=99))
        svc = MealService(uow)
        with pytest.raises(AccessDeniedError):
            await svc.delete_item(12345, item_id=10)


# ── save_custom_weight ────────────────────────────────────────────────────────


class TestSaveCustomWeight:
    @pytest.mark.asyncio
    async def test_saves_with_name_key(self):
        uow = make_uow()
        svc = MealService(uow)
        result = await svc.save_custom_weight(12345, make_food_item(), weight=150.0)
        assert isinstance(result, MealResponseDTO)
        uow.meals.create_meal_with_items.assert_called_once()

    @pytest.mark.asyncio
    async def test_saves_with_barcode_key(self):
        uow = make_uow()
        uow.products.get_or_create_bulk.return_value = {"bc_9876": MagicMock(id=77)}
        svc = MealService(uow)
        result = await svc.save_custom_weight(12345, make_food_item(barcode="9876"), weight=100.0)
        assert isinstance(result, MealResponseDTO)

    @pytest.mark.asyncio
    async def test_product_not_in_map_sets_none_product_id(self):
        uow = make_uow()
        uow.products.get_or_create_bulk.return_value = {}
        svc = MealService(uow)
        result = await svc.save_custom_weight(12345, make_food_item(), weight=100.0)
        assert isinstance(result, MealResponseDTO)
        item_dto = uow.meals.create_meal_with_items.call_args[0][0].items[0]
        assert item_dto.product_id is None


# ── replace_item_product ──────────────────────────────────────────────────────


class TestReplaceItemProduct:
    @pytest.mark.asyncio
    async def test_replaces_product_and_returns_dto(self):
        uow = make_uow()
        uow.meals.get_item_grams.return_value = 200.0
        svc = MealService(uow)
        result = await svc.replace_item_product(12345, item_id=10, new_product_dto=make_food_item())
        assert isinstance(result, MealResponseDTO)
        uow.meals.replace_item_product.assert_called_once()

    @pytest.mark.asyncio
    async def test_raises_meal_not_found_when_meal_gone(self):
        uow = make_uow()
        uow.meals.get_item_grams.return_value = 200.0
        uow.meals.get_full_meal.return_value = None
        svc = MealService(uow)
        with pytest.raises(MealNotFoundError):
            await svc.replace_item_product(12345, item_id=10, new_product_dto=make_food_item())

    @pytest.mark.asyncio
    async def test_raises_access_denied(self):
        uow = make_uow(item_ctx=make_item_ctx(user_id=99))
        svc = MealService(uow)
        with pytest.raises(AccessDeniedError):
            await svc.replace_item_product(12345, item_id=10, new_product_dto=make_food_item())


# ── get_daily_log ─────────────────────────────────────────────────────────────


@pytest.fixture
def mock_zoneinfo(monkeypatch):
    from datetime import timezone
    from unittest.mock import MagicMock

    mock = MagicMock(return_value=UTC)
    monkeypatch.setattr("app.core.services.nutrition_service.ZoneInfo", mock)
    return mock


class TestGetDailyLog:
    @pytest.mark.asyncio
    @pytest.mark.filterwarnings("ignore")
    async def test_returns_list_of_items(self, mock_zoneinfo):
        uow = make_uow()
        uow.meals.get_daily_items.return_value = [make_meal_item_orm()]
        svc = MealService(uow)
        result = await svc.get_daily_log(12345)
        assert len(result) == 1
        assert result[0].name == "Курка"

    @pytest.mark.asyncio
    async def test_returns_empty_list_when_no_items(self, mock_zoneinfo):
        uow = make_uow()
        uow.meals.get_daily_items.return_value = []
        svc = MealService(uow)
        result = await svc.get_daily_log(12345)
        assert result == []

    @pytest.mark.asyncio
    async def test_raises_user_not_found(self):
        uow = make_uow()
        uow.users.get_by_telegram_id.return_value = None
        svc = MealService(uow)
        with pytest.raises(UserNotFoundError):
            await svc.get_daily_log(999)

    @pytest.mark.asyncio
    async def test_handles_invalid_timezone(self, mock_zoneinfo):
        uow = make_uow(user=make_user())
        uow.users.get_by_telegram_id.return_value.timezone = "Invalid/Zone"
        uow.meals.get_daily_items.return_value = []
        svc = MealService(uow)
        result = await svc.get_daily_log(12345)
        assert result == []
