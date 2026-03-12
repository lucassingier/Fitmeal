import os
from datetime import date, datetime, timedelta

from flask import Flask, render_template, request, redirect, url_for, flash
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy import and_

app = Flask(__name__)
app.config['SECRET_KEY'] = os.environ.get('SECRET_KEY', 'dev-key-change-me')
app.config['SQLALCHEMY_DATABASE_URI'] = os.environ.get('DATABASE_URL', 'sqlite:///meals.db')
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db = SQLAlchemy(app)
NEAR_DAYS = 2  # J-2: alerte "bientôt"
# Constantes
ING_CATEGORIES = ['feculent', 'proteine', 'lipide', 'legume', 'fruit']
DIETS = ['omnivore', 'vegetarien', 'vegan', 'sans_gluten', 'keto', 'paleo', 'halal', 'casher']

# Modèles
class Meal(db.Model):
    __tablename__ = 'meals'
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(120), nullable=False)
    diet = db.Column(db.String(20), nullable=False, default='omnivore')
    notes = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    ingredients = db.relationship('Ingredient', secondary='meal_ingredients', backref='meals', lazy='joined')

class Ingredient(db.Model):
    __tablename__ = 'ingredients'
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    category = db.Column(db.String(20), nullable=False)  # feculent/proteine/lipide/legume/fruit
    expires_on = db.Column(db.Date)

class MealIngredient(db.Model):
    __tablename__ = 'meal_ingredients'
    meal_id = db.Column(db.Integer, db.ForeignKey('meals.id'), primary_key=True)
    ingredient_id = db.Column(db.Integer, db.ForeignKey('ingredients.id'), primary_key=True)
    quantity = db.Column(db.String(50))
    unit = db.Column(db.String(20))

class MealPlan(db.Model):
    __tablename__ = 'meal_plans'
    id = db.Column(db.Integer, primary_key=True)
    date = db.Column(db.Date, nullable=False)
    slot = db.Column(db.String(10), nullable=False)  # 'midi' ou 'soir'
    meal_id = db.Column(db.Integer, db.ForeignKey('meals.id'), nullable=False)

    meal = db.relationship('Meal', backref='plans', lazy='joined')

# Helpers
def monday_of(d: date) -> date:
    return d - timedelta(days=d.weekday())

def parse_date(s: str | None) -> date | None:
    if not s:
        return None
    try:
        return datetime.strptime(s, "%Y-%m-%d").date()
    except ValueError:
        return None

@app.cli.command("init-db")
def init_db():
    db.create_all()
    print("Base initialisée.")

# Routes
@app.route("/")
def index():
    # Semaine
    qs_week = request.args.get('week_start')
    chosen = parse_date(qs_week) or date.today()
    week_start = monday_of(chosen)

    # Filtre régime
    diet_filter = request.args.get('diet', 'all')

    week_end = week_start + timedelta(days=7)
    q = MealPlan.query.join(Meal).filter(
        and_(MealPlan.date >= week_start, MealPlan.date < week_end)
    )
    if diet_filter != 'all':
        q = q.filter(Meal.diet == diet_filter)

    plans = q.all()

    # Indexation par (date, slot)
    grid = {}
    for p in plans:
        key = (p.date, p.slot)
        grid.setdefault(key, [])
        grid[key].append(p)

    # Drapeaux: conservation expirée + "à consommer avant"
    expired_map = {}
    consume_by_map = {}
    due_state_map = {}  # ok | soon | overdue
    today = date.today()

    for p in plans:
        ings = p.meal.ingredients

        # Conservation expirée si un ingrédient expire avant la date planifiée
        has_expired = any(
            (ing.expires_on is not None) and (ing.expires_on < p.date) for ing in ings
        )
        expired_map[p.id] = has_expired

        # "À consommer avant" = plus proche DLUO parmi les ingrédients
        dates = [ing.expires_on for ing in ings if ing.expires_on]
        if dates:
            dby = min(dates)
            consume_by_map[p.id] = dby
            # Etat d'urgence (nécessite NEAR_DAYS défini au module, ex: NEAR_DAYS = 2)
            if dby < today:
                due_state_map[p.id] = 'overdue'
            elif (dby - today).days <= NEAR_DAYS:
                due_state_map[p.id] = 'soon'
            else:
                due_state_map[p.id] = 'ok'

    days = [week_start + timedelta(days=i) for i in range(7)]
    prev_week = (week_start - timedelta(days=7)).isoformat()
    next_week = (week_start + timedelta(days=7)).isoformat()

    return render_template(
        "index.html",
        days=days,
        grid=grid,
        prev_week=prev_week,
        next_week=next_week,
        week_start=week_start,
        diets=['all'] + DIETS,
        current_diet=diet_filter,
        expired_map=expired_map,
        consume_by_map=consume_by_map,
        due_state_map=due_state_map
    )

