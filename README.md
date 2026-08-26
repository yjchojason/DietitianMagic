# Dietitian Formula Recommendation Calculator

Responsive Streamlit MVP for ranking whole-container nutrition formula recommendations against calorie and protein targets.

## Features

- Calorie-Centric and Protein-Centric ranking
- User-editable calorie and protein tolerances
- Top 10 formula recommendations
- Optional balanced combined ranking of formula-only and Formula + Pro-Stat recommendations
- Whole-container / whole-serving search only
- Multi-select filtering by route, clinical purpose, energy density, fiber profile, protein form, and dietary pattern
- Supplied 16-product adult enteral formula dataset with macro sources, minerals, osmolality, and water content
- Add, edit, delete, and reset formulas
- Browser `localStorage` persistence for formula customizations and calculator settings
- Expandable calculation details
- Mobile-friendly responsive UI
- No patient identifiers collected or persisted
- Unit tests for core calculation logic

## Run locally

Python 3.10+ is recommended.

```bash
python -m venv .venv
```

Activate the environment:

**Windows**
```bash
.venv\Scripts\activate
```

**macOS / Linux**
```bash
source .venv/bin/activate
```

Install dependencies:

```bash
pip install -r requirements.txt
```

Run the app:

```bash
streamlit run app.py
```

Run tests:

```bash
pytest -q
```

## Streamlit Community Cloud

1. Push this folder to a GitHub repository.
2. In Streamlit Community Cloud, create a new app from that repository.
3. Set the main file path to `app.py`.
4. Deploy. `requirements.txt` installs the dependencies automatically.

## Persistence note

Formula customizations and calculation settings are stored in the user's browser via `localStorage` using `streamlit-js-eval`. Nutrition targets are intentionally not persisted.

## Clinical use statement

This calculator is intended as a nutrition calculation support tool. Clinical appropriateness should be determined by the treating healthcare professional.
