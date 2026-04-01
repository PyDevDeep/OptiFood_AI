from app.core.skills.text_normalizer import TextNormalizer


class TestTextNormalizer:
    def test_normalize_uk(self):
        normalizer = TextNormalizer()
        result = normalizer.normalize("курки", locale="uk")
        assert isinstance(result, str)
        assert len(result) > 0

    def test_normalize_en_lemmatizes(self):
        normalizer = TextNormalizer()
        result = normalizer.normalize("apples", locale="en")
        assert result == "apple"

    def test_normalize_fallback_locale_returns_clean_word(self):
        normalizer = TextNormalizer()
        result = normalizer.normalize("pomme", locale="fr")
        assert result == "pomme"

    def test_normalize_skips_punctuation_only_word(self):
        normalizer = TextNormalizer()
        # "!!!" після re.sub стає "", має бути пропущено
        result = normalizer.normalize("курка !!!", locale="uk")
        assert "!!!" not in result

    def test_normalize_empty_string(self):
        normalizer = TextNormalizer()
        result = normalizer.normalize("", locale="uk")
        assert result == ""

    def test_normalize_multi_word_en(self):
        normalizer = TextNormalizer()
        result = normalizer.normalize("running dogs", locale="en")
        assert "run" in result or "running" in result
        assert "dog" in result
