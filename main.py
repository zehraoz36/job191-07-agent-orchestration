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
import unicodedata
from contextlib import closing
from decimal import ROUND_HALF_UP, Decimal, localcontext
from fractions import Fraction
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
#   200: the recipe (plus the `factor` used) with the leading quantity of each
#        ingredient multiplied by `factor`, e.g. "200 g flour" -> "400 g flour".
#   404: unknown recipe.
#   422: factor missing, not a number, <= 0, nan/inf, or > MAX_FACTOR.
#
# Quantity rules (only the number at the START of the string is scaled):
#   * integers, decimals, fractions "1/2", mixed numbers "1 1/2", unicode
#     fractions "1/2" as a single glyph, with or without a whole part ("1<half>"),
#     and thousands separators ("1,000").
#   * ranges "2-3" / "2 - 3" (hyphen or en dash): both ends are scaled.
#   * no leading number ("salt to taste"): returned unchanged.
#   * compound sizes such as "2x3 cm" or "2 x 3 cm": ambiguous (scale one
#     dimension or both?), so the line is returned unchanged.
#   * "1-1/2" is the mixed number 1.5, not a range.
#   * a comma is only a thousands separator in a valid group ("1,000", "12,345,678").
#     Comma decimals or malformed groups ("1,5 kg", "1,00 g", "1,0000 g") are
#     ambiguous, so the line is returned unchanged rather than half-scaled.
#   * a zero denominator ("1/0 cup") is not a quantity: returned unchanged.
#   * known limits: "2019 vintage wine" and "7-Up" scale their leading number;
#     "1/2 cup - 1 cup" scales only the first quantity.
#   * numbers later in the text ("2 (14 oz) cans") are NOT scaled; only the
#     count "2" is. Units are not converted and nouns are not pluralised
#     ("1 egg" x 1.5 -> "1.5 egg").
#
# Number output: exact arithmetic (Fraction), always plain decimals (never
# scientific notation, unicode fractions are emitted as decimals: 4.5).
# Rounding: half-up to 2 decimal places, trailing zeros dropped. A positive
# result that would round to 0 keeps its first significant digit instead
# ("1 egg" x 0.001 -> "0.001 egg"), so a quantity is never silently lost.
# A comma-grouped input ("1,000") yields a comma-grouped output.
MAX_FACTOR = 1_000_000

_FRAC_CHARS = "\u00bc\u00bd\u00be\u2150\u2151\u2152\u2153\u2154\u2155\u2156\u2157\u2158\u2159\u215a\u215b\u215c\u215d\u215e"
_NUM = r"(?:[0-9]{1,3}(?:,[0-9]{3})+(?![0-9])|[0-9]+)(?:\.[0-9]+)?|\.[0-9]+"
_QTY = (
    rf"(?:(?:{_NUM})\s*[{_FRAC_CHARS}]"  # 1<half>
    r"|[0-9]+(?:\s+|-)[0-9]+/[0-9]+"  # 1 1/2 and 1-1/2
    r"|[0-9]+/[0-9]+"  # 1/2
    rf"|[{_FRAC_CHARS}]"  # <half>
    rf"|{_NUM})"  # 200, 1.5, 1,000
)
_LEAD_RE = re.compile(rf"^(\s*)({_QTY})(?:(\s*[-\u2013]\s*)({_QTY}))?(.*)$", re.DOTALL)
_STRAY_COMMA_RE = re.compile(r"^,[0-9]")  # "1,5" / "1,00" / "1,0000": not a thousands group
_COMPOUND_RE = re.compile(r"^\s*[x\u00d7]\s*[0-9.]", re.IGNORECASE)


def _parse_qty(text: str) -> Fraction:
    """Parse one quantity token (see rules above) into an exact Fraction.

    Raises ZeroDivisionError for a zero denominator.
    """
    text = text.replace(",", "").replace("-", " ").strip()  # "1-1/2" is a mixed number
    for ch in (text[-1], text[0]):
        if ch in _FRAC_CHARS:
            frac = Fraction(unicodedata.numeric(ch)).limit_denominator(100)
            whole = text.replace(ch, "").strip()
            return (Fraction(whole) if whole else Fraction(0)) + frac
    if " " in text:
        whole, frac = text.split()
        return Fraction(whole) + Fraction(frac)
    return Fraction(text)


def _format_qty(value: Fraction, grouped: bool) -> str:
    """Format a non-negative Fraction as a plain decimal (rules above)."""
    with localcontext() as ctx:
        ctx.prec = 800  # enough for any float factor, even 5e-324
        d = Decimal(value.numerator) / Decimal(value.denominator)
        places = 2
        if d > 0:
            places = max(2, 1 - d.adjusted())  # keep first significant digit
        d = d.quantize(Decimal(1).scaleb(-places), rounding=ROUND_HALF_UP)
        text = format(d, ",f" if grouped else "f")
    if "." in text:
        text = text.rstrip("0").rstrip(".")
    return text


def _scale_ingredient(ingredient: str, factor: float) -> str:
    """Scale the leading quantity (or range) of one ingredient string."""
    m = _LEAD_RE.match(ingredient)
    if not m:
        return ingredient
    lead, first, sep, second, rest = m.groups()
    if _COMPOUND_RE.match(rest) or _STRAY_COMMA_RE.match(rest):
        return ingredient
    mult = Fraction(str(factor))
    try:
        parts = [_format_qty(_parse_qty(q) * mult, "," in q) for q in (first, second) if q]
    except ZeroDivisionError:
        return ingredient
    return lead + (sep or "").join(parts) + rest


@app.get("/recipes/{recipe_id}/scaled")
def scaled_recipe(
    recipe_id: int, factor: float = Query(gt=0, le=MAX_FACTOR, allow_inf_nan=False)
):
    """Return the recipe with every ingredient's leading quantity times `factor`."""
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
