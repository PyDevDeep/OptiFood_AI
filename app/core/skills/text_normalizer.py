import re

import nltk
import pymorphy3
from nltk.stem import WordNetLemmatizer

from app.config import settings


class TextNormalizer:
    """
    Відповідає за лематизацію (зведення слів до початкової форми).
    Використовує ліниве завантаження (Lazy Loading) словників, щоб не блокувати Event Loop при старті.
    """

    def __init__(self):
        self._morph_uk = None
        self._lemmatizer_en = None
        self._nltk_downloaded = False

    def _get_morph_uk(self) -> pymorphy3.MorphAnalyzer:
        """Лінива ініціалізація українського аналізатора."""
        if self._morph_uk is None:
            self._morph_uk = pymorphy3.MorphAnalyzer(lang="uk")
        return self._morph_uk

    def _get_lemmatizer_en(self) -> WordNetLemmatizer:
        """Лінива ініціалізація англійського лематизатора та завантаження NLTK."""
        if not self._nltk_downloaded:
            try:
                nltk.data.find("corpora/wordnet")
            except LookupError:
                nltk.download("wordnet", quiet=True)
                nltk.download("omw-1.4", quiet=True)
            self._nltk_downloaded = True

        if self._lemmatizer_en is None:
            self._lemmatizer_en = WordNetLemmatizer()
        return self._lemmatizer_en

    def normalize(self, text: str, locale: str = settings.DEFAULT_LOCALE) -> str:
        """Нормалізує текст відповідно до вказаної мови (locale)."""
        words = text.lower().split()
        normalized_words = []

        for word in words:
            # Очищаємо від пунктуації перед лематизацією
            clean_word = re.sub(r"[^\w\s]", "", word)
            if not clean_word:
                continue

            # Логіка нормалізації залежить від переданої локалі
            if locale == "uk":
                parsed = self._get_morph_uk().parse(clean_word)[0]
                normalized_words.append(parsed.normal_form)
            elif locale == "en":
                normalized_words.append(self._get_lemmatizer_en().lemmatize(clean_word))
            else:
                # Fallback для інших мов: просто залишаємо очищене слово
                normalized_words.append(clean_word)

        return " ".join(normalized_words)


# Створюємо єдиний (синглтон) екземпляр нормалізатора
normalizer = TextNormalizer()
