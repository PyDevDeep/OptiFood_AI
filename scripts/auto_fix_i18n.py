import json
from pathlib import Path
from check_i18n import validate  # Твій валідатор

# Шляхи
BASE_DIR = Path(__file__).resolve().parent.parent
JSON_PATH = Path(__file__).parent / "translations.json"
LOCALES_DIR = BASE_DIR / "app" / "locales"

def fix():
    # 1. Отримуємо список ключів, яких реально не вистачає у файлах
    missing_keys_report = validate()
    
    if not missing_keys_report:
        print("✅ Усі локалі синхронізовані. Робити нічого.")
        return

    # 2. Читаємо базу перекладів
    if not JSON_PATH.exists():
        print(f"❌ КРИТИЧНА ПОМИЛКА: Файл {JSON_PATH} не знайдено.")
        return

    with open(JSON_PATH, "r", encoding="utf-8") as f:
        try:
            db = json.load(f)
        except json.JSONDecodeError as e:
            print(f"❌ ПОМИЛКА JSON: Невірний формат у translations.json: {e}")
            return

    # 3. Додаємо лише існуючі переклади
    for lang, keys in missing_keys_report.items():
        ftl_path = LOCALES_DIR / lang / "LC_MESSAGES" / "messages.ftl"
        new_entries = []

        for key in keys:
            # Беремо ТІЛЬКИ конкретну мову. Жодних fallback на 'en'.
            translation = db.get(key, {}).get(lang)
            
            if translation:
                # Форматування під Fluent (відступ для багаторядкових значень)
                formatted_val = translation.replace("\n", "\n    ")
                new_entries.append(f"{key} = {formatted_val}")
            else:
                print(f"⚠️ [SKIPPED] У JSON немає перекладу для '{key}' мовою '{lang}'.")

        if new_entries:
            # Додаємо записи у файл
            with open(ftl_path, "a", encoding="utf-8") as f:
                # Гарантуємо відступ від попереднього контенту
                f.write("\n" + "\n\n".join(new_entries) + "\n")
            print(f"🛠️ [{lang}] Додано ключів: {len(new_entries)}.")
        else:
            print(f"ℹ️ [{lang}] Нових перекладів не додано (відсутні в JSON).")

if __name__ == "__main__":
    fix()