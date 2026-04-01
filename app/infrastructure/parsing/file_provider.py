import json
from pathlib import Path
from typing import Any

from app.core.ports.parsing import IParsingRuleProvider


class FileParsingRuleProvider(IParsingRuleProvider):
    """Filesystem-backed implementation of IParsingRuleProvider with an in-process cache."""

    def __init__(self, base_path: str = "app/locales") -> None:
        self.base_path = Path(base_path)
        self._cache: dict[str, dict[str, Any]] = {}

    def get_rules(self, locale: str) -> dict[str, Any]:
        if locale in self._cache:
            return self._cache[locale]

        path = self.base_path / locale / "parsing_rules.json"

        # Fallback to English if locale-specific rules don't exist
        if not path.exists():
            path = self.base_path / "en" / "parsing_rules.json"

        with open(path, "r", encoding="utf-8") as f:
            self._cache[locale] = json.load(f)

        return self._cache[locale]
