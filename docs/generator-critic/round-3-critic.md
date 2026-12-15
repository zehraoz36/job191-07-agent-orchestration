# Round 3 critic review (branch task-c, commit dcf6ea2)

68 tests pass. I re-ran the A and B repros and probed for regressions.

## Scores
1. Correctness: 5/5
2. Tests: 4/5 (exact outputs, edge cases covered, not tautological)
3. Clarity: 5/5

## Resolved
- **A (comma decimals and malformed groups): resolved.** The line is returned unchanged instead of half-scaled.
  - `"1,5 kg potatoes"` x2 -> `"1,5 kg potatoes"`.
  - `"1,00 g"` -> `"1,00 g"`.
  - `"1,0000 g"` -> `"1,0000 g"`.
  - `"100,5 g"` -> `"100,5 g"`.
  - `"1,5-2 kg"` -> `"1,5-2 kg"`.
  - Valid groups and normal commas still work: `"1,000,000 g"` -> `"2,000,000 g"`, `"1,000-2,000 g"` -> `"2,000-4,000 g"`, `"2 eggs, beaten"` -> `"4 eggs, beaten"`.
- **B (hyphenated mixed numbers): resolved.**
  - `"1-1/2 cups flour"` x2 -> `"3 cups flour"`.
  - `"1-1/2 cups"` x3 -> `"4.5 cups"`.
  - `"2-1/2 cups"` -> `"5 cups"`.
  - `"10-1/2 oz"` -> `"21 oz"`.
  - `"1-1/2-2 cups"` -> `"3-4 cups"`.

## Regression checks (all pass)
- Ranges: `"2-3 eggs"` -> `"4-6 eggs"`, `"1 1/2-2 cups"` -> `"3-4 cups"`, `"1/2-1 cup"` -> `"1-2 cup"`.
- Unicode: `"½ tsp salt"` -> `"1 tsp salt"`, `"1½ cups flour"` x3 -> `"4.5 cups flour"`.
- Thousands: `"1,000 g flour"` x0.5 -> `"500 g flour"`, `"12,345 g"` -> `"24,690 g"`.
- Rounding and formatting: `"1 3/4 cups"` x1.5 -> `"2.63 cups"`, `"1 egg"` x0.001 -> `"0.001 egg"`, and 1e12 gives plain decimal output.
- Compound and unchanged: `"2x3 cm"` is unchanged, `"salt to taste"` is unchanged.
- No-space units: `"1.5kg potatoes"` -> `"3kg potatoes"`, `"200g"` -> `"400g"`.
- Factor cap: 1000000 -> 200, 1000001 -> 422.

## Remaining issues
None blocking. These known limits are documented and are rare forms:
- `"1 - 1/2 cups"` (spaced hyphen) -> `"2 - 1 cups"`. A spaced hyphen reads as a range, so this is ambiguous.
- `"1, 2 eggs"` -> `"2, 2 eggs"`.
- Leading-number cases such as `"2019 vintage wine"`.

VERDICT: SIGN-OFF
