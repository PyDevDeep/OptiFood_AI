class DomainError(Exception):
    """
    Базовий клас для бізнес-помилок.

    Хендлери перехоплюють DomainError і конвертують str(error) в i18n ключ:
    error-{str(error)} → error-access_denied, error-item_not_found, etc.
    """

    pass


class RecognitionFailedError(DomainError):
    """Не вдалося розпізнати продукт за текстом/фото."""

    pass


class BarcodeNotFoundError(DomainError):
    """Штрихкод не знайдено в локальній БД або OpenFoodFacts."""

    pass


# ==========================================
# NEW: Помилки доступу та пошуку (IDOR захист)
# ==========================================


class AccessDeniedError(DomainError):
    """
    Користувач намагається отримати доступ до чужого ресурсу.

    Використовується для IDOR-захисту:
    - Видалення/редагування чужого MealItem
    - Перегляд чужого Meal
    """

    def __init__(self, resource: str = "resource"):
        super().__init__("access_denied")
        self.resource = resource


class ItemNotFoundError(DomainError):
    """MealItem з вказаним ID не існує."""

    def __init__(self, item_id: int | None = None):
        super().__init__("item_not_found")
        self.item_id = item_id


class MealNotFoundError(DomainError):
    """Meal з вказаним ID не існує."""

    def __init__(self, meal_id: int | None = None):
        super().__init__("meal_not_found")
        self.meal_id = meal_id


class UserNotFoundError(DomainError):
    """Користувач з вказаним telegram_id не існує."""

    def __init__(self, telegram_id: int | None = None):
        super().__init__("user_not_found")
        self.telegram_id = telegram_id
