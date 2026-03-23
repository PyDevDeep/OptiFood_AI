from datetime import datetime, timezone
from typing import List, Optional

from sqlalchemy import (
    BigInteger,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    func,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship

from app.config import settings


class Base(DeclarativeBase):
    pass


class UserModel(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    telegram_id: Mapped[int] = mapped_column(BigInteger, unique=True, index=True)
    timezone: Mapped[str] = mapped_column(String(50), server_default="UTC")
    daily_calorie_goal: Mapped[int] = mapped_column(Integer, server_default="2000")
    language_code: Mapped[str | None] = mapped_column(
        String(10), nullable=True, server_default="en"
    )
    username: Mapped[str | None] = mapped_column(String(255), nullable=True)
    first_name: Mapped[str | None] = mapped_column(String(255), nullable=True)

    weight: Mapped[Optional[float]] = mapped_column(Float)
    height: Mapped[Optional[float]] = mapped_column(Float)
    goal_type: Mapped[Optional[str]] = mapped_column(String(50))
    premium_until: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    daily_calorie_target: Mapped[Optional[int]]
    protein_target: Mapped[Optional[int]]
    fat_target: Mapped[Optional[int]]
    carb_target: Mapped[Optional[int]]

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    meals: Mapped[List["Meal"]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )

    @property
    def is_premium(self) -> bool:
        if not self.premium_until:
            return False
        return self.premium_until > datetime.now(timezone.utc)


class Product(Base):
    __tablename__ = "products"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(255))
    brand: Mapped[Optional[str]] = mapped_column(String(100))
    barcode: Mapped[Optional[str]] = mapped_column(
        String(50), unique=True, index=True, nullable=True
    )

    calories_per_100g: Mapped[float]
    protein_per_100g: Mapped[float]
    fat_per_100g: Mapped[float]
    carbs_per_100g: Mapped[float]
    # Розширені нутрієнти для детермінованого розрахунку калорій
    fiber_per_100g: Mapped[float] = mapped_column(Float, server_default="0.0")
    alcohol_per_100g: Mapped[float] = mapped_column(Float, server_default="0.0")

    default_weight: Mapped[float] = mapped_column(Float, server_default="100.0")
    source: Mapped[str] = mapped_column(String(50))
    confidence_score: Mapped[float] = mapped_column(Float, server_default="1.0")

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


class Meal(Base):
    __tablename__ = "meals"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    date: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), index=True
    )

    total_calories: Mapped[float] = mapped_column(Float, server_default="0.0")
    total_protein: Mapped[float] = mapped_column(Float, server_default="0.0")
    total_fat: Mapped[float] = mapped_column(Float, server_default="0.0")
    total_carbs: Mapped[float] = mapped_column(Float, server_default="0.0")

    user: Mapped["UserModel"] = relationship(back_populates="meals")
    items: Mapped[List["MealItem"]] = relationship(
        back_populates="meal", cascade="all, delete-orphan"
    )


class MealItem(Base):
    __tablename__ = "meal_items"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    meal_id: Mapped[int] = mapped_column(
        ForeignKey("meals.id", ondelete="CASCADE"), index=True
    )
    product_id: Mapped[int] = mapped_column(
        ForeignKey("products.id", ondelete="SET NULL"), nullable=True
    )

    food_name: Mapped[str] = mapped_column(String(255))
    grams: Mapped[float]

    calculated_calories: Mapped[float]
    calculated_protein: Mapped[float]
    calculated_fat: Mapped[float]
    calculated_carbs: Mapped[float]
    # Зберігаємо розширені нутрієнти для майбутньої аналітики
    calculated_fiber: Mapped[float] = mapped_column(Float, server_default="0.0")
    calculated_alcohol: Mapped[float] = mapped_column(Float, server_default="0.0")

    meal: Mapped["Meal"] = relationship(back_populates="items")
