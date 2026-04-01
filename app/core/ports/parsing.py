from abc import ABC, abstractmethod
from typing import Any


class IParsingRuleProvider(ABC):
    """Abstract contract for retrieving locale-specific parsing rules."""

    @abstractmethod
    def get_rules(self, locale: str) -> dict[str, Any]:
        """Return the parsing rule dictionary for the given locale."""
        pass
