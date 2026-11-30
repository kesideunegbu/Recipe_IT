"""Authenticated pantry ingredient endpoints."""

from flask import Blueprint, g, jsonify, request

from auth import login_required
from db import get_db
from recipes import clean_ingredients

bp = Blueprint("pantry", __name__, url_prefix="/api/pantry")


@bp.get("")
@login_required
def list_items():
    rows = get_db().execute(
        "SELECT id, name, quantity, unit FROM pantry_items "
        "WHERE user_id = ? ORDER BY name",
        (g.user_id,),
    ).fetchall()
    return jsonify(items=[dict(row) for row in rows])


@bp.post("")
@login_required
def add_items():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify(error="Send pantry ingredients as JSON."), 400
    names, error = clean_ingredients(data.get("ingredients"))
    if error:
        return jsonify(error=error), 400

    db = get_db()
    added = []
    with db:
        for name in names:
            cursor = db.execute(
                "INSERT OR IGNORE INTO pantry_items (user_id, name) VALUES (?, ?)",
                (g.user_id, name),
            )
            if cursor.rowcount:
                added.append(name)

    rows = db.execute(
        "SELECT id, name, quantity, unit FROM pantry_items "
        "WHERE user_id = ? ORDER BY name",
        (g.user_id,),
    ).fetchall()
    return jsonify(items=[dict(row) for row in rows], added=added), 201


@bp.delete("/<int:item_id>")
@login_required
def remove_item(item_id):
    db = get_db()
    cursor = db.execute(
        "DELETE FROM pantry_items WHERE id = ? AND user_id = ?",
        (item_id, g.user_id),
    )
    db.commit()
    if cursor.rowcount == 0:
        return jsonify(error="Pantry ingredient not found."), 404
    return jsonify(message="Ingredient removed.")
