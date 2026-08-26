from __future__ import annotations

import html

import streamlit as st

from calc_engine import PRO_STAT_CALORIES, PRO_STAT_PROTEIN, calorie_density, protein_density
from models import CalculationMode, NutritionTarget, Recommendation, ToleranceSettings


def inject_css() -> None:
    st.markdown(
        """
        <style>
        :root {
          --clinical-navy: #16324F;
          --clinical-teal: #2A6F6A;
          --clinical-bg: #F6F8FA;
          --clinical-border: #DDE5EA;
          --clinical-muted: #607080;
          --clinical-success-bg: #ECF7F1;
          --clinical-warning-bg: #FFF6E6;
          --clinical-neutral-bg: #F3F5F7;
        }
        .stApp { background: var(--clinical-bg); }
        .block-container { max-width: 1080px; padding-top: 1.3rem; padding-bottom: 3rem; }
        h1, h2, h3 { color: var(--clinical-navy); letter-spacing: -0.02em; }
        .dm-kicker { color: var(--clinical-teal); font-weight: 700; font-size: .82rem; text-transform: uppercase; letter-spacing: .08em; }
        .dm-subtitle { color: var(--clinical-muted); margin-top: -.4rem; max-width: 760px; }
        .dm-range-line { color:#314657; font-size:.92rem; margin-top:.65rem; padding-top:.7rem; border-top:1px solid var(--clinical-border); }
        .dm-range-line span { color:#94A2AD; margin:0 .55rem; }
        .dm-result-head { margin: .2rem 0 .8rem; }
        .dm-best-label { font-weight: 700; color: var(--clinical-teal); font-size: .88rem; }
        .dm-title-row { display:flex; align-items:center; justify-content:space-between; flex-wrap:wrap; gap:.55rem; margin:.18rem 0 .55rem; }
        .dm-title { font-size: 1.3rem; font-weight: 800; color: var(--clinical-navy); }
        .dm-qty { display:inline-flex; align-items:center; background:#E7F2F1; border:1px solid #B9D7D4; border-radius:10px; color:#205B57; font-weight:800; padding:.42rem .7rem; }
        .dm-rec-table-wrap { overflow-x:auto; margin:.65rem 0 .5rem; border:1px solid var(--clinical-border); border-radius:12px; }
        .dm-rec-table { width:100%; min-width:720px; border-collapse:collapse; background:white; table-layout:fixed; }
        .dm-rec-table th { background:#F3F6F8; color:var(--clinical-muted); font-size:.72rem; text-transform:uppercase; letter-spacing:.04em; padding:.58rem .65rem; text-align:left; border-bottom:1px solid var(--clinical-border); }
        .dm-rec-table td { color:#183247; font-size:1rem; font-weight:800; padding:.72rem .65rem; text-align:left; }
        .dm-rec-table th + th, .dm-rec-table td + td { border-left:1px solid #E7ECEF; }
        .dm-variance-pass { background:#ECF7F1; color:#205B3A !important; }
        .dm-variance-fail { background:#FDEEEE; color:#9B2C2C !important; }
        .dm-indicator-row { display:flex; align-items:center; flex-wrap:wrap; gap:.4rem; margin:.45rem 0 .15rem; }
        .dm-indicator-label { color:var(--clinical-muted); font-size:.78rem; font-weight:700; text-transform:uppercase; letter-spacing:.04em; margin-right:.1rem; }
        .dm-badge { display:inline-flex; align-items:center; gap:.3rem; border-radius:999px; padding:.3rem .55rem; font-size:.79rem; font-weight:650; border:1px solid transparent; }
        .dm-profile-badge { background:#EEF3FA; border-color:#C9D8E8; color:#294E72; }
        .dm-footnote { color:#71808D; font-size:.78rem; margin-top:.45rem; }
        div[data-testid="stButton"] > button { min-height: 2.8rem; border-radius: 10px; font-weight: 700; }
        div[data-testid="stNumberInput"] input { min-height: 2.6rem; }
        div[data-testid="stFormSubmitButton"] > button { min-height: 2.8rem; }
        [data-testid="stMetricValue"] { color: var(--clinical-navy); }
        @media (max-width: 700px) {
          .block-container { padding-left: .85rem; padding-right: .85rem; padding-top: .8rem; }
          .dm-title { font-size: 1.12rem; }
          .dm-title-row { align-items:flex-start; }
          .dm-range-line span { display:none; }
          .dm-range-line { line-height:1.75; }
          div[data-testid="stHorizontalBlock"] { gap: .55rem; }
          div[data-testid="stButton"] > button { width: 100%; }
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


def fmt_number(value: float, decimals: int = 0) -> str:
    if decimals == 0:
        return f"{value:,.0f}"
    return f"{value:,.{decimals}f}"


def signed(value: float, unit: str, decimals: int = 0) -> str:
    if abs(value) < 0.0000001:
        display = "0"
    else:
        display = f"{value:+,.{decimals}f}"
    return f"{display} {unit}"


def render_recommendation_card(
    rec: Recommendation,
    rank: int,
    mode: CalculationMode,
    target: NutritionTarget,
    tolerance: ToleranceSettings,
    key_prefix: str = "formula",
) -> None:
    with st.container(border=True):
        label = f"Rank #{rank}"
        title = html.escape(rec.formula.name + (" + Pro-Stat" if rec.uses_pro_stat else ""))
        quantity = f"{rec.cartons} carton{'s' if rec.cartons != 1 else ''}"
        if rec.uses_pro_stat:
            quantity += f" · {rec.pro_stat_servings} Pro-Stat serving{'s' if rec.pro_stat_servings != 1 else ''}"
        calorie_variance_css = "dm-variance-pass" if rec.calorie_within_tolerance else "dm-variance-fail"
        protein_variance_css = "dm-variance-pass" if rec.protein_within_tolerance else "dm-variance-fail"
        volume_label = "Base formula volume" if rec.uses_pro_stat else "Total volume"
        indicator_values = [
            f"Route: {' / '.join(rec.formula.routes)}" if rec.formula.routes else "Route not listed",
            *rec.formula.clinical_tags,
            rec.formula.fiber_profile,
            *rec.formula.protein_forms,
            *rec.formula.dietary_patterns,
        ]
        unique_indicators = list(dict.fromkeys(value for value in indicator_values if value))
        indicators_html = "".join(
            f'<span class="dm-badge dm-profile-badge">{html.escape(value)}</span>'
            for value in unique_indicators
        )

        st.markdown(
            f"""
            <div class="dm-result-head">
              <div class="dm-best-label">{html.escape(label)}</div>
              <div class="dm-title-row">
                <div class="dm-title">{title}</div>
                <div class="dm-qty">{html.escape(quantity)}</div>
              </div>
              <div class="dm-rec-table-wrap">
                <table class="dm-rec-table">
                  <thead>
                    <tr>
                      <th>{volume_label}</th>
                      <th>Calories</th>
                      <th>Protein</th>
                      <th>Calorie Variance</th>
                      <th>Protein Variance</th>
                    </tr>
                  </thead>
                  <tbody>
                    <tr>
                      <td>{fmt_number(rec.actual_volume_ml)} mL</td>
                      <td>{fmt_number(rec.actual_calories_kcal)} kcal</td>
                      <td>{fmt_number(rec.actual_protein_g, 1)} g</td>
                      <td class="{calorie_variance_css}">{signed(rec.calorie_variance, 'kcal')}</td>
                      <td class="{protein_variance_css}">{signed(rec.protein_variance, 'g', 1)}</td>
                    </tr>
                  </tbody>
                </table>
              </div>
              <div class="dm-indicator-row">
                <span class="dm-indicator-label">Indicators</span>
                {indicators_html}
              </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        with st.expander("View Calculation Details"):
            render_calculation_details(rec, mode, target, tolerance, key_prefix=f"{key_prefix}-{rank}")


def render_calculation_details(
    rec: Recommendation,
    mode: CalculationMode,
    target: NutritionTarget,
    tolerance: ToleranceSettings,
    key_prefix: str,
) -> None:
    formula = rec.formula
    c_density = calorie_density(formula)
    p_density = protein_density(formula)

    st.markdown(f"**{formula.name}**")
    c1, c2, c3 = st.columns(3)
    c1.metric("Amount / carton", f"{fmt_number(formula.amount_ml)} mL")
    c2.metric("Calories / carton", f"{fmt_number(formula.calories_kcal)} kcal")
    c3.metric("Protein / carton", f"{fmt_number(formula.protein_g, 1)} g")

    if formula.formula_group or formula.category:
        st.markdown("**Formula profile**")
        st.markdown(
            f"""
- **Group / category:** {formula.formula_group or 'Not listed'} / {formula.category or 'Not listed'}
- **Administration:** {formula.usage or 'Not listed'}
- **Nutrient values per:** {formula.nutrient_basis or f'{formula.amount_ml:g} mL'}
- **Energy density:** {formula.cal_per_ml or calorie_density(formula):g} kcal/mL
- **Protein:** {formula.protein_value or f'{formula.protein_g:g} g'} — {formula.protein_source or 'Source not listed'}
- **Carbohydrate:** {formula.carbohydrate_value or 'Not listed'} — {formula.carbohydrate_source or 'Source not listed'}
- **Fat:** {formula.fat_value or 'Not listed'} — {formula.fat_source or 'Source not listed'}
- **Dietary fiber:** {formula.fiber_value or 'Not listed'} — {formula.fiber_source or 'Source not listed'}
            """
        )
        st.markdown("**Minerals and physical properties**")
        st.markdown(
            f"""
- **Na / K / Mg:** {formula.sodium_mg or 'NL'} mg / {formula.potassium_mg or 'NL'} mg / {formula.magnesium_mg or 'NL'} mg
- **Ca / P:** {formula.calcium_mg or 'NL'} mg / {formula.phosphorus_mg or 'NL'} mg
- **Osmolality:** {formula.osmolality or 'NL'}
- **Water:** {formula.water_percent or 'NL'}
            """
        )

    if mode == "Calorie-Centric":
        theoretical_volume = target.calories_kcal / c_density
        theoretical_cartons = theoretical_volume / formula.amount_ml
        st.markdown(
            f"""
- **Calorie density:** {formula.calories_kcal:g} ÷ {formula.amount_ml:g} = **{c_density:.3f} kcal/mL**
- **Theoretical volume:** {target.calories_kcal:g} ÷ {c_density:.3f} = **{theoretical_volume:,.1f} mL**
- **Theoretical cartons:** {theoretical_volume:,.1f} ÷ {formula.amount_ml:g} = **{theoretical_cartons:.2f} cartons**
            """
        )
    else:
        theoretical_volume = target.protein_g / p_density
        theoretical_cartons = theoretical_volume / formula.amount_ml
        st.markdown(
            f"""
- **Protein density:** {formula.protein_g:g} ÷ {formula.amount_ml:g} = **{p_density:.4f} g/mL**
- **Theoretical volume:** {target.protein_g:g} ÷ {p_density:.4f} = **{theoretical_volume:,.1f} mL**
- **Theoretical cartons:** {theoretical_volume:,.1f} ÷ {formula.amount_ml:g} = **{theoretical_cartons:.2f} cartons**
            """
        )

    st.markdown(f"**Recommended whole cartons:** {rec.cartons}")
    formula_calories = rec.cartons * formula.calories_kcal
    formula_protein = rec.cartons * formula.protein_g
    st.markdown(
        f"""
- Formula calories: {rec.cartons} × {formula.calories_kcal:g} = **{formula_calories:,.0f} kcal**
- Formula protein: {rec.cartons} × {formula.protein_g:g} = **{formula_protein:,.1f} g**
        """
    )

    if rec.uses_pro_stat:
        st.caption("Pro-Stat serving volume was not provided in the source specification, so displayed volume includes the base formula only.")
        st.markdown(
            f"""
- Pro-Stat calories: {rec.pro_stat_servings} × {PRO_STAT_CALORIES:g} = **{rec.pro_stat_servings * PRO_STAT_CALORIES:,.0f} kcal**
- Pro-Stat protein: {rec.pro_stat_servings} × {PRO_STAT_PROTEIN:g} = **{rec.pro_stat_servings * PRO_STAT_PROTEIN:,.1f} g**
- Combined calories: **{rec.actual_calories_kcal:,.0f} kcal**
- Combined protein: **{rec.actual_protein_g:,.1f} g**
            """
        )

    st.markdown(
        f"""
- **Calorie variance:** {rec.actual_calories_kcal:,.0f} − {target.calories_kcal:,.0f} = **{signed(rec.calorie_variance, 'kcal')}**
- **Protein variance:** {rec.actual_protein_g:,.1f} − {target.protein_g:,.1f} = **{signed(rec.protein_variance, 'g', 1)}**
- **Normalized calorie error:** |{rec.calorie_variance:,.0f}| ÷ {tolerance.calories_kcal:g} = **{rec.normalized_calorie_error:.3f}**
- **Normalized protein error:** |{rec.protein_variance:,.1f}| ÷ {tolerance.protein_g:g} = **{rec.normalized_protein_error:.3f}**
- **Weighted score ({mode}):** **{rec.score:.3f}** — lower is better
        """
    )
