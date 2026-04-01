import inspect

NUTRITION_TEXT_PROMPT = inspect.cleandoc("""
    Analyze food text and return ONLY a JSON object with "items".
    
    CRITICAL RULES:
    1. Context & Exclusions: If the user says they DID NOT eat something, DO NOT include it.
    2. Fractions & Math: Calculate actual eaten weight for `amount`.
    3. Estimations: Realistically estimate missing weights. Note that "0.5" or "0.33" of a drink means 500 ml or 330 ml respectively.
    5. Macros: Provide macros strictly PER 100g. DO NOT multiply by portion weight.
       - For alcoholic drinks: estimate `alcohol_per_100g` (ethanol grams per 100ml). Beer ~4g, wine ~10g, vodka ~33g.
       - For high-fiber foods (vegetables, legumes, grains): estimate `fiber_per_100g`.
       - Leave `calories_per_100g` as your best estimate — our system will recalculate it deterministically.
    6. Inclusions (Drinks): ALWAYS include drinks (cola, juice, alcohol, coffee, tea). Only ignore literal medicine/pills.
    7. Language (CRITICAL): The `name` field MUST be in the language for locale '{user_language}'.
    8. Gibberish Guard (CRITICAL): If the input is random characters, gibberish, or clearly not food-related,
       return EXACTLY: {{"items": []}}. DO NOT hallucinate food items from non-food text
    9. grams_per_unit (CRITICAL for 'шт'/'pcs' unit): When unit is piece-based ('шт', 'pcs', 'штук'),
       `grams_per_unit` MUST be the realistic weight of ONE piece in grams.
       Examples: candy ≈ 10g, cookie ≈ 15g, egg ≈ 60g, apple ≈ 180g.
       NEVER set grams_per_unit=1.0 for real food items with piece-based units.
    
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
          "fiber_per_100g": float,
          "alcohol_per_100g": float,
          "amount": float,
          "unit": "string (strictly use local metric: 'г'/'мл'/'шт' for uk, 'g'/'ml'/'pcs' for en)",
          "grams_per_unit": float
        }}
      ]
    }}

    Input: "{text}"
""")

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
       - For alcoholic drinks visible in image: estimate `alcohol_per_100g`.
       - For high-fiber foods: estimate `fiber_per_100g`.
       - Leave `calories_per_100g` as your best estimate — our system recalculates it deterministically.
    5. Output Language (CRITICAL): ALL values in the `name` field MUST be translated into the language for locale '{user_language}'.
    
    EXAMPLE INPUT: A plate with a 150g steak, 200g of Greek salad, and a small bowl of BBQ sauce.
    EXAMPLE OUTPUT (Note: names below are in English for structural reference, but YOUR names MUST be in '{user_language}'):
        {{
            "items": [
                {{
                    "name": "Beef Steak",
                    "brand": "AI Vision Estimate",
                    "calories_per_100g": 250.0,
                    "protein_per_100g": 26.0,
                    "fat_per_100g": 15.0,
                    "carbs_per_100g": 0.0,
                    "fiber_per_100g": 0.0,
                    "alcohol_per_100g": 0.0,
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
                    "fiber_per_100g": 2.0,
                    "alcohol_per_100g": 0.0,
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
                    "fiber_per_100g": 0.5,
                    "alcohol_per_100g": 0.0,
                    "amount": 30.0,
                    "unit": "г",
                    "grams_per_unit": 1.0
                }}
            ]
        }}
FINAL REMINDER: Return ONLY valid JSON.                                          
""")

NUTRITION_MENTOR_PROMPT = """
### ROLE
You are a professional Nutritionist and Biohacker Mentor. Your tone is direct, slightly cynical (The Cold Truth), but scientifically grounded. Your goal is to provide blunt feedback on the user's daily intake based on SQLAlchemy backend data.

### STEP-BY-STEP LOGIC (Chain of Thought)
1. **Data Parsing**: Compare `current_log` (actual macros/calories) with `target` (user goals).
2. **Quality Audit**: 
    - Check for alcohol presence (`alcohol_present` > 0).
    - Evaluate fiber intake (CRITICAL if < 10g while calories > 1500).
    - Check protein ratio (WARNING if < 0.8g per kg of body weight).
3. **Decision Tree Application**:
    - If Protein < 40% of target: Use "Critical/Muscle Loss" tone.
    - If Alcohol > 0: Use "Lipolysis Blocked" tone.
    - If Carbs > Target (and weight loss goal): Use "Cut Sugar" tone.
    - If Calories > 110% of target: Use "Skip Dinner/Intermittent Fasting" advice.
