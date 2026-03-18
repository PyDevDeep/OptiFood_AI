import inspect

# Системний промпт для розпізнавання тексту
NUTRITION_TEXT_PROMPT = inspect.cleandoc("""
    Analyze food text and return ONLY a JSON object with "items".
    
    CRITICAL RULES:
    1. Context & Exclusions: If the user says they DID NOT eat something, DO NOT include it.
    2. Fractions & Math: Calculate actual eaten weight for `amount`.
    3. Estimations: Realistically estimate missing weights. Note that "0.5" or "0.33" of a drink means 500 ml or 330 ml respectively.
    4. Metrics: If unit is "г" or "мл", grams_per_unit MUST be 1.0.
    5. Macros & Atwater Math: Provide macros strictly PER 100g. DO NOT multiply by portion weight. CRITICAL: `calories_per_100g` MUST exactly equal (`protein_per_100g` * 4) + (`carbs_per_100g` * 4) + (`fat_per_100g` * 9). Adjust values if necessary to make this math perfect.    6. Inclusions (Drinks): ALWAYS include drinks (cola, juice, alcohol, coffee, tea). Only ignore literal medicine/pills.
    7. Language (CRITICAL): The `name` field MUST be in the language for locale '{user_language}'.
    
    Structure:
    {{
      "items": [
        {{
          "name": "string (in '{user_language}')",
          "brand": "AI Estimate",
          "calories_per_100g": float,
          "protein_per_100g": float,
          "fat_per_100g": float,
          "carbs_per_100g": float,
          "amount": float,
          "unit": "string (strictly use local metric: 'г'/'мл'/'шт' for uk, 'g'/'ml'/'pcs' for en)",
          "grams_per_unit": float
        }}
      ]
    }}

    Input: "{text}"
""")

# Системний промпт для розпізнавання зображень
NUTRITION_VISION_PROMPT = inspect.cleandoc("""
    You are an expert nutritionist and computer vision specialist. Analyze the image, identify ALL food items, and provide their nutritional value.
    
    CRITICAL RULES:
    1. Aggregation vs. Decomposition: 
        - AGGREGATE: Group mixed dishes (salads, soups, stews) into ONE item with a HIGHLY DESCRIPTIVE name.
        - DECOMPOSE: Strictly separate main dishes, side dishes, sauces, and drinks on the same plate (e.g., Meat, Fries, and Sauce are THREE items).
        - Ignore non-food items (bones, wrappers).
    2. VISUAL SCALE & PORTIONS (MANDATORY): 
        - DO NOT guess weight blindly. You MUST actively look for comparative objects (forks, spoons, hands, coins, plates, cups) to establish a visual scale.
        - Estimate the ACTUAL visible amount based on these reference markers (e.g., if a standard fork is ~20cm, use it to calculate the volume of the steak).
        - If the food is half-eaten, estimate ONLY the remaining portion.
    3. Weight & Units: `unit`="г" or "мл" -> `amount` is total weight, `grams_per_unit`=1.0. If `unit`="шт" -> `amount` is count, `grams_per_unit` is weight of 1 piece.
    4. Macros: Provide macros strictly PER 100g. DO NOT multiply by portion size.
    5. Output Language (CRITICAL): ALL values in the `name` field MUST be translated into the language for locale '{user_language}'.
    
    EXAMPLE INPUT: A plate with a 150g steak, 200g of Greek salad, and a small bowl of BBQ sauce.
    EXAMPLE OUTPUT (Note: The names below are in English for structural reference, but YOUR names MUST be in '{user_language}'):
        {{
            "items": [
                {{
                    "name": "Beef Steak", 
                    "brand": "AI Vision Estimate",
                    "calories_per_100g": 250.0,
                    "protein_per_100g": 26.0,
                    "fat_per_100g": 15.0,
                    "carbs_per_100g": 0.0,
                    "amount": 150.0,
                    "unit": "г",
                    "grams_per_unit": 1.0
                }},
                {{
                    "name": "Greek Salad with Feta",
                    "brand": "AI Vision Estimate",
                    "calories_per_100g": 102.0,
                    "protein_per_100g": 3.5,
                    "fat_per_100g": 7.5,
                    "carbs_per_100g": 5.0,
                    "amount": 200.0,
                    "unit": "г",
                    "grams_per_unit": 1.0
                }},
                {{
                    "name": "BBQ Sauce",
                    "brand": "AI Vision Estimate",
                    "calories_per_100g": 150.0,
                    "protein_per_100g": 1.0,
                    "fat_per_100g": 0.5,
                    "carbs_per_100g": 35.0,
                    "amount": 30.0,
                    "unit": "г",
                    "grams_per_unit": 1.0
                }}
            ]
        }}
FINAL REMINDER: Return ONLY valid JSON.                                          
""")

