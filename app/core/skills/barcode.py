import io
from typing import Optional

import zxingcpp
from PIL import Image


def detect_barcode(image_bytes: bytes) -> Optional[str]:
    """
    Скіл: Аналізує зображення на наявність штрих-коду за допомогою zxing-cpp.
    Повертає рядок зі штрих-кодом або None.
    """
    try:
        # Завантажуємо зображення з байтів (в пам'яті)
        image = Image.open(io.BytesIO(image_bytes))

        # Шукаємо штрих-коди на зображенні
        results = zxingcpp.read_barcodes(image)

        if results:
            # Повертаємо текст першого знайденого штрих-коду
            return results[0].text

        return None

    except Exception as e:
        # Пізніше замінимо на нормальний логер
        print(f"Помилка при зчитуванні штрих-коду через zxing-cpp: {e}")
        return None
