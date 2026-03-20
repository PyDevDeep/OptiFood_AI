import pytest

from app.infrastructure.cache.fuzzy_index import FuzzyProductIndex


class TestFuzzyProductIndex:
    @pytest.fixture
    def fuzzy_index(self):
        """Створюємо ізольований екземпляр для кожного тесту."""
        return FuzzyProductIndex(threshold=85.0)

    def test_search_exact_match(self, fuzzy_index):
        """Перевіряє 100% точний збіг."""
        fuzzy_index._index = {10: "гречка варена"}
        result = fuzzy_index.search("гречка варена")
        assert result == 10

    def test_search_fuzzy_match_above_threshold(self, fuzzy_index):
        """Перевіряє нечіткий збіг вище порогу."""
        fuzzy_index._index = {42: "капуста квашена"}
        result = fuzzy_index.search("капуст квашена")
        assert result == 42

    def test_search_fuzzy_match_below_threshold(self, fuzzy_index):
        """Перевіряє жорстке відхилення, якщо збіг гірший за ліміт."""
        fuzzy_index._index = {99: "сосиски філейні"}
        result = fuzzy_index.search("сосиски дитячі")
        assert result is None

    def test_search_empty_index(self, fuzzy_index):
        """Перевіряє безпечну поведінку при порожньому індексі."""
        assert fuzzy_index.search("яблуко") is None
