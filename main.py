"""Recipe Box — starter app for Week 7.

A tiny FastAPI service for recipes and tags, with a static frontend. Use it as the
playground for concurrent multi-agent work and a generator-critic loop.

Run:
    pip install -r requirements.txt
    uvicorn main:app --reload
    # open http://localhost:8000/
Test:
    pytest
"""
import json
import re
import sqlite3
from contextlib import closing
from pathlib import Path

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse
from pydantic import BaseModel

BASE = Path(__file__).parent
DB_PATH = BASE / "recipes.db"

app = FastAPI(title="Recipe Box")


def get_db() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    with closing(get_db()) as conn:
        conn.execute(
            """CREATE TABLE IF NOT EXISTS recipes (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                title       TEXT NOT NULL,
                ingredients TEXT NOT NULL,  -- JSON list of strings
                tags        TEXT NOT NULL   -- JSON list of strings
            )"""
        )
        conn.commit()


init_db()


class RecipeIn(BaseModel):
    title: str
    ingredients: list[str] = []
    tags: list[str] = []


def _row_to_recipe(row: sqlite3.Row) -> dict:
    return {
        "id": row["id"],
        "title": row["title"],
        "ingredients": json.loads(row["ingredients"]),
        "tags": json.loads(row["tags"]),
    }


@app.get("/")
def index():
    return FileResponse(BASE / "static" / "index.html")


@app.post("/recipes")
def create_recipe(recipe: RecipeIn):
    with closing(get_db()) as conn:
        cur = conn.execute(
            "INSERT INTO recipes (title, ingredients, tags) VALUES (?, ?, ?)",
            (recipe.title, json.dumps(recipe.ingredients), json.dumps(recipe.tags)),
        )
        conn.commit()
        rid = cur.lastrowid
    return {"id": rid, **recipe.model_dump()}


@app.get("/recipes")
def list_recipes(tag: str | None = None):
    # Optional ?tag= filter: case-insensitive, whitespace-trimmed; an empty or
    # blank value means no filter; an unknown tag yields an empty list.
    with closing(get_db()) as conn:
        rows = conn.execute("SELECT * FROM recipes ORDER BY id").fetchall()
    recipes = [_row_to_recipe(r) for r in rows]
    wanted = tag.strip().lower() if tag else ""
    if wanted:
        recipes = [r for r in recipes if wanted in (t.strip().lower() for t in r["tags"])]
    return recipes


@app.get("/recipes/{recipe_id}")
def get_recipe(recipe_id: int):
    with closing(get_db()) as conn:
        row = conn.execute("SELECT * FROM recipes WHERE id = ?", (recipe_id,)).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="unknown recipe")
    return _row_to_recipe(row)


# --- Ingredient scaling ------------------------------------------------------
# GET /recipes/{id}/scaled?factor=2
#   200: the recipe with the leading quantity of each ingredient multiplied by
#        `factor` (e.g. "200 g flour" -> "400 g flour"). Supports integers,
#        decimals, fractions ("1/2") and mixed numbers ("1 1/2"). Ingredients
#        without a leading number ("salt to taste") are returned unchanged.
#   404: unknown recipe.  422: factor missing, not a number, or <= 0.
_QTY_RE = re.compile(r"^(\s*)(\d+\s+\d+/\d+|\d+/\d+|\d+\.\d+|\.\d+|\d+)(.*)$", re.DOTALL)


def _parse_qty(text: str) -> float:
    if " " in text.strip():
        whole, frac = text.split()
        num, den = frac.split("/")
        return int(whole) + int(num) / int(den)
    if "/" in text:
        num, den = text.split("/")
        return int(num) / int(den)
    return float(text)


def _scale_ingredient(ingredient: str, factor: float) -> str:
    m = _QTY_RE.match(ingredient)
    if not m:
        return ingredient
    lead, qty, rest = m.groups()
    try:
        value = _parse_qty(qty) * factor
    except ZeroDivisionError:
        return ingredient
    return f"{lead}{round(value, 2):g}{rest}"


@app.get("/recipes/{recipe_id}/scaled")
def scaled_recipe(recipe_id: int, factor: float = Query(gt=0, allow_inf_nan=False)):
    recipe = get_recipe(recipe_id)
    recipe["ingredients"] = [_scale_ingredient(i, factor) for i in recipe["ingredients"]]
    recipe["factor"] = factor
    return recipe


# --- Shopping list -----------------------------------------------------------
# GET /shopping-list?ids=1,2,3
#   200: {"ids": [...], "ingredients": [...]} -- ingredients of all given recipes,
#        de-duplicated (case-insensitive, whitespace-trimmed), first-seen order and
#        first-seen spelling kept; blank ingredients skipped; repeated ids ignored.
#   404: one or more ids don't exist (detail names the missing ids).
#   422: `ids` missing, empty, or not a comma-separated list of positive integers.
def _parse_ids(raw: str) -> list[int]:
    parts = [p.strip() for p in raw.split(",")]
    if not raw.strip() or not all(p.isascii() and p.isdigit() and int(p) > 0 for p in parts):
        raise HTTPException(
            status_code=422,
            detail="ids must be a comma-separated list of positive integers, e.g. ids=1,2,3",
        )
    return list(dict.fromkeys(int(p) for p in parts))


@app.get("/shopping-list")
def shopping_list(ids: str):
    wanted = _parse_ids(ids)
    marks = ",".join("?" * len(wanted))
    with closing(get_db()) as conn:
        rows = conn.execute(
            f"SELECT id, ingredients FROM recipes WHERE id IN ({marks})", wanted
        ).fetchall()
    found = {r["id"]: json.loads(r["ingredients"]) for r in rows}
    missing = [i for i in wanted if i not in found]
    if missing:
        raise HTTPException(
            status_code=404, detail="unknown recipe id(s): " + ", ".join(map(str, missing))
        )
    seen: set[str] = set()
    merged: list[str] = []
    for rid in wanted:
        for ing in found[rid]:
            name = ing.strip()
            if name and name.lower() not in seen:
                seen.add(name.lower())
                merged.append(name)
    return {"ids": wanted, "ingredients": merged}
