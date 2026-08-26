import pytest

from browser_storage import normalize_formula_records
from calc_engine import (
    build_recommendation,
    calculate_formula_recommendation,
    calculate_nutrition_variance,
    calculate_pro_stat_candidates,
    calculate_recommendation_score,
    calorie_density,
    energy_density_band,
    filter_formulas,
    get_top_combined_recommendations,
    is_within_tolerance,
    protein_density,
)
from defaults import DEFAULT_FORMULAS
from models import Formula, NutritionTarget, ToleranceSettings

TARGET = NutritionTarget(2160, 135)
TOL = ToleranceSettings(50, 5)
OSMOLITE = next(f for f in DEFAULT_FORMULAS if f.name == "Osmolite 1.0 Cal")
KATE_1L = next(f for f in DEFAULT_FORMULAS if f.name == "Kate Farms Standard 1.0 (1 L)")
KATE_325 = next(f for f in DEFAULT_FORMULAS if f.name == "Kate Farms Standard 1.0 (11 fl oz)")
TEST_FORMULA = Formula("test", "Test Formula", 237, 280, 10)


def test_calorie_density():
    formula = Formula("x", "Test", 250, 300, 12, True)
    assert calorie_density(formula) == pytest.approx(1.2)


def test_protein_density():
    formula = Formula("x", "Test", 250, 300, 12, True)
    assert protein_density(formula) == pytest.approx(0.048)


def test_supplied_formula_dataset_is_complete_and_named():
    assert len(DEFAULT_FORMULAS) == 16
    assert all(not formula.name.startswith("Formula ") for formula in DEFAULT_FORMULAS)
    assert all(formula.formula_group and formula.category and formula.routes for formula in DEFAULT_FORMULAS)


def test_formula_metadata_round_trip():
    restored = Formula.from_dict(KATE_1L.to_dict())
    assert restored == KATE_1L


def test_stale_formula_objects_are_upgraded_before_rendering():
    class LegacyFormula:
        id = "custom-legacy"
        name = "Legacy Custom Formula"
        amount_ml = 250
        calories_kcal = 300
        protein_g = 12
        kosher_certified = False

    formulas, migrated = normalize_formula_records([LegacyFormula()])

    assert migrated
    assert len(formulas) == 1
    assert formulas[0].routes == ()
    assert formulas[0].clinical_tags == ()
    assert formulas[0].fiber_profile == "Not Listed"


def test_legacy_numbered_dataset_is_replaced_with_current_defaults():
    legacy_record = {
        "id": "formula-1",
        "name": "Formula 1",
        "amount_ml": 250,
        "calories_kcal": 300,
        "protein_g": 12,
        "kosher_certified": True,
    }

    formulas, migrated = normalize_formula_records([legacy_record])

    assert migrated
    assert formulas == DEFAULT_FORMULAS


def test_whole_carton_calculation_validation_case():
    rec = calculate_formula_recommendation(OSMOLITE, TARGET, TOL, "Calorie-Centric")
    assert rec.cartons == 2
    assert isinstance(rec.cartons, int)


def test_actual_calorie_calculation():
    rec = build_recommendation(OSMOLITE, 2, TARGET, TOL, "Calorie-Centric")
    assert rec.actual_calories_kcal == 2120


def test_actual_protein_calculation():
    rec = build_recommendation(OSMOLITE, 2, TARGET, TOL, "Calorie-Centric")
    assert rec.actual_protein_g == pytest.approx(88.6)


def test_positive_calorie_variance():
    assert calculate_nutrition_variance(2180, 2160) == 20


def test_negative_calorie_variance():
    assert calculate_nutrition_variance(2156, 2160) == -4


def test_protein_variance():
    rec = build_recommendation(OSMOLITE, 2, TARGET, TOL, "Calorie-Centric")
    assert rec.protein_variance == pytest.approx(-46.4)


