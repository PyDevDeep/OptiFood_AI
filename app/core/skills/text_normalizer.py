import re

import nltk  # type: ignore[import-untyped]
import pymorphy3  # type: ignore[import-untyped]
from nltk.stem import WordNetLemmatizer  # type: ignore[import-untyped]

from app.config import settings


class TextNormalizer:
    """
    Lemmatizer (word normalization to base form).
    Uses lazy loading so dictionaries don't block the event loop at startup.
    """

    def __init__(self):
        self._morph_uk = None
        self._lemmatizer_en = None
        self._nltk_downloaded = False

    def _get_morph_uk(self) -> pymorphy3.MorphAnalyzer:
        """Lazily initialize the Ukrainian morphological analyzer."""
        if self._morph_uk is None:
            self._morph_uk = pymorphy3.MorphAnalyzer(lang="uk")
        return self._morph_uk

    def _get_lemmatizer_en(self) -> WordNetLemmatizer:
        """Lazily initialize the English lemmatizer without downloading at runtime."""
        if self._lemmatizer_en is None:
            self._lemmatizer_en = WordNetLemmatizer()
        return self._lemmatizer_en

    def normalize(self, text: str, locale: str = settings.DEFAULT_LOCALE) -> str:
        """Normalize text according to the given locale."""
        words = text.lower().split()
        normalized_words: list[str] = []

        for word in words:
            # Strip punctuation before lemmatization
            clean_word = re.sub(r"[^\w\s]", "", word)
            if not clean_word:
                continue

            if locale == "uk":
                parsed = self._get_morph_uk().parse(clean_word)[0]
                normalized_words.append(parsed.normal_form)
            elif locale == "en":
                normalized_words.append(self._get_lemmatizer_en().lemmatize(clean_word))
            else:
                # Fallback for other locales: use the cleaned word as-is
                normalized_words.append(clean_word)

        return " ".join(normalized_words)


# Module-level singleton
normalizer = TextNormalizer()
