# Round 1 (generator)

## Implemented
`GET /recipes/{id}/scaled?factor=N` in main.py. Returns the recipe (id, title, tags, ingredients) plus `factor`, with each ingredient's leading quantity multiplied by factor. Tests in test_scaling.py (14 new).

## Design choices
- Only the leading number is scaled, via regex. Supports integers, decimals, fractions ("1/2") and mixed numbers ("1 1/2").
- Ingredients with no leading number ("salt to taste") are returned unchanged. Zero denominators ("1/0") are left unchanged.
- Output is rounded to 2 decimals and formatted with :g, so 400.0 prints as "400" and 1/3 as "0.33".
- factor is validated with Query(gt=0, allow_inf_nan=False): missing, non-numeric, <=0, nan or inf gives 422. Unknown recipe gives 404, reusing get_recipe.
- The stored recipe is not modified.
- Known limits for the critic: units are not converted (1000 g stays g), ranges ("2-3 cups") and unicode fractions are not handled, and quantities are not singularized or pluralized.

## pytest
29 passed, 1 warning in 0.40s

## Commit
09cd50f on branch task-c
