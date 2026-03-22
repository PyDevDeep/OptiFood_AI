import json
from pathlib import Path

from app.core.ports.parsing import IParsingRuleProvider


class FileParsingRuleProvider(IParsingRuleProvider):
    """Реалізація провайдера правил, що читає їх з файлової системи."""

    def __init__(self, base_path: str = "app/locales"):
        self.base_path = Path(base_path)
        self._cache = {}

    def get_rules(self, locale: str) -> dict:
        if locale in self._cache:
            return self._cache[locale]

        path = self.base_path / locale / "parsing_rules.json"

        # Fallback на англійську
        if not path.exists():
            path = self.base_path / "en" / "parsing_rules.json"

        with open(path, "r", encoding="utf-8") as f:
            self._cache[locale] = json.load(f)

        return self._cache[locale]
