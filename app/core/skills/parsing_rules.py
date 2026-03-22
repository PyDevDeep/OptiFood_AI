import json
from pathlib import Path
from typing import Dict, Any


class ParsingRuleLoader:
    """Завантажувач мовних правил для парсера з кешуванням у пам'яті."""

    _cache: Dict[str, Dict[str, Any]] = {}

    @classmethod
    def get_rules(cls, locale: str) -> Dict[str, Any]:
        if locale in cls._cache:
            return cls._cache[locale]

        path = Path(f"app/locales/{locale}/parsing_rules.json")

        # Fallback на англійську, якщо для нової локалі ще не створили JSON
        if not path.exists():
            path = Path("app/locales/en/parsing_rules.json")

        with open(path, "r", encoding="utf-8") as f:
            cls._cache[locale] = json.load(f)

        return cls._cache[locale]
