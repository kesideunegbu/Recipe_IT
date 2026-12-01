"""Authenticated pantry ingredient endpoints."""

from flask import Blueprint, current_app, g, jsonify, request

from auth import login_required
from db import get_db
from generator import GenerationError
from recipes import clean_ingredients

bp = Blueprint("pantry", __name__, url_prefix="/api/pantry")
_IMAGE_TYPES = {
    "image/jpeg": lambda data: data.startswith(b"\xff\xd8\xff"),
    "image/png": lambda data: data.startswith(b"\x89PNG\r\n\x1a\n"),
    "image/webp": lambda data: len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"WEBP",
}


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


@bp.post("/recognize-image")
@login_required
def recognize_image():
    image = request.files.get("image")
    if image is None:
        return jsonify(error="Choose a fridge photo to scan."), 400

    mime_type = image.mimetype.lower()
    signature_check = _IMAGE_TYPES.get(mime_type)
    if signature_check is None:
        return jsonify(error="Use a JPEG, PNG, or WebP image."), 400

    max_bytes = current_app.config["MAX_IMAGE_BYTES"]
    image_bytes = image.stream.read(max_bytes + 1)
    if not image_bytes:
        return jsonify(error="The selected image is empty."), 400
    if len(image_bytes) > max_bytes:
        return jsonify(error="Image is too large. Choose an image under 30 MB."), 413
    if not signature_check(image_bytes):
        return jsonify(error="The file contents don't match a supported image type."), 400

    generator = current_app.extensions.get("recipe_generator")
    if generator is None:
        return jsonify(error="Fridge scanning is not available right now."), 503

    allowed, wait = current_app.extensions["scan_limiter"].hit(g.user_id)
    if not allowed:
        response = jsonify(error=f"You're scanning images too quickly. Try again in {wait} seconds.")
        response.headers["Retry-After"] = str(wait)
        return response, 429

    try:
        names, model = generator.recognize_ingredients(image_bytes, mime_type)
    except GenerationError as exc:
        return jsonify(error=exc.message), exc.status
    return jsonify(ingredients=names, model=model), 200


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
