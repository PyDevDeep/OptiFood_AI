import os
import re
from pathlib import Path

# Конфігурація шляхів відносно кореня проекту
BASE_DIR = Path(__file__).resolve().parent.parent
APP_DIR = BASE_DIR / "app"
LOCALES_DIR = APP_DIR / "locales"

def get_keys_from_code():
    """Шукає ключі в Python-коді через покращений Regex."""
    keys = set()
    # Новий паттерн: 
    # 1. (?:i18n|safe_get)\.get\(  -> для i18n.get() та safe_get.get()
    # 2. |                         -> АБО
    # 3. _get\(                    -> для прямого виклику _get()
    pattern = re.compile(r'(?:(?:i18n|safe_get)\.get|_get)\(\s*[\'"]([a-zA-Z0-9_-]+)[\'"]\s*\)')
    
    for file in APP_DIR.rglob("*.py"):
        try:
            content = file.read_text(encoding="utf-8")
            found = pattern.findall(content)
            keys.update(found)
        except Exception as e:
            print(f"⚠️ Помилка читання {file}: {e}")
    return keys

def get_keys_from_ftl(locale):
    path = LOCALES_DIR / locale / "LC_MESSAGES" / "messages.ftl"
    if not path.exists():
        return set()
    content = path.read_text(encoding="utf-8")
    # Шукаємо ключі на початку рядка
    return set(re.findall(r"^([a-zA-Z0-9_-]+)\s*=", content, re.MULTILINE))

def validate():
    code_keys = get_keys_from_code()
    if not LOCALES_DIR.exists():
        print(f"❌ Директорія локалей не знайдена: {LOCALES_DIR}")
        exit(1)

    locales = [d.name for d in LOCALES_DIR.iterdir() if d.is_dir()]
    
    missing_report = {}
    for lang in locales:
        ftl_keys = get_keys_from_ftl(lang)
        diff = code_keys - ftl_keys
        if diff:
            missing_report[lang] = diff
            print(f"❌ Missing in '{lang}': {diff}")
        else:
            print(f"✅ '{lang}' is OK.")

    return missing_report

if __name__ == "__main__":
    report = validate()
    if report:
        print("\nFATAL: i18n validation failed.")
        exit(1)
    exit(0)