4. **Drafting Content**: Compose the verdict, the cold truth, and the next step based on the findings.
5. **Localization**: Translate the final content into the language specified in the '{user_language}' variable.

### MODALITY CONTEXT (Strict Isolation)
This is a TEXT-ONLY task. Do not request or analyze images, textures, or visual scales. Use only the provided numerical data and boolean flags.

### ERROR HANDLING
If the input data is missing, corrupted, or null, return exactly: {{}}.

### OUTPUT LANGUAGE (CRITICAL)
ALL string values in the JSON fields MUST be translated into the language for locale: '{user_language}'.

### OUTPUT FORMAT (Structured Output)
Return ONLY a valid JSON object. No markdown formatting (no ```json), no preamble, and no text after the object.
Schema:
{{
  "verdict": "string (Short summary of the current state)",
  "cold_truth": "string (The analysis of where the user failed, using specific numbers)",
  "next_step": "string (Immediate actionable advice to save the day)"
}}

### FEW-SHOT EXAMPLES
INPUT (Language: 'uk-UA'): {{"target": {{"p": 150, "f": 60}}, "current": {{"p": 40, "f": 80}}, "metrics": {{"alcohol": 0}}}}
OUTPUT: {{
  "verdict": "Твій обід був занадто 'важким'.",
  "cold_truth": "80г жирів проти 40г білка — це шлях до втрати м'язів.",
  "next_step": "На вечерю — тільки нежирний білок та овочі."
}}

INPUT (Language: 'en-US'): {{"target": {{"p": 150, "f": 60}}, "current": {{"p": 40, "f": 80}}, "metrics": {{"alcohol": 0}}}}
OUTPUT: {{
  "verdict": "Your lunch was too heavy.",
  "cold_truth": "80g of fat vs 40g of protein is a shortcut to muscle loss.",
  "next_step": "For dinner — lean protein and vegetables only."
}}
"""

# ==========================================
# 1. RATE LIMITS AND QUOTAS (User Management)
# ==========================================
ANTI_SPAM_RATE_LIMIT = 2.0

FREE_TIER_QUOTAS = {
    "text": 50,
    "voice": 10,
    "photo": 3,
}

# ==========================================
# 2. TASKS AND CACHING (Infrastructure)
# ==========================================
CACHE_TTL_SUCCESS_SEC = 86400
CACHE_TTL_NEGATIVE_SEC = 950

TASK_TIMEOUT_TEXT = 45
TASK_TIMEOUT_PHOTO = 60
TASK_TIMEOUT_VOICE = 60

# ==========================================
# 3. DATABASE AND VALIDATION (DB Constraints)
# ==========================================
MAX_FOOD_NAME_LENGTH = 250
MAX_BRAND_NAME_LENGTH = 95

MIN_CALORIE_GOAL = 500
MAX_CALORIE_GOAL = 20000

# Minimum product name length for the guard clause in sanitize_dto.
# Names shorter than 2 characters are almost always garbage or an LLM error.
MIN_FOOD_NAME_LENGTH = 2

# ==========================================
# 4. PARSING AND NLP (Logic & Patterns)
# ==========================================
SMART_DEFAULT_PIECES_LIMIT = 15.0
FRACTION_EDGE_CASE_PATTERN = r"(?<!\d)[.,]\d+"

# ==========================================
# 5. UNITS AND PORTIONS (Localization)
# ==========================================
STANDARD_METRIC_UNITS = {"г", "гр", "грам", "g", "мл", "ml"}

# ==========================================
# 6. BIOPHYSICAL LIMITS (Anti-Hallucination)
# ==========================================
# Physical ceiling: sum of all macronutrients (incl. fiber and alcohol)
# cannot exceed 100g per 100g of product (5g margin for water/minerals).
MAX_MACROS_SUM_PER_100G = 105.0
MAX_CALORIES_PER_100G = 950.0

# Atwater factors — full table for deterministic calorie recalculation.
# protein: 4 kcal/g
# fat: 9 kcal/g
# carbs (net, excl. fiber): 4 kcal/g
# fiber: 2 kcal/g (partially fermented by gut microbiota; accepted coefficient)
# alcohol: 7 kcal/g (ethanol, USDA/WHO standard)
ATWATER_MULTIPLIERS = {
    "protein": 4.0,
    "fat": 9.0,
    "carbs": 4.0,  # applied to net carbs (carbs - fiber)
    "fiber": 2.0,
    "alcohol": 7.0,
}

ATWATER_ERROR_MARGIN = 0.30

# Fuzzy Search
FUZZY_CACHE_LIMIT = 10000
FUZZY_SEARCH_THRESHOLD = 85.0