def test_calorie_tolerance_pass_fail():
    assert is_within_tolerance(-50, 50)
    assert not is_within_tolerance(51, 50)


def test_protein_tolerance_pass_fail():
    assert is_within_tolerance(5, 5)
    assert not is_within_tolerance(-5.1, 5)


def test_calorie_centric_ranking_weights_calories_more():
    # Candidate A: perfect calories, 10g protein error => score 0.70
    # Candidate B: 50 kcal error, perfect protein => score 0.65
    a = calculate_recommendation_score(0, 10, TOL, "Calorie-Centric")[2]
    b = calculate_recommendation_score(50, 0, TOL, "Calorie-Centric")[2]
    assert b < a


def test_protein_centric_ranking_weights_protein_more():
    a = calculate_recommendation_score(0, 10, TOL, "Protein-Centric")[2]
    b = calculate_recommendation_score(50, 0, TOL, "Protein-Centric")[2]
    assert a > b  # 1.30 vs 0.35, protein error dominates


def test_prostat_validation_example():
    rec = build_recommendation(TEST_FORMULA, 6, TARGET, TOL, "Calorie-Centric", pro_stat_servings=5)
    assert rec.actual_calories_kcal == 2180
    assert rec.actual_protein_g == 135
    assert rec.calorie_variance == 20
    assert rec.protein_variance == 0
    assert rec.both_within_tolerance


def test_prostat_candidates_never_mix_multiple_base_formulas():
    candidates = calculate_pro_stat_candidates(TEST_FORMULA, TARGET, TOL, "Calorie-Centric")
    assert candidates
    assert all(rec.formula.id == TEST_FORMULA.id for rec in candidates)
    assert all(rec.pro_stat_servings >= 1 for rec in candidates)


def test_combined_recommendations_only_include_prostat_when_requested():
    formula_only = get_top_combined_recommendations(
        DEFAULT_FORMULAS, TARGET, TOL, "Calorie-Centric", include_pro_stat=False, limit=10
    )
    combined = get_top_combined_recommendations(
        DEFAULT_FORMULAS, TARGET, TOL, "Calorie-Centric", include_pro_stat=True, limit=10
    )

    assert len(formula_only) == 10
    assert all(not rec.uses_pro_stat for rec in formula_only)
    assert len(combined) == 10
    assert sum(not rec.uses_pro_stat for rec in combined) == 5
    assert sum(rec.uses_pro_stat for rec in combined) == 5


def test_clinical_filters_use_or_within_group_and_and_across_groups():
    renal_or_diabetes = filter_formulas(
        DEFAULT_FORMULAS,
        clinical_tags=("Renal – Dialysis", "Diabetes-Specific"),
    )
    assert {formula.name for formula in renal_or_diabetes} == {
        "Nepro with CARBSTEADY",
        "Glucerna 1.2 Cal",
    }

    oral_plant = filter_formulas(
        DEFAULT_FORMULAS,
        routes=("Oral",),
        dietary_patterns=("Plant-Based",),
    )
    assert {formula.name for formula in oral_plant} == {
        "Kate Farms Standard 1.0 (1 L)",
        "Kate Farms Standard 1.0 (11 fl oz)",
    }


def test_energy_density_and_fiber_filters():
    assert energy_density_band(OSMOLITE) == "Standard (≤1.2 kcal/mL)"
    concentrated_fiber = filter_formulas(
        DEFAULT_FORMULAS,
        energy_densities=("Concentrated (1.5 kcal/mL)",),
        fiber_profiles=("Fiber-Containing",),
    )
    assert {formula.name for formula in concentrated_fiber} == {"Jevity 1.5 Cal", "Vital 1.5 Cal"}


def test_kate_farms_package_sizes_preserve_same_energy_density():
    assert calorie_density(KATE_1L) == pytest.approx(calorie_density(KATE_325))
    assert KATE_1L.amount_ml == 1000
    assert KATE_325.amount_ml == 325
