from __future__ import annotations

import uuid
from dataclasses import replace

import pandas as pd
import streamlit as st

from browser_storage import hydrate_session_from_browser, persist_session_to_browser
from calc_engine import filter_formulas, get_top_combined_recommendations
from defaults import (
    CLINICAL_PURPOSE_OPTIONS,
    DEFAULT_FORMULAS,
    DIETARY_PATTERN_OPTIONS,
    ENERGY_DENSITY_OPTIONS,
    FIBER_PROFILE_OPTIONS,
    PROTEIN_FORM_OPTIONS,
    ROUTE_OPTIONS,
)
from models import Formula, NutritionTarget, ToleranceSettings
from ui_helpers import inject_css, render_recommendation_card

st.set_page_config(
    page_title="Dietitian Magic",
    page_icon="🥤",
    layout="wide",
    initial_sidebar_state="collapsed",
)

inject_css()
hydrate_session_from_browser()

if st.session_state.pop("pending_browser_persist", False):
    persist_session_to_browser()

if "view" not in st.session_state:
    st.session_state.view = "Calculator"
if "calculated" not in st.session_state:
    st.session_state.calculated = False
if "include_prostat" not in st.session_state:
    st.session_state.include_prostat = False
if "delete_confirm_id" not in st.session_state:
    st.session_state.delete_confirm_id = None
if "reset_confirm" not in st.session_state:
    st.session_state.reset_confirm = False


def queue_persist_and_rerun() -> None:
    """Save browser state on the next run, then refresh the UI safely."""
    st.session_state.pending_browser_persist = True
    st.rerun()


def validate_formula_inputs(name: str, amount_ml: float, calories: float, protein: float) -> list[str]:
    errors = []
    if not name.strip():
        errors.append("Enter a formula name.")
    if amount_ml <= 0:
        errors.append("Amount per carton must be greater than 0 mL.")
    if calories <= 0:
        errors.append("Calories per carton must be greater than 0 kcal.")
    if protein <= 0:
        errors.append("Protein per carton must be greater than 0 g.")
    return errors


def render_header() -> None:
    st.title("Dietitian Magic")


