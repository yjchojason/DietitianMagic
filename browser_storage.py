from __future__ import annotations

import hashlib
import json

import streamlit as st
from streamlit_js_eval import streamlit_js_eval

from defaults import DEFAULT_FORMULAS
from models import Formula

STORAGE_KEY = "dietitian_formula_calculator_state_v2"
EMPTY_SENTINEL = "__DIETITIAN_MAGIC_EMPTY__"
LEGACY_FORMULA_IDS = {f"formula-{index}" for index in range(1, 24)}


def _record_id(record: object) -> str:
    if isinstance(record, dict):
        return str(record.get("id", ""))
    return str(getattr(record, "id", ""))


def normalize_formula_records(records: object) -> tuple[list[Formula], bool]:
    """Return current-schema formulas and whether stale state needed migration."""
    if not isinstance(records, (list, tuple)):
        return list(DEFAULT_FORMULAS), True

    raw_records = list(records)
    if any(_record_id(record) in LEGACY_FORMULA_IDS for record in raw_records):
        return list(DEFAULT_FORMULAS), True

    current_field = "dietary_patterns"
    migrated = any(
        current_field not in record if isinstance(record, dict) else not hasattr(record, current_field)
        for record in raw_records
    )
    try:
        formulas = [Formula.from_record(record) for record in raw_records]
        formulas = [
            formula
            for formula in formulas
            if formula.name.strip()
            and formula.amount_ml > 0
            and formula.calories_kcal > 0
            and formula.protein_g > 0
        ]
    except (AttributeError, KeyError, TypeError, ValueError):
        return list(DEFAULT_FORMULAS), True

    if not formulas:
        return list(DEFAULT_FORMULAS), True
    return formulas, migrated


def default_persisted_state() -> dict:
    return {
        "formulas": [formula.to_dict() for formula in DEFAULT_FORMULAS],
        "calorie_tolerance": 50.0,
        "protein_tolerance": 5.0,
        "calculation_mode": "Calorie-Centric",
    }


def hydrate_session_from_browser() -> None:
    """Load persisted browser localStorage once, before widgets are created."""
    if st.session_state.get("browser_hydrated"):
        formulas, migrated = normalize_formula_records(st.session_state.get("formulas"))
        st.session_state.formulas = formulas
        if migrated:
            st.session_state.calculated = False
            st.session_state.pending_browser_persist = True
        return

    expression = f"localStorage.getItem({json.dumps(STORAGE_KEY)}) ?? {json.dumps(EMPTY_SENTINEL)}"
    raw = streamlit_js_eval(
        js_expressions=expression,
        want_output=True,
        key="dietitian-local-storage-loader",
    )

    # Custom components return None before their first browser callback.
    if raw is None:
        st.caption("Loading saved calculator preferences…")
        st.stop()

    persisted = default_persisted_state()
    if raw != EMPTY_SENTINEL:
        try:
            loaded = json.loads(raw)
            if isinstance(loaded, dict):
                persisted.update(loaded)
        except (json.JSONDecodeError, TypeError):
            # Fall back safely to defaults if browser data is malformed.
            pass

    try:
        formulas, _ = normalize_formula_records(persisted.get("formulas", []))
    except (KeyError, TypeError, ValueError):
        formulas = list(DEFAULT_FORMULAS)

    calorie_tolerance = float(persisted.get("calorie_tolerance", 50.0))
    protein_tolerance = float(persisted.get("protein_tolerance", 5.0))
    if calorie_tolerance <= 0:
        calorie_tolerance = 50.0
    if protein_tolerance <= 0:
        protein_tolerance = 5.0

    st.session_state.formulas = formulas
    st.session_state.calorie_tolerance = calorie_tolerance
    st.session_state.protein_tolerance = protein_tolerance
    st.session_state.calculation_mode = persisted.get("calculation_mode", "Calorie-Centric")
    if st.session_state.calculation_mode not in ("Calorie-Centric", "Protein-Centric"):
        st.session_state.calculation_mode = "Calorie-Centric"
    st.session_state.browser_hydrated = True


def current_persisted_state() -> dict:
    return {
        "formulas": [formula.to_dict() for formula in st.session_state.formulas],
        "calorie_tolerance": float(st.session_state.calorie_tolerance),
        "protein_tolerance": float(st.session_state.protein_tolerance),
        "calculation_mode": st.session_state.calculation_mode,
    }


def persist_session_to_browser() -> None:
    """Persist non-PHI configuration to browser localStorage."""
    if not st.session_state.get("browser_hydrated"):
        return

    payload = json.dumps(current_persisted_state(), separators=(",", ":"))
    digest = hashlib.sha1(payload.encode("utf-8")).hexdigest()[:12]
    js_payload = json.dumps(payload)
    expression = f"localStorage.setItem({json.dumps(STORAGE_KEY)}, {js_payload}); 'saved'"
    streamlit_js_eval(
        js_expressions=expression,
        want_output=False,
        key=f"dietitian-local-storage-save-{digest}",
    )