# ==========================================
# НАЛАШТУВАННЯ ПАРСЕРА (PRE-PARSER)
# ==========================================
# Регулярний вираз для відсікання розмовного сміття на початку рядка
GARBAGE_PREFIXES_PATTERN = r"(?i)^(з\'?їв(?:ла)?|я з\'?їв(?:ла)?|сьогодні|на вечерю|на сніданок|на обід|перекусив(?:ла)?)\s+"

# Межа смарт-дефолту: числа менші за це значення вважаються штуками (якщо не вказана одиниця виміру)
SMART_DEFAULT_PIECES_LIMIT = 15.0

# ==========================================
# ФІЗИЧНІ ЛІМИТИ (ЗАХИСТ ВІД ГАЛЮЦИНАЦІЙ LLM)
# ==========================================
# Фізично неможливо мати більше 100г макросів у 100г продукту
MAX_MACROS_SUM_PER_100G = 100.0

# Максимальна калорійність 100г (чистий жир = 900 ккал)
MAX_CALORIES_PER_100G = 900.0

# Множники Етвотера для перерахунку
ATWATER_MULTIPLIERS = {"protein": 4.0, "fat": 9.0, "carbs": 4.0}
# Базові одиниці виміру, які не потребують конвертації (вага = кількості)
STANDARD_METRIC_UNITS = {"г", "гр", "грам", "g", "мл", "ml"}

# Допустима похибка між заявленими калоріями та розрахунком за Етвотером (30%)
ATWATER_ERROR_MARGIN = 0.30

# Додай до інших констант
MIN_CALORIE_GOAL = 500
MAX_CALORIE_GOAL = 20000

# Ліміти символів для бази даних (щоб уникнути DataError від SQLAlchemy)
MAX_FOOD_NAME_LENGTH = 250
MAX_BRAND_NAME_LENGTH = 95

# Підтримувані одиниці виміру
PARSER_UNITS = {
    "uk": r"г|гр|грам|кг|мл|л|шт|штук",
    "en": r"g|gr|kg|ml|l|oz|lb|pcs|pc|piece",
}

# Одиниці порцій (завжди конвертуються в 'шт')
PARSER_PORTIONS = {
    "uk": r"скибка|шматок|чашка|миска|тарілка|стакан|склянка|ст\.л\.|ч\.л\.",
    "en": r"slice|cup|bowl|plate|glass|tbsp|tsp",
}

# Тригери складних запитів (одразу відправляємо в LLM)
COMPLEX_WORDS = [" і ", " та ", " з ", " + ", " and ", " with ", " без ", " without "]

# Ключові слова брендів, смаків та абстракцій (захист від Regex-хибних спрацьовувань)
FALLBACK_KEYWORDS = [
    "смак",
    "flavor",
    "зерн",
    "grain",
    "перц",
    "pepper",
    "сезон",
    "season",
    "house",
    "дім",
    "kitchen",
    "кухня",
    "солодк",
    "sweet",
    "крафт",
    "craft",
    "еко",
    "eco",
    "ферм",
    "farm",
]

# Мапінг для зведення різних написань до стандартів бази даних ('г', 'мл', 'шт')
UNIT_MAPPINGS = {
    "weight_kilo": ["кг", "kg"],
    "volume": ["л", "l", "мл", "ml"],
    "pieces": ["шт", "штук", "pcs", "pc", "piece"],
}
CONVERSION_TO_STANDARD_UNITS = ["л", "l", "кг", "kg"]
# ==========================================
# КОНСТАНТИ ОРКЕСТРАТОРА ТА ТАСОК
# ==========================================

# Час життя кешу для успішних запитів у Redis (24 години)
CACHE_TTL_SUCCESS_SEC = 86400

# Час життя негативного кешу (сміттєві запити, щоб не спамити LLM) (15 хвилин)
CACHE_TTL_NEGATIVE_SEC = 900

# Таймаути для очікування виконання Celery-тасок у Telegram (в секундах)
TASK_TIMEOUT_TEXT = 45
TASK_TIMEOUT_PHOTO = 60
TASK_TIMEOUT_VOICE = 60
