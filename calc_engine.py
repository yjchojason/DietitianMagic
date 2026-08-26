from __future__ import annotations

import math
from collections.abc import Iterable

from models import CalculationMode, Formula, NutritionTarget, Recommendation, ToleranceSettings

PRO_STAT_CALORIES = 100.0
PRO_STAT_PROTEIN = 15.0


def calorie_density(formula: Formula) -> float:
    """Calories per mL."""
    return formula.calories_kcal / formula.amount_ml


def protein_density(formula: Formula) -> float:
    """Protein grams per mL."""
    return formula.protein_g / formula.amount_ml


def calculate_nutrition_variance(actual: float, target: float) -> float:
    return actual - target


def is_within_tolerance(variance: float, tolerance: float) -> bool:
    if tolerance <= 0:
        raise ValueError("Tolerance must be greater than zero.")
    return abs(variance) <= tolerance


def calculate_recommendation_score(
    calorie_variance: float,
    protein_variance: float,
    tolerance: ToleranceSettings,
    mode: CalculationMode,
) -> tuple[float, float, float]:
    if tolerance.calories_kcal <= 0 or tolerance.protein_g <= 0:
        raise ValueError("Tolerance values must be greater than zero.")

    calorie_error = abs(calorie_variance) / tolerance.calories_kcal
    protein_error = abs(protein_variance) / tolerance.protein_g

    if mode == "Calorie-Centric":
        score = 0.65 * calorie_error + 0.35 * protein_error
    elif mode == "Protein-Centric":
        score = 0.35 * calorie_error + 0.65 * protein_error
    else:
        raise ValueError(f"Unsupported calculation mode: {mode}")

    return calorie_error, protein_error, score


def _priority(
    calorie_pass: bool,
    protein_pass: bool,
    mode: CalculationMode,
) -> int:
    if calorie_pass and protein_pass:
        return 1
    primary_pass = calorie_pass if mode == "Calorie-Centric" else protein_pass
    if primary_pass:
        return 2
    return 3


def build_recommendation(
    formula: Formula,
    cartons: int,
    target: NutritionTarget,
    tolerance: ToleranceSettings,
    mode: CalculationMode,
    pro_stat_servings: int = 0,
) -> Recommendation:
    """Build one recommendation using exactly one base formula plus optional Pro-Stat."""
    if cartons < 1 or int(cartons) != cartons:
        raise ValueError("Cartons must be a positive whole number.")
    if pro_stat_servings < 0 or int(pro_stat_servings) != pro_stat_servings:
        raise ValueError("Pro-Stat servings must be a non-negative whole number.")

    formula_calories = cartons * formula.calories_kcal
    formula_protein = cartons * formula.protein_g
    actual_calories = formula_calories + pro_stat_servings * PRO_STAT_CALORIES
    actual_protein = formula_protein + pro_stat_servings * PRO_STAT_PROTEIN
    actual_volume = cartons * formula.amount_ml

    calorie_variance = calculate_nutrition_variance(actual_calories, target.calories_kcal)
    protein_variance = calculate_nutrition_variance(actual_protein, target.protein_g)

    calorie_pass = is_within_tolerance(calorie_variance, tolerance.calories_kcal)
    protein_pass = is_within_tolerance(protein_variance, tolerance.protein_g)
    norm_cal, norm_protein, score = calculate_recommendation_score(
        calorie_variance, protein_variance, tolerance, mode
    )

    return Recommendation(
        formula=formula,
        cartons=int(cartons),
        actual_volume_ml=actual_volume,
        actual_calories_kcal=actual_calories,
        actual_protein_g=actual_protein,
        calorie_variance=calorie_variance,
        protein_variance=protein_variance,
        calorie_within_tolerance=calorie_pass,
        protein_within_tolerance=protein_pass,
        normalized_calorie_error=norm_cal,
        normalized_protein_error=norm_protein,
        score=score,
        priority=_priority(calorie_pass, protein_pass, mode),
        pro_stat_servings=int(pro_stat_servings),
    )


def recommendation_sort_key(rec: Recommendation) -> tuple:
    return (
        rec.priority,
        rec.score,
        abs(rec.calorie_variance),
        abs(rec.protein_variance),
        rec.cartons,
    )


def candidate_carton_upper_bound(formula: Formula, target: NutritionTarget) -> int:
    return max(
        1,
        math.ceil(
            max(
                target.calories_kcal / formula.calories_kcal,
                target.protein_g / formula.protein_g,
            )
        )
        + 10,
    )


def calculate_formula_candidates(
    formula: Formula,
    target: NutritionTarget,
    tolerance: ToleranceSettings,
    mode: CalculationMode,
) -> list[Recommendation]:
    upper = candidate_carton_upper_bound(formula, target)
    return [
        build_recommendation(formula, cartons, target, tolerance, mode)
        for cartons in range(1, upper + 1)
    ]


def calculate_formula_recommendation(
    formula: Formula,
    target: NutritionTarget,
    tolerance: ToleranceSettings,
    mode: CalculationMode,
) -> Recommendation:
    return min(
        calculate_formula_candidates(formula, target, tolerance, mode),
        key=recommendation_sort_key,
    )


def energy_density_band(formula: Formula) -> str:
    density = formula.cal_per_ml or calorie_density(formula)
    if density <= 1.2:
        return "Standard (≤1.2 kcal/mL)"
    if density < 1.8:
        return "Concentrated (1.5 kcal/mL)"
    return "Very Concentrated (1.8–2.0 kcal/mL)"


