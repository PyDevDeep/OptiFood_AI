import os
import re
from pathlib import Path


def get_keys_from_code():
    """Шукає ключі в Python-коді через Regex."""
    keys = set()
    # Паттерн для i18n.get("key") або _get("key")
    pattern = re.compile(r'(?:i18n|_get|safe_get)\.get\([\'"]([a-zA-Z0-9_-]+)[\'"]')
    for root, _, files in os.walk("app"):
        for file in files:
            if file.endswith(".py"):
                content = Path(os.path.join(root, file)).read_text(encoding="utf-8")
                keys.update(pattern.findall(content))
    return keys


def get_keys_from_ftl(locale):
    """Шукає ключі у Fluent файлах."""
    path = Path(f"app/locales/{locale}/LC_MESSAGES/messages.ftl")
    if not path.exists():
        return set()
    content = path.read_text(encoding="utf-8")
    return set(re.findall(r"^([a-zA-Z0-9_-]+)\s*=", content, re.MULTILINE))


def validate():
    code_keys = get_keys_from_code()
    # Автоматично беремо всі папки з app/locales
    locales_dir = Path("app/locales")
    locales = [d.name for d in locales_dir.iterdir() if d.is_dir()]

    missing_total = False
    for lang in locales:
        ftl_keys = get_keys_from_ftl(lang)
        diff = code_keys - ftl_keys
        if diff:
            print(f"❌ Missing keys in '{lang}': {diff}")
            missing_total = True
        else:
            print(f"✅ Locale '{lang}' is fully synchronized.")

    if missing_total:
        print("\nFATAL: i18n validation failed.")
        exit(1)
    exit(0)


if __name__ == "__main__":
    validate()