def render_formula_manager() -> None:
    st.subheader("Manage Formulas")
    st.caption("Changes are saved in this browser only. No patient information is stored.")

    formulas = st.session_state.formulas
    df = pd.DataFrame(
        [
            {
                "Formula Group": f.formula_group,
                "Category": f.category,
                "Product Name": f.name,
                "Usage": f.usage,
                "Nutrient Values Per": f.nutrient_basis,
                "Cal/mL": f.cal_per_ml,
                "Calories": f.calories_kcal,
                "Protein Source": f.protein_source,
                "Protein g / % Cal": f.protein_value,
                "Carbohydrate Source": f.carbohydrate_source,
                "Carbohydrate g / % Cal": f.carbohydrate_value,
                "Fat Source": f.fat_source,
                "Fat g / % Cal": f.fat_value,
                "Dietary Fiber Source": f.fiber_source,
                "Dietary Fiber g": f.fiber_value,
                "Na (mg)": f.sodium_mg,
                "K (mg)": f.potassium_mg,
                "Mg (mg)": f.magnesium_mg,
                "Ca (mg)": f.calcium_mg,
                "P (mg)": f.phosphorus_mg,
                "Osmolality": f.osmolality,
                "% Water": f.water_percent,
            }
            for f in formulas
        ]
    )
    st.dataframe(df, use_container_width=True, hide_index=True)

    add_tab, edit_tab = st.tabs(["Add formula", "Edit or delete"])

    with add_tab:
        with st.form("add-formula", clear_on_submit=True):
            name = st.text_input("Formula name", placeholder="e.g., Formula 24")
            c1, c2, c3 = st.columns(3)
            amount = c1.number_input("Amount / carton (mL)", min_value=0.0, step=1.0)
            calories = c2.number_input("Calories / carton", min_value=0.0, step=1.0)
            protein = c3.number_input("Protein / carton (g)", min_value=0.0, step=0.5)
            a1, a2 = st.columns(2)
            routes = a1.multiselect("Administration routes", ROUTE_OPTIONS)
            clinical_tags = a2.multiselect("Clinical purpose / formula class", CLINICAL_PURPOSE_OPTIONS)
            a3, a4, a5 = st.columns(3)
            fiber_profile = a3.selectbox("Fiber profile", FIBER_PROFILE_OPTIONS, index=2)
            protein_forms = a4.multiselect("Protein form", PROTEIN_FORM_OPTIONS)
            dietary_patterns = a5.multiselect("Dietary pattern", DIETARY_PATTERN_OPTIONS)
            submitted = st.form_submit_button("Add Formula", type="primary", use_container_width=True)
        if submitted:
            errors = validate_formula_inputs(name, amount, calories, protein)
            if errors:
                for error in errors:
                    st.error(error)
            else:
                st.session_state.formulas = [
                    *st.session_state.formulas,
                    Formula(
                        id=str(uuid.uuid4()),
                        name=name.strip(),
                        amount_ml=amount,
                        calories_kcal=calories,
                        protein_g=protein,
                        formula_group="Custom",
                        category=", ".join(clinical_tags),
                        usage="/".join(routes),
                        nutrient_basis=f"{amount:g} mL",
                        cal_per_ml=calories / amount,
                        routes=tuple(routes),
                        clinical_tags=tuple(clinical_tags),
                        fiber_profile=fiber_profile,
                        protein_forms=tuple(protein_forms),
                        dietary_patterns=tuple(dietary_patterns),
                    ),
                ]
                st.success(f"{name.strip()} added.")
                queue_persist_and_rerun()

    with edit_tab:
        if not formulas:
            st.info("No formulas are available. Add a formula or reset to defaults.")
        else:
            by_id = {f.id: f for f in formulas}
            selected_id = st.selectbox(
                "Select formula",
                options=list(by_id),
                format_func=lambda fid: by_id[fid].name,
            )
            selected = by_id[selected_id]

            with st.form(f"edit-formula-{selected.id}"):
                edit_name = st.text_input("Formula name", value=selected.name)
                e1, e2, e3 = st.columns(3)
                edit_amount = e1.number_input(
                    "Amount / carton (mL)", min_value=0.0, value=float(selected.amount_ml), step=1.0
                )
                edit_calories = e2.number_input(
                    "Calories / carton", min_value=0.0, value=float(selected.calories_kcal), step=1.0
                )
                edit_protein = e3.number_input(
                    "Protein / carton (g)", min_value=0.0, value=float(selected.protein_g), step=0.5
                )
                m1, m2 = st.columns(2)
                edit_routes = m1.multiselect(
                    "Administration routes", ROUTE_OPTIONS, default=list(selected.routes)
                )
                edit_clinical_tags = m2.multiselect(
                    "Clinical purpose / formula class",
                    CLINICAL_PURPOSE_OPTIONS,
                    default=list(selected.clinical_tags),
                )
                m3, m4, m5 = st.columns(3)
                edit_fiber_profile = m3.selectbox(
                    "Fiber profile",
                    FIBER_PROFILE_OPTIONS,
                    index=FIBER_PROFILE_OPTIONS.index(selected.fiber_profile)
                    if selected.fiber_profile in FIBER_PROFILE_OPTIONS else 2,
                )
                edit_protein_forms = m4.multiselect(
                    "Protein form", PROTEIN_FORM_OPTIONS, default=list(selected.protein_forms)
                )
                edit_dietary_patterns = m5.multiselect(
                    "Dietary pattern", DIETARY_PATTERN_OPTIONS, default=list(selected.dietary_patterns)
                )
                saved = st.form_submit_button("Save Changes", type="primary", use_container_width=True)
            if saved:
                errors = validate_formula_inputs(edit_name, edit_amount, edit_calories, edit_protein)
                if errors:
                    for error in errors:
                        st.error(error)
                else:
                    replacement = replace(
                        selected,
                        name=edit_name.strip(),
                        amount_ml=edit_amount,
                        calories_kcal=edit_calories,
                        protein_g=edit_protein,
                        usage="/".join(edit_routes),
                        nutrient_basis=f"{edit_amount:g} mL",
                        cal_per_ml=edit_calories / edit_amount,
                        routes=tuple(edit_routes),
                        clinical_tags=tuple(edit_clinical_tags),
                        fiber_profile=edit_fiber_profile,
                        protein_forms=tuple(edit_protein_forms),
                        dietary_patterns=tuple(edit_dietary_patterns),
                    )
                    st.session_state.formulas = [replacement if f.id == selected.id else f for f in formulas]
                    st.success("Formula updated.")
                    queue_persist_and_rerun()

            st.divider()
            st.markdown("**Delete selected formula**")
            if st.session_state.delete_confirm_id != selected.id:
                if st.button("Delete Formula", type="secondary", use_container_width=True):
                    st.session_state.delete_confirm_id = selected.id
                    st.rerun()
            else:
                st.warning(f"Delete **{selected.name}**? This can be restored only by re-adding it or resetting all formulas.")
                d1, d2 = st.columns(2)
                if d1.button("Yes, Delete", type="primary", use_container_width=True):
                    st.session_state.formulas = [f for f in formulas if f.id != selected.id]
                    st.session_state.delete_confirm_id = None
                    queue_persist_and_rerun()
                if d2.button("Cancel", use_container_width=True):
                    st.session_state.delete_confirm_id = None
                    st.rerun()

    st.divider()
    st.subheader("Reset Formulas")
    st.caption("Restore the supplied 16-product adult enteral formula dataset.")
    if not st.session_state.reset_confirm:
        if st.button("Reset to Defaults", use_container_width=True):
            st.session_state.reset_confirm = True
            st.rerun()
    else:
        st.warning("Reset all formula customizations to the original defaults?")
        r1, r2 = st.columns(2)
        if r1.button("Yes, Reset", type="primary", use_container_width=True):
            st.session_state.formulas = list(DEFAULT_FORMULAS)
            st.session_state.reset_confirm = False
            queue_persist_and_rerun()
        if r2.button("Cancel Reset", use_container_width=True):
            st.session_state.reset_confirm = False
            st.rerun()


