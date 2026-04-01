import pytest

from app.core.exceptions import (
    AccessDeniedError,
    BarcodeNotFoundError,
    DomainError,
    ItemNotFoundError,
    MealNotFoundError,
    RecognitionFailedError,
    UserNotFoundError,
)


class TestExceptions:
    def test_domain_error_str(self):
        err = DomainError("some_key")
        assert str(err) == "some_key"

    def test_recognition_failed_error_is_domain_error(self):
        err = RecognitionFailedError("recognition-failed")
        assert isinstance(err, DomainError)
        assert str(err) == "recognition-failed"

    def test_barcode_not_found_is_domain_error(self):
        err = BarcodeNotFoundError("barcode_not_found")
        assert isinstance(err, DomainError)

    def test_access_denied_error_default(self):
        err = AccessDeniedError()
        assert str(err) == "access_denied"
        assert err.resource == "resource"

    def test_access_denied_error_custom_resource(self):
        err = AccessDeniedError("meal_item")
        assert err.resource == "meal_item"
        assert str(err) == "access_denied"

    def test_item_not_found_error_default(self):
        err = ItemNotFoundError()
        assert str(err) == "item_not_found"
        assert err.item_id is None

    def test_item_not_found_error_with_id(self):
        err = ItemNotFoundError(item_id=42)
        assert err.item_id == 42
        assert str(err) == "item_not_found"

    def test_meal_not_found_error_default(self):
        err = MealNotFoundError()
        assert str(err) == "meal_not_found"
        assert err.meal_id is None

    def test_meal_not_found_error_with_id(self):
        err = MealNotFoundError(meal_id=7)
        assert err.meal_id == 7

    def test_user_not_found_error_default(self):
        err = UserNotFoundError()
        assert str(err) == "user_not_found"
        assert err.telegram_id is None

    def test_user_not_found_error_with_id(self):
        err = UserNotFoundError(telegram_id=123456)
        assert err.telegram_id == 123456