def _matches_any(selected: Iterable[str], formula_values: Iterable[str]) -> bool:
    selected_values = set(selected)
    return not selected_values or bool(selected_values.intersection(formula_values))


def filter_formulas(
    formulas: Iterable[Formula],
    kosher_only: bool = False,
    routes: Iterable[str] = (),
    clinical_tags: Iterable[str] = (),
    energy_densities: Iterable[str] = (),
    fiber_profiles: Iterable[str] = (),
    protein_forms: Iterable[str] = (),
    dietary_patterns: Iterable[str] = (),
) -> list[Formula]:
    """Apply OR logic within each filter group and AND logic across groups."""
    selected = list(formulas)
    if kosher_only:
        selected = [f for f in selected if f.kosher_certified is True]
    selected = [f for f in selected if _matches_any(routes, f.routes)]
    selected = [f for f in selected if _matches_any(clinical_tags, f.clinical_tags)]
    selected = [f for f in selected if _matches_any(energy_densities, (energy_density_band(f),))]
    selected = [f for f in selected if _matches_any(fiber_profiles, (f.fiber_profile,))]
    selected = [f for f in selected if _matches_any(protein_forms, f.protein_forms)]
    selected = [f for f in selected if _matches_any(dietary_patterns, f.dietary_patterns)]
    return selected


def rank_recommendations(recommendations: Iterable[Recommendation], limit: int = 5) -> list[Recommendation]:
    return sorted(recommendations, key=recommendation_sort_key)[:limit]


def get_top_formula_recommendations(
    formulas: Iterable[Formula],
    target: NutritionTarget,
    tolerance: ToleranceSettings,
    mode: CalculationMode,
    kosher_only: bool = False,
    limit: int = 5,
) -> list[Recommendation]:
    eligible = filter_formulas(formulas, kosher_only)
    best_per_formula = [
        calculate_formula_recommendation(formula, target, tolerance, mode)
        for formula in eligible
    ]
    return rank_recommendations(best_per_formula, limit)


def pro_stat_upper_bound(target: NutritionTarget) -> int:
    return max(
        1,
        math.ceil(max(target.calories_kcal / PRO_STAT_CALORIES, target.protein_g / PRO_STAT_PROTEIN)) + 5,
    )


def calculate_pro_stat_candidates(
    formula: Formula,
    target: NutritionTarget,
    tolerance: ToleranceSettings,
    mode: CalculationMode,
) -> list[Recommendation]:
    """All allowed combinations: exactly one base formula type + >=1 Pro-Stat serving."""
    carton_upper = candidate_carton_upper_bound(formula, target)
    stat_upper = pro_stat_upper_bound(target)
    candidates: list[Recommendation] = []
    for cartons in range(1, carton_upper + 1):
        for servings in range(1, stat_upper + 1):
            candidates.append(
                build_recommendation(
                    formula,
                    cartons,
                    target,
                    tolerance,
                    mode,
                    pro_stat_servings=servings,
                )
            )
    return candidates


def calculate_pro_stat_recommendation(
    formula: Formula,
    target: NutritionTarget,
    tolerance: ToleranceSettings,
    mode: CalculationMode,
) -> Recommendation:
    return min(
        calculate_pro_stat_candidates(formula, target, tolerance, mode),
        key=recommendation_sort_key,
    )


def get_top_pro_stat_recommendations(
    formulas: Iterable[Formula],
    target: NutritionTarget,
    tolerance: ToleranceSettings,
    mode: CalculationMode,
    kosher_only: bool = False,
    limit: int = 5,
) -> list[Recommendation]:
    eligible = filter_formulas(formulas, kosher_only)
    best_per_formula = [
        calculate_pro_stat_recommendation(formula, target, tolerance, mode)
        for formula in eligible
    ]
    return rank_recommendations(best_per_formula, limit)


def get_top_combined_recommendations(
    formulas: Iterable[Formula],
    target: NutritionTarget,
    tolerance: ToleranceSettings,
    mode: CalculationMode,
    kosher_only: bool = False,
    include_pro_stat: bool = False,
    limit: int = 10,
    routes: Iterable[str] = (),
    clinical_tags: Iterable[str] = (),
    energy_densities: Iterable[str] = (),
    fiber_profiles: Iterable[str] = (),
    protein_forms: Iterable[str] = (),
    dietary_patterns: Iterable[str] = (),
) -> list[Recommendation]:
    """Return one ranked list, balanced across formula-only and Pro-Stat when enabled."""
    eligible = filter_formulas(
        formulas,
        kosher_only=kosher_only,
        routes=routes,
        clinical_tags=clinical_tags,
        energy_densities=energy_densities,
        fiber_profiles=fiber_profiles,
        protein_forms=protein_forms,
        dietary_patterns=dietary_patterns,
    )
    formula_only = [
        calculate_formula_recommendation(formula, target, tolerance, mode)
        for formula in eligible
    ]
    if not include_pro_stat:
        return rank_recommendations(formula_only, limit)

    formula_limit = (limit + 1) // 2
    pro_stat_limit = limit // 2
    with_pro_stat = [
            calculate_pro_stat_recommendation(formula, target, tolerance, mode)
            for formula in eligible
    ]
    balanced_pool = [
        *rank_recommendations(formula_only, formula_limit),
        *rank_recommendations(with_pro_stat, pro_stat_limit),
    ]
    return rank_recommendations(balanced_pool, limit)
