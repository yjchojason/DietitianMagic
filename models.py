from __future__ import annotations

from dataclasses import asdict, dataclass, fields
from typing import Literal

CalculationMode = Literal["Calorie-Centric", "Protein-Centric"]


@dataclass(frozen=True)
class Formula:
    id: str
    name: str
    amount_ml: float
    calories_kcal: float
    protein_g: float
    kosher_certified: bool | None = None
    formula_group: str = ""
    category: str = ""
    usage: str = ""
    nutrient_basis: str = ""
    cal_per_ml: float = 0.0
    protein_source: str = ""
    protein_value: str = ""
    carbohydrate_source: str = ""
    carbohydrate_value: str = ""
    fat_source: str = ""
    fat_value: str = ""
    fiber_source: str = ""
    fiber_value: str = ""
    sodium_mg: str = ""
    potassium_mg: str = ""
    magnesium_mg: str = ""
    calcium_mg: str = ""
    phosphorus_mg: str = ""
    osmolality: str = ""
    water_percent: str = ""
    routes: tuple[str, ...] = ()
    clinical_tags: tuple[str, ...] = ()
    fiber_profile: str = "Not Listed"
    protein_forms: tuple[str, ...] = ()
    dietary_patterns: tuple[str, ...] = ()

    def to_dict(self) -> dict:
        return asdict(self)

    @staticmethod
    def from_record(record: object) -> "Formula":
        """Upgrade a formula dict or an in-memory object created by an older app version."""
        if isinstance(record, dict):
            data = record
        else:
            data = {
                field.name: getattr(record, field.name)
                for field in fields(Formula)
                if hasattr(record, field.name)
            }
        return Formula.from_dict(data)

    @staticmethod
    def from_dict(data: dict) -> "Formula":
        kosher_value = data.get("kosher_certified")
        return Formula(
            id=str(data["id"]),
            name=str(data["name"]),
            amount_ml=float(data["amount_ml"]),
            calories_kcal=float(data["calories_kcal"]),
            protein_g=float(data["protein_g"]),
            kosher_certified=None if kosher_value is None else bool(kosher_value),
            formula_group=str(data.get("formula_group", "")),
            category=str(data.get("category", "")),
            usage=str(data.get("usage", "")),
            nutrient_basis=str(data.get("nutrient_basis", "")),
            cal_per_ml=float(data.get("cal_per_ml", 0.0) or 0.0),
            protein_source=str(data.get("protein_source", "")),
            protein_value=str(data.get("protein_value", "")),
            carbohydrate_source=str(data.get("carbohydrate_source", "")),
            carbohydrate_value=str(data.get("carbohydrate_value", "")),
            fat_source=str(data.get("fat_source", "")),
            fat_value=str(data.get("fat_value", "")),
            fiber_source=str(data.get("fiber_source", "")),
            fiber_value=str(data.get("fiber_value", "")),
            sodium_mg=str(data.get("sodium_mg", "")),
            potassium_mg=str(data.get("potassium_mg", "")),
            magnesium_mg=str(data.get("magnesium_mg", "")),
            calcium_mg=str(data.get("calcium_mg", "")),
            phosphorus_mg=str(data.get("phosphorus_mg", "")),
            osmolality=str(data.get("osmolality", "")),
            water_percent=str(data.get("water_percent", "")),
            routes=tuple(str(value) for value in data.get("routes", ())),
            clinical_tags=tuple(str(value) for value in data.get("clinical_tags", ())),
            fiber_profile=str(data.get("fiber_profile", "Not Listed")),
            protein_forms=tuple(str(value) for value in data.get("protein_forms", ())),
            dietary_patterns=tuple(str(value) for value in data.get("dietary_patterns", ())),
        )


@dataclass(frozen=True)
class NutritionTarget:
    calories_kcal: float
    protein_g: float


@dataclass(frozen=True)
class ToleranceSettings:
    calories_kcal: float = 50.0
    protein_g: float = 5.0


@dataclass(frozen=True)
class Recommendation:
    formula: Formula
    cartons: int
    actual_volume_ml: float
    actual_calories_kcal: float
    actual_protein_g: float
    calorie_variance: float
    protein_variance: float
    calorie_within_tolerance: bool
    protein_within_tolerance: bool
    normalized_calorie_error: float
    normalized_protein_error: float
    score: float
    priority: int
    pro_stat_servings: int = 0

    @property
    def both_within_tolerance(self) -> bool:
        return self.calorie_within_tolerance and self.protein_within_tolerance

    @property
    def uses_pro_stat(self) -> bool:
        return self.pro_stat_servings > 0
