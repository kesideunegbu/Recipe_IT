"""Recipe generation and saved-recipe endpoints."""

import json
import math

from flask import Blueprint, current_app, g, jsonify, request

from auth import login_required
from db import get_db
from generator import GenerationError

bp = Blueprint("recipes", __name__, url_prefix="/api/recipes")

MAX_INGREDIENTS = 30
MAX_INGREDIENT_LENGTH = 50
MAX_NOTE_LENGTH = 200
# Letters in any language, digits, spaces and a little punctuation
# ("half-and-half", "baker's yeast", "salt & pepper", "1/2 lemon").
_ALLOWED_PUNCTUATION = set(" -'&,./()")


def clean_ingredients(value):
    """Return (ingredients, error_message)."""
    if not isinstance(value, list) or not value:
        return None, "Add at least one ingredient."
    if len(value) > MAX_INGREDIENTS:
        return None, f"Use at most {MAX_INGREDIENTS} ingredients."

    cleaned = []
    for item in value:
        if not isinstance(item, str):
            return None, "Each ingredient must be text."
        name = " ".join(item.split()).lower()
        if not name:
            continue
        if len(name) > MAX_INGREDIENT_LENGTH:
            return None, f"Ingredient names can be at most {MAX_INGREDIENT_LENGTH} characters."
        if not all(ch.isalnum() or ch in _ALLOWED_PUNCTUATION for ch in name):
            return None, f"\"{name}\" contains characters that aren't allowed."
        if name not in cleaned:
            cleaned.append(name)

    if not cleaned:
        return None, "Add at least one ingredient."
    return cleaned, None


def _optional_int(data, key, low, high, default):
    """Return (value, error_message) for an optional whole-number field."""
    value = data.get(key, default)
    if value is None:
        return default, None
    # bool is a subclass of int in Python; reject true/false explicitly.
    if isinstance(value, bool) or not isinstance(value, int) or not low <= value <= high:
        return None, f"{key} must be a whole number from {low} to {high}."
    return value, None


def _slow_down_message(wait):
    if wait < 90:
        when = f"{wait} second{'s' if wait != 1 else ''}"
    elif wait < 90 * 60:
        when = f"{math.ceil(wait / 60)} minutes"
    else:
        when = f"{math.ceil(wait / 3600)} hours"
    return f"You're making recipes too quickly. Try again in {when}."


def _optional_note(data):
    """The user's free-text wish ("a 20-minute dinner"). Return (note, error)."""
    note = data.get("note")
    if note is None:
        return None, None
    if not isinstance(note, str):
        return None, "note must be text."
    note = " ".join(note.split())
    if len(note) > MAX_NOTE_LENGTH:
        return None, f"Keep your request under {MAX_NOTE_LENGTH} characters."
    if not note.isprintable():
        return None, "note contains characters that aren't allowed."
    return note or None, None


@bp.post("/generate")
@login_required
def generate():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify(error="Send the ingredients as JSON."), 400

    ingredients, error = clean_ingredients(data.get("ingredients"))
    if error:
        return jsonify(error=error), 400
    servings, error = _optional_int(data, "servings", 1, 12, default=2)
    if error:
        return jsonify(error=error), 400
    max_minutes, error = _optional_int(data, "max_minutes", 5, 240, default=None)
    if error:
        return jsonify(error=error), 400
    note, error = _optional_note(data)
    if error:
        return jsonify(error=error), 400

    generator = current_app.extensions.get("recipe_generator")
    if generator is None:
        return jsonify(error="Recipe generation is not available right now."), 503

    # Checked after validation, so bad input never uses up a user's allowance.
    allowed, wait = current_app.extensions["generate_limiter"].hit(g.user_id)
    if not allowed:
        response = jsonify(error=_slow_down_message(wait))
        response.headers["Retry-After"] = str(wait)
        return response, 429

    try:
        recipes, model = generator.generate(ingredients, servings, max_minutes, note)
    except GenerationError as exc:
        return jsonify(error=exc.message), exc.status

    return jsonify(recipes=recipes, ingredients=ingredients, model=model), 200


def _saved_recipe(row, ingredients):
    return {
        "id": row["id"],
        "title": row["title"],
        "description": row["description"],
        "steps": json.loads(row["steps"]),
        "prep_minutes": row["prep_minutes"],
        "servings": row["servings"],
        "source_ingredients": json.loads(row["source_ingredients"]),
        "model": row["model"],
        "created_at": row["created_at"],
        "ingredients": ingredients,
    }


