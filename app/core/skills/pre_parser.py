import re

class FastPreParser:
    """
    Level 1 AI Pipeline: Швидкий парсер на базі регулярних виразів.
    Відділяє грами від назви продукту. Працює з 0 токенів.
    """

    @staticmethod
    def parse_simple_query(text: str) -> dict | None:
        text = text.lower().strip()
        
        # Захист: Якщо в тексті більше одного числа (наприклад, "100г курки і 50г рису")
        # або є розділові знаки/сполучники — це складна страва, делегуємо її LLM.
        if len(re.findall(r'\d+(?:[.,]\d+)?', text)) > 1 or any(word in text for word in [' і ', ' та ', ',', ' з ']):
            return None
            
        # Шукаємо патерни типу "100г", "150 гр", "200 мл"
        match = re.search(r"(\d+(?:[.,]\d+)?)\s*(г|гр|грам|мл)", text)
        if not match:
            return None
            
        amount = float(match.group(1).replace(',', '.'))
        
        # Вирізаємо знайдену вагу з тексту, залишаючи тільки назву продукту
        raw_name = text.replace(match.group(0), "").strip()
        
        # Очищаємо назву від зайвих символів (залишаємо тільки літери)
        clean_name = re.sub(r"[^\w\s]", "", raw_name).strip()
        
        if len(clean_name) < 2:
            return None
            
        return {
            "food_name": clean_name,
            "amount": amount,
            "unit": "г" # Для MVP уніфікуємо мл та грами в єдину логіку
        }