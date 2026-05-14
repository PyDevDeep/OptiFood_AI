from datetime import UTC, date, datetime
from enum import StrEnum
from typing import Optional

from sqlalchemy import (
    BigInteger,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    func,
)
from sqlalchemy import (
    Enum as SQLEnum,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    pass


class Gender(StrEnum):
    MALE = "male"
    FEMALE = "female"


class MealType(StrEnum):
    BREAKFAST = "breakfast"
    LUNCH = "lunch"
    DINNER = "dinner"
    SNACK = "snack"


class UserModel(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    telegram_id: Mapped[int] = mapped_column(BigInteger, unique=True, index=True)
    timezone: Mapped[str] = mapped_column(String(50), server_default="UTC")
    daily_calorie_goal: Mapped[int] = mapped_column(Integer, server_default="2000")
    language_code: Mapped[str | None] = mapped_column(
        String(10),
        nullable=True,
        default=None,
        # server_default omitted: None means the user has not completed language onboarding.
        # The "en" fallback is set exclusively via UserService.update_language().
    )
    username: Mapped[str | None] = mapped_column(String(255), nullable=True)
    first_name: Mapped[str | None] = mapped_column(String(255), nullable=True)

    # Anthropometric fields (nullable: populated gradually through FSM onboarding)
    gender: Mapped[Gender | None] = mapped_column(
        SQLEnum(Gender, values_callable=lambda obj: [e.value for e in obj]),  # type: ignore[misc]
        nullable=True,
    )
    birth_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    height: Mapped[float | None] = mapped_column(Float, nullable=True)  # cm
    activity_level: Mapped[float] = mapped_column(Float, server_default="1.2")  # PAL

    # Cached snapshot of the latest WeightLog entry — NOT the source of truth.
    # Updated atomically via UserService.log_weight() alongside the WeightLog row.
    current_weight: Mapped[float | None] = mapped_column(Float, nullable=True)

    goal_type: Mapped[str | None] = mapped_column(String(50))
    premium_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    daily_calorie_target: Mapped[int | None] = mapped_column(Integer, nullable=True)
    protein_target: Mapped[int | None] = mapped_column(Integer, nullable=True)
    fat_target: Mapped[int | None] = mapped_column(Integer, nullable=True)
    carb_target: Mapped[int | None] = mapped_column(Integer, nullable=True)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    meals: Mapped[list["Meal"]] = relationship(back_populates="user", cascade="all, delete-orphan")
    weight_logs: Mapped[list["WeightLog"]] = relationship(
        back_populates="user",
        cascade="all, delete-orphan",
        order_by="desc(WeightLog.created_at)",
        lazy="select",  # explicit: avoid eager-loading to prevent N+1
    )

    @property
    def is_premium(self) -> bool:
        """Return True if the user's premium subscription is still active."""
        if not self.premium_until:
            return False
        return self.premium_until > datetime.now(UTC)

    @property
    def has_full_profile(self) -> bool:
        """Return True if all fields required for TDEE calculation are populated."""
        return all([self.gender, self.birth_date, self.height, self.current_weight])


class WeightLog(Base):
    __tablename__ = "weight_logs"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    weight: Mapped[float] = mapped_column(Float)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), index=True
    )

    user: Mapped["UserModel"] = relationship(back_populates="weight_logs")


class Product(Base):
    __tablename__ = "products"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(255))
    brand: Mapped[str | None] = mapped_column(String(100))
    barcode: Mapped[str | None] = mapped_column(String(50), unique=True, index=True, nullable=True)

    calories_per_100g: Mapped[float]
    protein_per_100g: Mapped[float]
    fat_per_100g: Mapped[float]
    carbs_per_100g: Mapped[float]
    # Extended nutrients for deterministic Atwater calorie calculation
    fiber_per_100g: Mapped[float] = mapped_column(Float, server_default="0.0")
    alcohol_per_100g: Mapped[float] = mapped_column(Float, server_default="0.0")
    piece_weight: Mapped[float | None] = mapped_column(Float, nullable=True)
    default_weight: Mapped[float] = mapped_column(Float, server_default="100.0")
    source: Mapped[str] = mapped_column(String(50))
    confidence_score: Mapped[float] = mapped_column(Float, server_default="1.0")

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Meal(Base):
    __tablename__ = "meals"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    # Meal type: enables per-category analytics (breakfast/lunch/dinner)
    meal_type: Mapped[MealType] = mapped_column(
        SQLEnum(MealType, values_callable=lambda obj: [e.value for e in obj]),  # type: ignore[misc]
        server_default=MealType.SNACK.value,
        index=True,
    )
    date: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), index=True
    )

    # Denormalized totals for efficient SQL aggregations.
    # Updated atomically via MealRepository (never via a property).
    total_calories: Mapped[float] = mapped_column(Float, server_default="0.0")
    total_protein: Mapped[float] = mapped_column(Float, server_default="0.0")
    total_fat: Mapped[float] = mapped_column(Float, server_default="0.0")
    total_carbs: Mapped[float] = mapped_column(Float, server_default="0.0")

    total_fiber: Mapped[float] = mapped_column(Float, server_default="0.0")
    total_alcohol: Mapped[float] = mapped_column(Float, server_default="0.0")

    user: Mapped["UserModel"] = relationship(back_populates="meals")
    items: Mapped[list["MealItem"]] = relationship(
        back_populates="meal", cascade="all, delete-orphan"
    )


class MealItem(Base):
    __tablename__ = "meal_items"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    meal_id: Mapped[int] = mapped_column(ForeignKey("meals.id", ondelete="CASCADE"), index=True)
    product_id: Mapped[int | None] = mapped_column(
        ForeignKey("products.id", ondelete="SET NULL"), nullable=True
    )

    food_name: Mapped[str] = mapped_column(String(255))
    grams: Mapped[float]

    # Denormalized values computed by NutritionCalculator at save time
    calculated_calories: Mapped[float]
    calculated_protein: Mapped[float]
    calculated_fat: Mapped[float]
    calculated_carbs: Mapped[float]
    calculated_fiber: Mapped[float] = mapped_column(Float, server_default="0.0")
    calculated_alcohol: Mapped[float] = mapped_column(Float, server_default="0.0")

    meal: Mapped["Meal"] = relationship(back_populates="items")
    product: Mapped[Optional["Product"]] = relationship(lazy="select")
