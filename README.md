# Starter — Recipe Box

A tiny FastAPI + SQLite service with a static frontend. Your playground for concurrent
agents and a generator–critic loop.

## Setup
```bash
pip install -r requirements.txt
pytest                      # 3 tests should pass
uvicorn main:app --reload   # http://localhost:8000  (UI at /, docs at /docs)
```

## Endpoints
- `POST /recipes` `{ "title": ..., "ingredients": [...], "tags": [...] }`
- `GET /recipes` (optional `?tag=breakfast`, case-insensitive), `GET /recipes/{id}`
- `GET /shopping-list?ids=1,2,3`: merged, de-duplicated ingredient list (404 unknown id, 422 bad ids)
- `GET /recipes/{id}/scaled?factor=2`: recipe with leading quantities scaled (rules in `main.py`)

## Parallel work with git worktrees
```bash
git worktree add ../recipe-task-a -b task-a
git worktree add ../recipe-task-b -b task-b
```

## Files
- `main.py` — the app
- `static/index.html` — minimal UI
- `test_main.py`, `test_shopping_list.py`, `test_tag_filter.py`, `test_scaling.py`: pytest suites
- `docs/generator-critic/`: transcript of the generator-critic loop
- `docs/TASKS.md` — independent tasks (safe to run in parallel)
