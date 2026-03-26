"""
app/schemas/food.py — Оновлена версія

Зміни:
1. Додано user_id до ItemUpdateContextDTO для IDOR-перевірки без додаткового запиту
"""

from typing import Literal, Optional

from pydantic import BaseModel, Field, field_validator

FoodSourceType = Literal[
    "vector_db",
    "openfoodfacts",
    "openai_text",
    "openai_vision",
    "ai",
    "rapidfuzz_db",
]


class MacrosDeltaDTO(BaseModel):
    cal: float
    prot: float
    fat: float
    carb: float
    fiber: float = 0.0
    alcohol: float = 0.0


class FoodItemDTO(BaseModel):
    name: str = Field(..., max_length=250)
    brand: Optional[str] = Field(None, max_length=95)
    barcode: Optional[str] = None

    calories_per_100g: float = Field(default=0.0, ge=0)
    protein_per_100g: float = Field(default=0.0, ge=0)
    fat_per_100g: float = Field(default=0.0, ge=0)
    carbs_per_100g: float = Field(default=0.0, ge=0)

    fiber_per_100g: float = Field(default=0.0, ge=0)
    alcohol_per_100g: float = Field(default=0.0, ge=0)

    amount: float = Field(default=100.0, gt=0)
    unit: str = Field(default="г")
    grams_per_unit: float = Field(default=100.0, gt=0)

    source: FoodSourceType

    @field_validator("name", "brand")
    @classmethod
    def sanitize_strings(cls, v: Optional[str]) -> Optional[str]:
        if v is not None:
            return v.strip() or None
        return v


class MealItemResponseDTO(BaseModel):
    id: int
    name: str
    weight: float
    cal: float
    prot: float
    fat: float
    carb: float
    fiber: float = 0.0
    alcohol: float = 0.0


class MealResponseDTO(BaseModel):
    meal_id: int
    total_calories: float
    total_protein: float
    total_fat: float
    total_carbs: float
    items: list[MealItemResponseDTO]


class MealItemDTO(BaseModel):
    product_id: int | None = None
    name: str
    grams: float
    calories: float
    protein: float
    fat: float
    carbs: float
    fiber: float = 0.0
    alcohol: float = 0.0
    source: str = "ai"


class MealCreateDTO(BaseModel):
    user_id: int
    total_calories: float
    total_protein: float
    total_fat: float
    total_carbs: float
    items: list[MealItemDTO]


class OrchestratorResult(BaseModel):
    barcode_found: bool = False
    barcode: Optional[str] = None
    product: Optional[FoodItemDTO] = None
    items: list[FoodItemDTO] = Field(default_factory=list)

    model_config = {"frozen": True}


class ItemUpdateContextDTO(BaseModel):
    """
    Контекст для оновлення MealItem.

    FIX: Додано user_id для IDOR-перевірки без додаткового запиту до БД.
    Репозиторій тепер повертає user_id разом з іншими даними через JOIN.
    """

    meal_id: int
    user_id: int  # NEW: для перевірки ownership
    food_name: str

    # Старі значення порції
    old_cal: float
    old_prot: float
    old_fat: float
    old_carb: float
    old_fiber: float = 0.0
    old_alcohol: float = 0.0

    # Еталонні значення продукту на 100г
    product_cal: float
    product_prot: float
    product_fat: float
    product_carb: float
    product_fiber: float = 0.0
    product_alcohol: float = 0.0
