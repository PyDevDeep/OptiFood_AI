from abc import ABC, abstractmethod


class IParsingRuleProvider(ABC):
    """Абстрактний контракт для отримання правил парсингу."""

    @abstractmethod
    def get_rules(self, locale: str) -> dict:
        pass
