from datetime import date
from math import isfinite


ACTIVITY_FACTORS = {
    1: 1.2,
    2: 1.2,
    3: 1.375,
    4: 1.55,
    5: 1.55,
    6: 1.725,
    7: 1.725,
}
GOAL_ADJUSTMENTS = {
    "weight_loss": 0.85,
    "muscle_gain": 1.10,
    "endurance": 1.05,
    "maintenance": 1.00,
}
GENDER_CONSTANTS = {"male": 5, "female": -161, "other": -78}


def calculate_nutrition(
    *,
    birth_date: date,
    gender: str,
    height_cm: int,
    weight_kg: float,
    goal: str,
    days_per_week: int,
) -> dict[str, int | float]:
    today = date.today()
    if birth_date > today:
        raise ValueError("Birth date cannot be in the future")
    if not isfinite(weight_kg) or weight_kg <= 0:
        raise ValueError("Weight must be a positive finite number")
    if height_cm <= 0:
        raise ValueError("Height must be a positive number")
    if not 1 <= days_per_week <= 7:
        raise ValueError("Training days per week must be between 1 and 7")
    if gender not in GENDER_CONSTANTS:
        raise ValueError("Unsupported gender value")
    if goal not in GOAL_ADJUSTMENTS:
        raise ValueError("Unsupported goal value")

    age = today.year - birth_date.year - ((today.month, today.day) < (birth_date.month, birth_date.day))
    bmr = 10 * weight_kg + 6.25 * height_cm - 5 * age + GENDER_CONSTANTS[gender]
    activity_factor = ACTIVITY_FACTORS[days_per_week]
    calories = int(round((bmr * activity_factor * GOAL_ADJUSTMENTS[goal]) / 10) * 10)
    if calories <= 0:
        raise ValueError("Calculated calorie target must be positive")

    protein_grams = min(weight_kg * 1.8, calories * 0.35 / 4)
    fat_grams = calories * 0.25 / 9
    carbs_grams = max(0.0, (calories - protein_grams * 4 - fat_grams * 9) / 4)

    return {
        "calories": calories,
        "protein_grams": round(protein_grams, 1),
        "fat_grams": round(fat_grams, 1),
        "carbs_grams": round(carbs_grams, 1),
    }
