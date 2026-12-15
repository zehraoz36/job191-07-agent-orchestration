# Round 1 critic review (branch task-c)

Existing 29 tests pass. Probed `_scale_ingredient` directly.

## Scores
1. Correctness: 2/5. Silent wrong output on common inputs (see issues 1-4).
2. Tests: 3/5. Exact outputs asserted and not tautological, but none of the failing edge cases are covered, and there is no test for factor=1, tiny/large factors, or no-space units.
3. Clarity: 4/5. Clean comment block with the contract and error codes. `_parse_qty` and `_scale_ingredient` have no docstrings. The rounding rule is not documented, and the "leading quantity only" limit is stated but not its consequences.

## Issues
1. Ranges are corrupted (high). `"2-3 eggs"`, factor 2 -> `"4-3 eggs"`. Expected `"4-6 eggs"`. `"1 1/2-2 cups"` -> `"3-2 cups"`. Either scale both ends or leave the line unchanged. Producing an inconsistent range is the worst option.
2. Unicode vulgar fractions are wrong or ignored (high). `"1½ cups flour"`, factor 3 -> `"3½ cups flour"`. Expected `"4½ cups flour"`. The same input at factor 2 gives `"2½ cups flour"` (expected `"3 cups flour"`). `"½ tsp salt"`, factor 2 -> unchanged `"½ tsp salt"`. Expected `"1 tsp salt"`. A silent no-op is wrong too: the recipe is only half-scaled.
3. Thousands separators (medium). `"1,000 g flour"`, factor 0.5 -> `"0.5,000 g flour"`. Expected `"500 g flour"`. The regex takes `1` and leaves `,000` in the rest. At factor 2 the result looks right only by coincidence.
4. Number formatting (medium). `format 'g'` gives scientific notation: `"200 g flour"` at factor 1e12 -> `"2e+14 g flour"`. Tiny factors give `"0 g flour"` and `"0 eggs"`, so the quantity is silently lost. Expected: plain decimals, and never a zero quantity from a positive input (or cap the factor with a 422).
5. Compound quantities are only partly scaled (low/medium). `"2x3 cm"` -> `"4x3 cm"`. `"2 (14 oz) cans tomatoes"` -> `"4 (14 oz) cans tomatoes"` is acceptable. Document the leading-number-only limit and the `x` case, or guard against it.
6. Output readability (low). `"1 3/4 cups"`, factor 1.5 -> `"2.62 cups"`, and `"2 cups milk"`, factor 1/3 -> `"0.67 cups milk"`. This is acceptable for the spec, but the rounding rule (2 dp, banker's rounding via `round`) is undocumented and untested beyond `0.33`. Also `"1 egg"`, factor 1.5 -> `"1.5 egg"` (no pluralization). That is out of scope, so just mention it.
7. Tests do not cover the following: ranges, unicode fractions, no-space units (`"1.5kg potatoes"` and `"200g"` work today but are untested), factor=1 identity, tiny/huge factors, `"0 g x"`, leading whitespace, and `"3 eggs"` at 0.5 -> `"1.5 eggs"`. Add the tests together with the fixes above.

Works correctly: `"1 1/2 cups milk"`, `"salt to taste"`, `"3 eggs"` at 0.5 -> `"1.5 eggs"`, `"1.5kg potatoes"` -> `"3kg potatoes"`, `"200g"`, factor=1 identity, 404/422 handling, and the original recipe left unchanged. The response shape (recipe plus `factor`) is sensible.

VERDICT: REVISE
