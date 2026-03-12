# FitMeal Planner (Flask)

Planificateur de repas hebdomadaire avec filtres de régimes, ingrédients (DLUO), et style sport.

## Installation
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate
pip install -r requirements.txt

## Lancer
flask --app app.py run
# ou
python app.py

## Config (optionnel)
# Variables d'env possibles
# SECRET_KEY=change-me
# DATABASE_URL=sqlite:///meals.db