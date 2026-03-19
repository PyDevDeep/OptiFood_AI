import pytest

from app.infrastructure.cache.fuzzy_index import FuzzyProductIndex


class TestFuzzyProductIndex:
    @pytest.fixture(autouse=True)
    def setup_teardown(self):
        """Очищує In-Memory кеш перед і після кожного тесту."""
        FuzzyProductIndex._index = {}
        yield
        FuzzyProductIndex._index = {}

    def test_search_exact_match(self):
        """Перевіряє 100% точний збіг."""
        # Наповнюємо словник напряму, імітуючи завантаження з БД
        FuzzyProductIndex._index = {10: "гречка варена"}

        result = FuzzyProductIndex.search("гречка варена")
        assert result == 10

    def test_search_fuzzy_match_above_threshold(self):
        """Перевіряє нечіткий збіг вище порогу (наприклад, друкарська помилка)."""
        FuzzyProductIndex._index = {42: "капуста квашена"}

        # "Капуст квашена" - друкарська помилка, але score буде > 85
        result = FuzzyProductIndex.search("капуст квашена")
        assert result == 42

    def test_search_fuzzy_match_below_threshold(self):
        """Перевіряє жорстке відхилення, якщо збіг гірший за ліміт (85%)."""
        FuzzyProductIndex._index = {99: "сосиски філейні"}

        # "Сосиски дитячі" - має спільне слово, але загальний score < 85
        result = FuzzyProductIndex.search("сосиски дитячі")

        # Має повернути None, щоб пайплайн пішов шукати у Векторну БД
        assert result is None

    def test_search_empty_index(self):
        """Перевіряє безпечну поведінку при порожньому індексі (на старті сервера)."""
        assert FuzzyProductIndex.search("яблуко") is None
