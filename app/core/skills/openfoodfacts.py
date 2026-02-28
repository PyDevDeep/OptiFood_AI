from typing import Any, Dict, Optional

import aiohttp


async def fetch_from_openfoodfacts(barcode: str) -> Optional[Dict[str, Any]]:
    """
    Скіл: Шукає продукт за штрих-кодом у базі OpenFoodFacts.
    Повертає словник з макросами або None, якщо продукт не знайдено.
    """
    url = f"https://world.openfoodfacts.org/api/v0/product/{barcode}.json"

    try:
        # Відкриваємо асинхронну сесію для HTTP-запиту
        async with aiohttp.ClientSession() as session:
            async with session.get(url) as response:
                # Перевіряємо, чи сервер відповів успішно
                if response.status != 200:
                    return None

                data = await response.json()

                # OpenFoodFacts повертає status = 1, якщо продукт знайдено
                if data.get("status") != 1:
                    return None

                product_data = data.get("product", {})
                nutriments = product_data.get("nutriments", {})

               # Шукаємо вагу продукту (зазвичай в API це поле product_quantity у грамах)
                default_weight = product_data.get("product_quantity")
                if not default_weight:
                    # Іноді вага лежить у текстовому полі quantity (наприклад "50 g")
                    # Тут можна зробити складніший парсинг, але поки беремо хоча б щось
                    default_weight = 100.0 # Якщо ваги немає, за замовчуванням ставимо 100г
                
                # Формуємо і повертаємо стандартизований словник
                return {
                    "name": product_data.get("product_name", "Невідомий продукт"),
                    "brand": product_data.get("brands", "Невідомий бренд"),
                    "calories_per_100g": nutriments.get("energy-kcal_100g", 0.0),
                    "protein_per_100g": nutriments.get("proteins_100g", 0.0),
                    "fat_per_100g": nutriments.get("fat_100g", 0.0),
                    "carbs_per_100g": nutriments.get("carbohydrates_100g", 0.0),
                    "default_weight": float(default_weight), # ДОДАЛИ ЦЕ ПОЛЕ
                    "source": "openfoodfacts"
                }

    except Exception as e:
        print(f"Помилка при запиті до OpenFoodFacts: {e}")
        return None
