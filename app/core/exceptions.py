class DomainError(Exception):
    """
    Base class for business-logic errors.

    Handlers catch DomainError and convert str(error) to an i18n key:
    error-{str(error)} → error-access_denied, error-item_not_found, etc.
    """

    pass


class RecognitionFailedError(DomainError):
    """Raised when product recognition from text or photo fails."""

    pass


class BarcodeNotFoundError(DomainError):
    """Raised when a barcode is not found in the local DB or OpenFoodFacts."""

    pass


class AccessDeniedError(DomainError):
    """
    Raised when a user attempts to access another user's resource (IDOR protection).

    Applies to: deleting/editing another user's MealItem, viewing another user's Meal.
    """

    def __init__(self, resource: str = "resource"):
        super().__init__("access_denied")
        self.resource = resource


class ItemNotFoundError(DomainError):
    """Raised when a MealItem with the given ID does not exist."""

    def __init__(self, item_id: int | None = None):
        super().__init__("item_not_found")
        self.item_id = item_id


class MealNotFoundError(DomainError):
    """Raised when a Meal with the given ID does not exist."""

    def __init__(self, meal_id: int | None = None):
        super().__init__("meal_not_found")
        self.meal_id = meal_id


class UserNotFoundError(DomainError):
    """Raised when a user with the given telegram_id does not exist."""

    def __init__(self, telegram_id: int | None = None):
        super().__init__("user_not_found")
        self.telegram_id = telegram_id
