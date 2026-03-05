import re

import nltk
import pymorphy3
from nltk.stem import WordNetLemmatizer

# Синхронно завантажуємо словники NLTK при першому імпорті модуля,
# щоб не блокувати асинхронний цикл подій пізніше.
try:
    nltk.data.find("corpora/wordnet")
except LookupError:
    nltk.download("wordnet")
    # omw-1.4 потрібен для нових версій wordnet
    nltk.download("omw-1.4")


class TextNormalizer:
    """
    Відповідає за лематизацію (зведення слів до початкової форми).
    Працює з українською (через pymorphy3) та англійською (через nltk).
    """

    def __init__(self):
        # lang='uk' автоматично підтягне словники з pymorphy3-dicts-uk
        self.morph_uk = pymorphy3.MorphAnalyzer(lang="uk")
        self.lemmatizer_en = WordNetLemmatizer()

    def normalize(self, text: str) -> str:
        """Перетворює 'смаженої курки' -> 'смажений курка', 'apples' -> 'apple'."""
        words = text.lower().split()
        normalized_words = []

        for word in words:
            # Перевіряємо, чи слово містить кирилицю (українська)
            if re.search(r"[а-яїієґ]", word):
                # parse повертає список розборів, беремо найбільш ймовірний [0]
                parsed = self.morph_uk.parse(word)[0]
                # normal_form - це називний відмінок, однина
                normalized_words.append(parsed.normal_form)

            # Перевіряємо, чи слово містить латиницю (англійська)
            elif re.search(r"[a-z]", word):
                # Лематизуємо англійське слово
                normalized_words.append(self.lemmatizer_en.lemmatize(word))

            else:
                # Якщо це цифри або спецсимволи (хоча ми їх вже мали б відфільтрувати)
                normalized_words.append(word)

        return " ".join(normalized_words)


# Створюємо єдиний (синглтон) екземпляр нормалізатора для перевикористання,
# оскільки ініціалізація словників — це "важка" операція.
normalizer = TextNormalizer()
