"""SQLite schema and connection helpers for Recipe IT."""

import sqlite3

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    email TEXT UNIQUE NOT NULL COLLATE NOCASE,
    password_hash TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS user_preferences (
    user_id INTEGER PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
    diet TEXT CHECK (diet IS NULL OR diet IN (
        'vegetarian', 'vegan', 'pescatarian', 'gluten_free',
        'dairy_free', 'halal', 'kosher')),
    allergies TEXT NOT NULL DEFAULT '[]'
        CHECK (json_valid(allergies) AND json_type(allergies) = 'array'),
    cuisines TEXT NOT NULL DEFAULT '[]'
        CHECK (json_valid(cuisines) AND json_type(cuisines) = 'array'),
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS pantry_items (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    name TEXT NOT NULL CHECK (length(name) BETWEEN 1 AND 50),
    quantity REAL CHECK (quantity IS NULL OR quantity > 0),
    unit TEXT,
    added_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (user_id, name)
);

CREATE TABLE IF NOT EXISTS recipes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    title TEXT NOT NULL CHECK (length(title) BETWEEN 1 AND 200),
    description TEXT NOT NULL DEFAULT '',
    steps TEXT NOT NULL
        CHECK (json_valid(steps) AND json_type(steps) = 'array'),
    prep_minutes INTEGER CHECK (prep_minutes IS NULL OR prep_minutes > 0),
    servings INTEGER CHECK (servings IS NULL OR servings > 0),
    source_ingredients TEXT NOT NULL DEFAULT '[]'
        CHECK (json_valid(source_ingredients) AND
               json_type(source_ingredients) = 'array'),
    model TEXT,
    is_favorite INTEGER NOT NULL DEFAULT 0 CHECK (is_favorite IN (0, 1)),
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- Newest-first listing of one user's recipes.
CREATE INDEX IF NOT EXISTS idx_recipes_user_created
    ON recipes (user_id, created_at DESC);

CREATE TABLE IF NOT EXISTS recipe_ingredients (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    recipe_id INTEGER NOT NULL REFERENCES recipes(id) ON DELETE CASCADE,
    position INTEGER NOT NULL CHECK (position >= 0),
    name TEXT NOT NULL CHECK (length(name) BETWEEN 1 AND 100),
    amount TEXT NOT NULL DEFAULT '',
    in_pantry INTEGER NOT NULL CHECK (in_pantry IN (0, 1)),
    UNIQUE (recipe_id, position)
);

-- "Recipes that use X" and shopping-list lookups by ingredient name.
CREATE INDEX IF NOT EXISTS idx_recipe_ingredients_name
    ON recipe_ingredients (name);
"""


def connect_db(database):
    """Open a SQLite connection with foreign keys enabled."""
    db = sqlite3.connect(database)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys = ON")
    return db


def get_db():
    """Reuse one connection per Flask application context."""
    from flask import current_app, g

    if "db" not in g:
        g.db = connect_db(current_app.config["DATABASE"])
    return g.db


def close_db(_exc=None):
    from flask import g

    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db():
    """Create missing tables and indexes without deleting existing data."""
    db = get_db()
    db.executescript(SCHEMA)
    db.commit()


def init_app(app):
    """Close connections after each request and create any missing tables.

    Called once from create_app() in app.py.
    """
    app.teardown_appcontext(close_db)
    with app.app_context():
        init_db()
