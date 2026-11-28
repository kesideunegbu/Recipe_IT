"""Tests for the Recipe IT database schema."""

import sqlite3

import pytest

from db import SCHEMA, connect_db

TABLES = {"users", "user_preferences", "pantry_items", "recipes", "recipe_ingredients"}


@pytest.fixture
def db(tmp_path):
    connection = connect_db(tmp_path / "test.db")
    connection.executescript(SCHEMA)
    yield connection
    connection.close()


def add_user(db, email="alice@example.com"):
    return db.execute("INSERT INTO users (email, password_hash) VALUES (?, ?)",
                      (email, "test-hash")).lastrowid


def add_recipe(db, user_id):
    return db.execute("INSERT INTO recipes (user_id, title, steps) VALUES (?, ?, ?)",
                      (user_id, "Pasta", '["Boil pasta"]')).lastrowid


def test_schema_is_repeatable(db):
    user_id = add_user(db)
    db.executescript(SCHEMA)
    tables = {row[0] for row in db.execute(
        "SELECT name FROM sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite_%'")}
    assert tables == TABLES
    assert db.execute("SELECT id FROM users WHERE id = ?", (user_id,)).fetchone()[0] == user_id
    assert db.execute("PRAGMA foreign_keys").fetchone()[0] == 1
    indexes = {row[0] for row in db.execute("SELECT name FROM sqlite_master WHERE type = 'index'")}
    assert {"idx_recipes_user_created", "idx_recipe_ingredients_name"} <= indexes


def test_existing_users_preserved(tmp_path):
    connection = connect_db(tmp_path / "existing.db")
    try:
        connection.execute("CREATE TABLE users (id INTEGER PRIMARY KEY AUTOINCREMENT, email TEXT UNIQUE NOT NULL COLLATE NOCASE, password_hash TEXT NOT NULL)")
        user_id = add_user(connection)
        connection.executescript(SCHEMA)
        assert connection.execute("SELECT email FROM users WHERE id = ?", (user_id,)).fetchone()[0] == "alice@example.com"
    finally:
        connection.close()


def test_preferences(db):
    user_id = add_user(db)
    db.execute("INSERT INTO user_preferences (user_id, diet) VALUES (?, 'vegan')", (user_id,))
    row = db.execute("SELECT * FROM user_preferences WHERE user_id = ?", (user_id,)).fetchone()
    assert row["allergies"] == row["cuisines"] == "[]"
    with pytest.raises(sqlite3.IntegrityError):
        db.execute("INSERT INTO user_preferences (user_id) VALUES (?)", (user_id,))
    with pytest.raises(sqlite3.IntegrityError):
        db.execute("UPDATE user_preferences SET diet = 'invalid' WHERE user_id = ?", (user_id,))
    with pytest.raises(sqlite3.IntegrityError):
        db.execute("UPDATE user_preferences SET allergies = '{}' WHERE user_id = ?", (user_id,))


def test_pantry_items(db):
    user_id = add_user(db)
    other_id = add_user(db, "bob@example.com")
    db.execute("INSERT INTO pantry_items (user_id, name, quantity) VALUES (?, 'rice', 2)", (user_id,))
    db.execute("INSERT INTO pantry_items (user_id, name) VALUES (?, 'rice')", (other_id,))
    with pytest.raises(sqlite3.IntegrityError):
        db.execute("INSERT INTO pantry_items (user_id, name) VALUES (?, 'rice')", (user_id,))
    with pytest.raises(sqlite3.IntegrityError):
        db.execute("INSERT INTO pantry_items (user_id, name, quantity) VALUES (?, 'beans', 0)", (user_id,))
    with pytest.raises(sqlite3.IntegrityError):
        db.execute("INSERT INTO pantry_items (user_id, name) VALUES (9999, 'rice')")


def test_recipes_and_ingredients(db):
    user_id = add_user(db)
    recipe_id = add_recipe(db, user_id)
    db.execute("INSERT INTO recipe_ingredients (recipe_id, position, name, in_pantry) VALUES (?, 0, 'pasta', 0)", (recipe_id,))
    with pytest.raises(sqlite3.IntegrityError):
        db.execute("INSERT INTO recipes (user_id, title, steps) VALUES (?, 'Bad', '{}')", (user_id,))
    with pytest.raises(sqlite3.IntegrityError):
        db.execute("UPDATE recipes SET is_favorite = 2 WHERE user_id = ?", (user_id,))
    with pytest.raises(sqlite3.IntegrityError):
        db.execute("INSERT INTO recipe_ingredients (recipe_id, position, name, in_pantry) VALUES (?, 0, 'salt', 1)", (recipe_id,))
    with pytest.raises(sqlite3.IntegrityError):
        db.execute("INSERT INTO recipe_ingredients (recipe_id, position, name, in_pantry) VALUES (?, 1, 'salt', 2)", (recipe_id,))


def test_delete_user_cascades(db):
    user_id = add_user(db)
    other_id = add_user(db, "bob@example.com")
    for owner in (user_id, other_id):
        db.execute("INSERT INTO user_preferences (user_id) VALUES (?)", (owner,))
        db.execute("INSERT INTO pantry_items (user_id, name) VALUES (?, 'rice')", (owner,))
        recipe_id = add_recipe(db, owner)
        db.execute("INSERT INTO recipe_ingredients (recipe_id, position, name, in_pantry) VALUES (?, 0, 'pasta', 1)", (recipe_id,))
    db.execute("DELETE FROM users WHERE id = ?", (user_id,))
    for table in ("user_preferences", "pantry_items", "recipes"):
        assert [row[0] for row in db.execute(f"SELECT user_id FROM {table}")] == [other_id]
    assert db.execute("SELECT COUNT(*) FROM recipe_ingredients").fetchone()[0] == 1
    assert not db.execute("PRAGMA foreign_key_check").fetchall()


def test_delete_recipe_cascades(db):
    user_id = add_user(db)
    recipe_id = add_recipe(db, user_id)
    db.execute("INSERT INTO recipe_ingredients (recipe_id, position, name, in_pantry) VALUES (?, 0, 'pasta', 1)", (recipe_id,))
    db.execute("DELETE FROM recipes WHERE id = ? AND user_id = ?", (recipe_id, user_id))
    assert not db.execute("SELECT * FROM recipe_ingredients").fetchall()
    assert db.execute("SELECT id FROM users WHERE id = ?", (user_id,)).fetchone()