@bp.get("")
@login_required
def list_saved():
    db = get_db()
    rows = db.execute(
        "SELECT * FROM recipes WHERE user_id = ? ORDER BY created_at DESC, id DESC",
        (g.user_id,),
    ).fetchall()
    if not rows:
        return jsonify(recipes=[])

    recipe_ids = [row["id"] for row in rows]
    placeholders = ",".join("?" for _ in recipe_ids)
    ingredient_rows = db.execute(
        f"""SELECT recipe_id, name, amount, in_pantry
            FROM recipe_ingredients
            WHERE recipe_id IN ({placeholders})
            ORDER BY recipe_id, position""",
        recipe_ids,
    ).fetchall()
    ingredients_by_recipe = {recipe_id: [] for recipe_id in recipe_ids}
    for ingredient in ingredient_rows:
        ingredients_by_recipe[ingredient["recipe_id"]].append({
            "name": ingredient["name"],
            "amount": ingredient["amount"],
            "in_pantry": bool(ingredient["in_pantry"]),
        })

    return jsonify(recipes=[
        _saved_recipe(row, ingredients_by_recipe[row["id"]]) for row in rows
    ])


@bp.post("")
@login_required
def save_recipe():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify(error="Send the recipe as JSON."), 400

    title = data.get("title")
    if not isinstance(title, str) or not title.strip() or len(title.strip()) > 200:
        return jsonify(error="Recipe title must be between 1 and 200 characters."), 400
    title = title.strip()

    description = data.get("description", "")
    if not isinstance(description, str) or len(description) > 500:
        return jsonify(error="Recipe description must be at most 500 characters."), 400

    steps = data.get("steps")
    if (
        not isinstance(steps, list)
        or not steps
        or len(steps) > 50
        or any(not isinstance(step, str) or not step.strip() or len(step) > 500 for step in steps)
    ):
        return jsonify(error="Recipe steps must be a list of up to 50 non-empty steps."), 400
    steps = [step.strip() for step in steps]

    ingredients = data.get("ingredients")
    if not isinstance(ingredients, list) or not ingredients or len(ingredients) > 100:
        return jsonify(error="Recipe must include between 1 and 100 ingredients."), 400
    cleaned_recipe_ingredients = []
    for item in ingredients:
        if not isinstance(item, dict):
            return jsonify(error="Each recipe ingredient must be an object."), 400
        name = item.get("name")
        amount = item.get("amount", "")
        in_pantry = item.get("in_pantry")
        if not isinstance(name, str) or not name.strip() or len(name.strip()) > 100:
            return jsonify(error="Ingredient names must be between 1 and 100 characters."), 400
        if not isinstance(amount, str) or len(amount) > 50:
            return jsonify(error="Ingredient amounts must be at most 50 characters."), 400
        if not isinstance(in_pantry, bool):
            return jsonify(error="Each ingredient must specify whether it is in the pantry."), 400
        cleaned_recipe_ingredients.append((name.strip().lower(), amount.strip(), int(in_pantry)))

    for field in ("prep_minutes", "servings"):
        value = data.get(field)
        if value is not None and (
            isinstance(value, bool) or not isinstance(value, int) or not 1 <= value <= 1440
        ):
            return jsonify(error=f"{field} must be a whole number from 1 to 1440."), 400

    source_ingredients = data.get("source_ingredients", [])
    if source_ingredients:
        source_ingredients, error = clean_ingredients(source_ingredients)
        if error:
            return jsonify(error=error), 400
    elif source_ingredients != []:
        return jsonify(error="source_ingredients must be a list."), 400

    model = data.get("model")
    if model is not None and (not isinstance(model, str) or len(model) > 100):
        return jsonify(error="model must be at most 100 characters."), 400

    db = get_db()
    with db:
        cursor = db.execute(
            """INSERT INTO recipes
               (user_id, title, description, steps, prep_minutes, servings,
                source_ingredients, model)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                g.user_id,
                title,
                description,
                json.dumps(steps),
                data.get("prep_minutes"),
                data.get("servings"),
                json.dumps(source_ingredients),
                model,
            ),
        )
        recipe_id = cursor.lastrowid
        db.executemany(
            """INSERT INTO recipe_ingredients
               (recipe_id, position, name, amount, in_pantry)
               VALUES (?, ?, ?, ?, ?)""",
            [
                (recipe_id, position, name, amount, in_pantry)
                for position, (name, amount, in_pantry) in enumerate(cleaned_recipe_ingredients)
            ],
        )

    row = db.execute("SELECT * FROM recipes WHERE id = ?", (recipe_id,)).fetchone()
    saved = _saved_recipe(row, [
        {"name": name, "amount": amount, "in_pantry": bool(in_pantry)}
        for name, amount, in_pantry in cleaned_recipe_ingredients
    ])
    return jsonify(recipe=saved), 201


@bp.delete("/<int:recipe_id>")
@login_required
def delete_saved(recipe_id):
    db = get_db()
    cursor = db.execute(
        "DELETE FROM recipes WHERE id = ? AND user_id = ?",
        (recipe_id, g.user_id),
    )
    db.commit()
    if cursor.rowcount == 0:
        return jsonify(error="Saved recipe not found."), 404
    return jsonify(message="Recipe deleted.")