def render_calculator() -> None:
    st.session_state.setdefault("target-calories-input", 2160.0)
    st.session_state.setdefault("target-protein-input", 135.0)
    st.session_state.setdefault("calorie-tolerance-input", float(st.session_state.calorie_tolerance))
    st.session_state.setdefault("protein-tolerance-input", float(st.session_state.protein_tolerance))
    st.session_state.setdefault("calculation-mode-input", st.session_state.calculation_mode)
    st.session_state.setdefault("include-prostat-input", bool(st.session_state.include_prostat))

    def invalidate_calculation() -> None:
        st.session_state.calculated = False

    with st.container(border=True):
        st.subheader("Patient Nutrition Targets")
        st.caption("Enter nutrition targets only. Do not enter names, MRNs, dates of birth, or other PHI.")
        c1, c2 = st.columns(2)
        target_calories = c1.number_input(
            "Target Calories (kcal)",
            min_value=0.0,
            step=10.0,
            help="Required. Must be greater than 0.",
            key="target-calories-input",
            on_change=invalidate_calculation,
        )
        target_protein = c2.number_input(
            "Target Protein (g)",
            min_value=0.0,
            step=1.0,
            help="Required. Must be greater than 0.",
            key="target-protein-input",
            on_change=invalidate_calculation,
        )

    with st.container(border=True):
        st.subheader("Tolerance Settings")
        t1, t2 = st.columns(2)
        calorie_tolerance = t1.number_input(
            "Calories ± (kcal)",
            min_value=0.0,
            step=5.0,
            key="calorie-tolerance-input",
            on_change=invalidate_calculation,
        )
        protein_tolerance = t2.number_input(
            "Protein ± (g)",
            min_value=0.0,
            step=1.0,
            key="protein-tolerance-input",
            on_change=invalidate_calculation,
        )
        if target_calories > 0 and target_protein > 0:
            st.markdown(
                f"""
                <div class="dm-range-line"><strong>Acceptable ranges:</strong>
                Calories {target_calories-calorie_tolerance:,.0f}–{target_calories+calorie_tolerance:,.0f} kcal
                <span aria-hidden="true">·</span>
                Protein {target_protein-protein_tolerance:,.1f}–{target_protein+protein_tolerance:,.1f} g</div>
                """,
                unsafe_allow_html=True,
            )
        else:
            st.caption("Enter calorie and protein targets above zero to see the acceptable ranges.")

    with st.container(border=True):
        st.subheader("Calculation Preference")
        mode = st.segmented_control(
            "Calculation mode",
            ["Calorie-Centric", "Protein-Centric"],
            selection_mode="single",
            key="calculation-mode-input",
            width="stretch",
            label_visibility="collapsed",
            on_change=invalidate_calculation,
        )
        include_prostat = st.toggle(
            "Include Formula + Pro-Stat options",
            key="include-prostat-input",
            on_change=invalidate_calculation,
            help=(
                "When enabled, the calculator also searches whole-carton formula combinations "
                "with one or more whole Pro-Stat servings. Each Pro-Stat serving adds 100 kcal "
                "and 15 g protein."
            ),
        )
        st.divider()
        st.markdown("**Formula Filters**")
        st.caption(
            "Optional. Leave a filter blank to include all. Multiple selections within one filter use "
            "OR logic; different filter groups are combined with AND logic."
        )
        f1, f2 = st.columns(2)
        route_filters = f1.multiselect(
            "Administration Route",
            ROUTE_OPTIONS,
            placeholder="Any route",
            help="Select Oral, Tube, or both. A formula is included if it supports any selected route.",
            on_change=invalidate_calculation,
        )
        clinical_filters = f2.multiselect(
            "Clinical Purpose / Formula Class",
            CLINICAL_PURPOSE_OPTIONS,
            placeholder="Any clinical purpose",
            help="Includes standard, high-protein, peptide/elemental, renal, and diabetes-specific uses.",
            on_change=invalidate_calculation,
        )
        f3, f4 = st.columns(2)
        energy_filters = f3.multiselect(
            "Energy Density",
            ENERGY_DENSITY_OPTIONS,
            placeholder="Any energy density",
            help="Energy density can help narrow choices when fluid volume is an important consideration.",
            on_change=invalidate_calculation,
        )
        fiber_filters = f4.multiselect(
            "Fiber Profile",
            FIBER_PROFILE_OPTIONS,
            placeholder="Any fiber profile",
            help="Not Listed preserves products whose supplied fiber value was NL rather than assuming fiber-free.",
            on_change=invalidate_calculation,
        )
        f5, f6 = st.columns(2)
        protein_form_filters = f5.multiselect(
            "Protein Form",
            PROTEIN_FORM_OPTIONS,
            placeholder="Any protein form",
            help="Choose intact, peptide/hydrolyzed, free amino acid, or plant protein forms.",
            on_change=invalidate_calculation,
        )
        dietary_pattern_filters = f6.multiselect(
            "Dietary Pattern",
            DIETARY_PATTERN_OPTIONS,
            placeholder="Any dietary pattern",
            help="Plant-Based appears here only, avoiding a duplicate plant-based clinical-purpose filter.",
            on_change=invalidate_calculation,
        )
        submitted = st.button("Calculate Recommendations", type="primary", use_container_width=True)

    st.session_state.include_prostat = bool(include_prostat)

    # Persist only calculator configuration, never nutrition targets.
    settings_changed = (
        calorie_tolerance != st.session_state.calorie_tolerance
        or protein_tolerance != st.session_state.protein_tolerance
        or mode != st.session_state.calculation_mode
    )
    if settings_changed and calorie_tolerance > 0 and protein_tolerance > 0 and mode:
        st.session_state.calorie_tolerance = float(calorie_tolerance)
        st.session_state.protein_tolerance = float(protein_tolerance)
        st.session_state.calculation_mode = mode
        persist_session_to_browser()

    filter_settings = {
        "routes": route_filters,
        "clinical_tags": clinical_filters,
        "energy_densities": energy_filters,
        "fiber_profiles": fiber_filters,
        "protein_forms": protein_form_filters,
        "dietary_patterns": dietary_pattern_filters,
    }
    eligible_formulas = filter_formulas(st.session_state.formulas, **filter_settings)

    if submitted:
        errors = []
        if target_calories <= 0:
            errors.append("Enter a calorie target greater than 0.")
        if target_protein <= 0:
            errors.append("Enter a protein target greater than 0.")
        if calorie_tolerance <= 0:
            errors.append("Enter a calorie tolerance greater than 0.")
        if protein_tolerance <= 0:
            errors.append("Enter a protein tolerance greater than 0.")
        if not st.session_state.formulas:
            errors.append("No formulas are available. Add a formula or reset the formula database.")
        if st.session_state.formulas and not eligible_formulas:
            errors.append("No formulas match the selected filters. Remove one or more filters and try again.")
        if mode is None:
            errors.append("Select a calculation mode.")

        if errors:
            st.session_state.calculated = False
            for error in errors:
                st.error(error)
        else:
            st.session_state.calculated = True

    if not st.session_state.calculated:
        st.info("Enter targets and select **Calculate Recommendations** to see the ten closest matches.")
        return

    # Revalidate on reruns after the initial calculation.
    if target_calories <= 0 or target_protein <= 0 or calorie_tolerance <= 0 or protein_tolerance <= 0 or mode is None:
        st.warning("Update the invalid input above, then calculate again.")
        return

    target = NutritionTarget(target_calories, target_protein)
    tolerance = ToleranceSettings(calorie_tolerance, protein_tolerance)

    if not eligible_formulas:
        st.warning("No formulas match the current filter.")
        return

    recommendations = get_top_combined_recommendations(
        st.session_state.formulas,
        target,
        tolerance,
        mode,
        include_pro_stat=include_prostat,
        limit=10,
        **filter_settings,
    )

    st.divider()
    st.subheader("Formula Recommendations")

    if recommendations:
        for idx, rec in enumerate(recommendations, start=1):
            render_recommendation_card(rec, idx, mode, target, tolerance, key_prefix="recommendation")
    else:
        st.warning("No recommendations could be calculated from the available formulas.")


render_header()
view = st.segmented_control(
    "View",
    ["Calculator", "Manage Formulas"],
    default=st.session_state.view,
    selection_mode="single",
    key="view-selector",
    width="stretch",
    label_visibility="collapsed",
)
if view:
    st.session_state.view = view

st.divider()
if st.session_state.view == "Manage Formulas":
    render_formula_manager()
else:
    render_calculator()

st.divider()
st.caption(
    "This calculator is intended as a nutrition calculation support tool. Clinical appropriateness should be determined by the treating healthcare professional. No personally identifiable patient information is stored by the MVP."
)
