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
# 1. RATE LIMITS ТА КВОТИ (User Management)
# ==========================================
# Антиспам: мінімальний інтервал між повідомленнями (сек)
ANTI_SPAM_RATE_LIMIT = 2.0

# Денні ліміти для Free-користувачів
FREE_TIER_QUOTAS = {
    "text": 50,  # Текстові запити
    "voice": 10,  # Розшифровка голос-в-текст
    "photo": 3,  # Аналіз зображень (найдорожчий токен)
}

# ==========================================
# 2. ТАСКИ ТА КЕШУВАННЯ (Infrastructure)
# ==========================================
# Час життя кешу в Redis (сек)
CACHE_TTL_SUCCESS_SEC = 86400  # 24 години для успішних відповідей
CACHE_TTL_NEGATIVE_SEC = 950  # ~15 хв для "сміттєвих" запитів (захист від повторів)

# Таймаути очікування результату від воркера (сек)
TASK_TIMEOUT_TEXT = 45
TASK_TIMEOUT_PHOTO = 60
TASK_TIMEOUT_VOICE = 60

# ==========================================
# 3. БАЗА ДАНИХ ТА ВАЛІДАЦІЯ (DB Constraints)
# ==========================================
# Обмеження довжини рядків (SQLAlchemy String limits)
MAX_FOOD_NAME_LENGTH = 250
MAX_BRAND_NAME_LENGTH = 95

# Глобальні межі цілей калорійності
MIN_CALORIE_GOAL = 500
MAX_CALORIE_GOAL = 20000

# ==========================================
# 4. ПАРСИНГ ТА NLP (Logic & Patterns)
# ==========================================
# Відсікання розмовного шуму (Case-insensitive)
GARBAGE_PREFIXES_PATTERN = r"(?i)^(з\'?їв(?:ла)?|я з\'?їв(?:ла)?|сьогодні|на вечерю|на сніданок|на обід|перекусив(?:ла)?)\s+"

# Маркери складних запитів для негайного перенаправлення в LLM (минаючи Regex)
COMPLEX_WORDS = [" і ", " та ", " з ", " + ", " and ", " with ", " без ", " without "]

# Ключові слова для захисту від помилкових спрацьовувань Regex-парсера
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

# Смарт-дефолт: якщо юзер ввів "яблуко 2", це 2 шт (якщо менше межі), а не 2 грами
SMART_DEFAULT_PIECES_LIMIT = 15.0
# Маркери крайових випадків та друкарських помилок
FRACTION_EDGE_CASE_PATTERN = (
    r"(?<!\d)[.,]\d+"  # Відловлює дроби без нуля попереду (".5", ",5")
)
TYPO_DOUBLE_LETTERS_PATTERN = r"гг"  # Відловлює помилки типу "500гг"

# ==========================================
# 5. ОДИНИЦІ ВИМІРУ ТА ПОРЦІЇ (Localization)
# ==========================================
# Основні Regex-патерни для виділення одиниць виміру
PARSER_UNITS = {
    "uk": r"г|гр|грам|кг|мл|л|шт|штук",
    "en": r"g|gr|kg|ml|l|oz|lb|pcs|pc|piece",
}

# Складні одиниці (вимагають конвертації в 'шт')
PARSER_PORTIONS = {
    "uk": r"скибка|шматок|чашка|миска|тарілка|стакан|склянка|ст\.л\.|ч\.л\.",
    "en": r"slice|cup|bowl|plate|glass|tbsp|tsp",
}

# Мапінг для уніфікації назв у базі даних
UNIT_MAPPINGS = {
    "weight_kilo": ["кг", "kg"],
    "volume": ["л", "l", "мл", "ml"],
    "pieces": ["шт", "штук", "pcs", "pc", "piece"],
}

# Одиниці, що потребують математичної конвертації (наприклад, x1000)
CONVERSION_TO_STANDARD_UNITS = ["л", "l", "кг", "kg"]

# Метричні одиниці, де вага/об'єм дорівнює кількості (100г = 100 од.)
STANDARD_METRIC_UNITS = {"г", "гр", "грам", "g", "мл", "ml"}

# ==========================================
# 6. БІОФІЗИЧНІ ЛІМІТИ (Anti-Hallucination)
# ==========================================
# Фізичні межі макронутриентів на 100г продукту
MAX_MACROS_SUM_PER_100G = 100.0  # Сума БЖВ не може бути > 100г
MAX_CALORIES_PER_100G = 950.0  # Чистий жир — це максимум (900 ккал)

# Коефіцієнти Етвотера для перевірки енергетичної цінності
ATWATER_MULTIPLIERS = {"protein": 4.0, "fat": 9.0, "carbs": 4.0}

# Допустиме відхилення розрахунку LLM від формули Етвотера (30%)
ATWATER_ERROR_MARGIN = 0.30

# Fuzzy Search (Rapidfuzz)
FUZZY_CACHE_LIMIT = 10000
FUZZY_SEARCH_THRESHOLD = 85.0