@app.route("/meal/new", methods=["GET", "POST"])
def add_meal():
    if request.method == "POST":
        title = request.form.get('title', '').strip()
        diet = request.form.get('diet', 'omnivore')
        notes = request.form.get('notes', '').strip()

        plan_date = parse_date(request.form.get('plan_date'))
        slot = request.form.get('slot', 'midi')

        if not title:
            flash("Veuillez renseigner un titre de repas.", "error")
            return redirect(request.url)

        if diet not in DIETS:
            flash("Régime invalide.", "error")
            return redirect(request.url)

        # Construire la liste d'ingrédients à partir des lignes dynamiques
        names = request.form.getlist('ing_name[]')
        cats = request.form.getlist('ing_category[]')
        exps = request.form.getlist('ing_expires[]')
        qtys = request.form.getlist('ing_qty[]')
        units = request.form.getlist('ing_unit[]')

        meal = Meal(title=title, diet=diet, notes=notes)
        db.session.add(meal)
        db.session.flush()  # pour obtenir meal.id

        # Calcul "à consommer avant" = plus proche DLUO parmi les ingrédients
        min_expires = None

        for i in range(len(names)):
            n = (names[i] or "").strip()
            c = cats[i] if i < len(cats) else ''
            e = parse_date(exps[i]) if i < len(exps) else None
            q = (qtys[i] or "").strip() if i < len(qtys) else None
            u = (units[i] or "").strip() if i < len(units) else None

            if not n:
                continue
            if c not in ING_CATEGORIES:
                c = 'legume'  # défaut

            if e and (min_expires is None or e < min_expires):
                min_expires = e

            ing = Ingredient(name=n, category=c, expires_on=e)
            db.session.add(ing)
            db.session.flush()
            link = MealIngredient(meal_id=meal.id, ingredient_id=ing.id, quantity=q or None, unit=u or None)
            db.session.add(link)

        # Planification
        if plan_date and slot in ['midi', 'soir']:
            # Option: remplacer s'il existe déjà un plan pour ce créneau
            existing = MealPlan.query.filter_by(date=plan_date, slot=slot).first()
            if existing:
                existing.meal_id = meal.id
            else:
                plan = MealPlan(date=plan_date, slot=slot, meal_id=meal.id)
                db.session.add(plan)

        db.session.commit()

        # Notifications après confirmation du repas
        flash("Repas créé et planifié !", "success")
        if min_expires:
            flash(f"Info: ce plat est à consommer avant le {min_expires.strftime('%d/%m/%Y')}.", "success")
        else:
            flash("Info: aucune DLUO saisie pour les ingrédients, impossible de calculer une date de consommation maximale.", "error")

        return redirect(url_for('index', week_start=monday_of(plan_date or date.today()).isoformat()))

    # GET
    default_date = request.args.get('date')
    default_slot = request.args.get('slot', 'midi')
    return render_template(
        "add_meal.html",
        ing_categories=ING_CATEGORIES,
        diets=DIETS,
        default_date=default_date,
        default_slot=default_slot
    )

@app.route("/plan/<int:plan_id>/delete", methods=["POST"])
def delete_plan(plan_id):
    plan = MealPlan.query.get_or_404(plan_id)
    week = monday_of(plan.date).isoformat()
    db.session.delete(plan)
    db.session.commit()
    flash("Plan supprimé.", "success")
    return redirect(url_for('index', week_start=week))

@app.route("/meal/<int:meal_id>/delete", methods=["POST"])
def delete_meal(meal_id):
    meal = Meal.query.get_or_404(meal_id)
    week = date.today().isoformat()
    # Supprimer plans associés aussi
    MealPlan.query.filter_by(meal_id=meal.id).delete()
    # supprimer liens + ingrédients créés pour ce repas
    # Ici on supprime seulement les liens; on laisse les ingrédients (ou on les supprime si orphelins)
    MealIngredient.query.filter_by(meal_id=meal.id).delete()
    db.session.delete(meal)
    db.session.commit()
    flash("Repas supprimé.", "success")
    return redirect(url_for('index', week_start=monday_of(date.today()).isoformat()))

if __name__ == "__main__":
    with app.app_context():
        db.create_all()
    app.run(debug=True)