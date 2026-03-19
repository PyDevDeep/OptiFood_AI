from typing import Literal, Optional

from pydantic import BaseModel, Field, field_validator

# 1. Створюємо публічний тип джерела
FoodSourceType = Literal[
    "vector_db",
    "openfoodfacts",
    "openai_text",
    "openai_vision",
    "ai",
    "rapidfuzz_db",
]


class FoodItemDTO(BaseModel):
    name: str = Field(..., max_length=250)
    brand: Optional[str] = Field(None, max_length=95)
    barcode: Optional[str] = None

    calories_per_100g: float = Field(default=0.0, ge=0)
    protein_per_100g: float = Field(default=0.0, ge=0)
    fat_per_100g: float = Field(default=0.0, ge=0)
    carbs_per_100g: float = Field(default=0.0, ge=0)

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


class MealResponseDTO(BaseModel):
    meal_id: int
    total_calories: float
    total_protein: float
    total_fat: float
    total_carbs: float
    items: list[MealItemResponseDTO]


class OrchestratorResult(BaseModel):
    """
    Уніфікований контракт повернення FoodOrchestrator.
    Обидва методи (process_text_log, process_image_log) повертають цей тип.

    Інваріант:
      - Якщо barcode_found=True  → product заповнений, items порожній
      - Якщо barcode_found=False → items заповнений, product=None
    """

    barcode_found: bool = False
    barcode: Optional[str] = None
    product: Optional[FoodItemDTO] = None
    items: list[FoodItemDTO] = Field(default_factory=list)

    model_config = {
        "frozen": True
    }  # immutable — результат не має мутуватись після створення
