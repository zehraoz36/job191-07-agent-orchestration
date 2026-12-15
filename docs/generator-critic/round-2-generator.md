# Round 2 (generator)

All changes in /Users/macbookpro/Desktop/recipe-task-c/main.py and test_scaling.py. API shape and error codes are unchanged. The scaling now uses exact Fraction arithmetic and Decimal formatting.

## Per critic issue
1. Ranges: fixed. "2-3", "2 - 3" and en-dash ranges scale both ends and keep the separator ("2-3 eggs" x2 -> "4-6 eggs", "1 1/2-2 cups" x2 -> "3-4 cups"). "2-inch piece" still scales only the 2.
2. Unicode fractions: fixed. Single glyphs (the common vulgar fractions) are parsed, with or without a whole part ("1½" x3 -> "4.5", "½ tsp" x2 -> "1 tsp"). Output is always decimal ("4.5", not "4½"). This is a deliberate simplification and is documented.
3. Thousands separators: fixed. "1,000 g" x0.5 -> "500 g". Comma-grouped input gives comma-grouped output ("1,000" x2 -> "2,000").
4. Number formatting: fixed. Output is plain decimal with no scientific notation (1e12 -> "200000000000000 g"). A positive result that would round to 0 keeps its first significant digit ("1 egg" x0.001 -> "0.001 egg"). I also added a documented cap, factor <= 1,000,000 (MAX_FACTOR), which returns 422, so formatting stays bounded.
5. Compound quantities: guarded and documented. "2x3 cm" and "2 x 3 cm" are returned unchanged, because it is ambiguous which dimension to scale. "2 (14 oz) cans" scales only the leading count, which is documented as acceptable. Zero-denominator "1/0" is left unchanged.
6. Readability and rounding: the rule is documented in the comment block and the docstrings: half-up to 2 dp, trailing zeros dropped (the earlier banker's rounding is gone, so 1 3/4 x1.5 -> "2.63 cups"). Pluralization ("1.5 egg") and unit conversion are explicitly out of scope and documented.
7. Missing tests: added with exact outputs. They cover ranges (hyphen, spaced, en dash, mixed number, "2-inch"), unicode fractions, thousands separators, huge and tiny factors, rounding (2.63, 0.67, 1.005 -> 1.01), compound sizes, no-space units, factor=1 identity, "0 g x", leading whitespace, "3 eggs" x0.5 -> "1.5 eggs", factor over the cap (422), and factor at the cap.
Docstrings were added to _parse_qty, _format_qty, _scale_ingredient and the endpoint.

## pytest
59 passed, 1 warning in 0.35s

## Commit
559e79e on branch task-c
