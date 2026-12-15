# Round 2 critic review (branch task-c, commit 559e79e)

59 tests pass. I re-ran every round-1 repro and probed for new problems.

## Scores
1. Correctness: 4/5. All round-1 bugs are fixed. Two small silent-wrong inputs remain (issues A and B).
2. Tests: 4/5. Exact outputs are asserted, the new edge cases are covered, and nothing is tautological. The two new cases below are not covered.
3. Clarity: 5/5. The contract comment, docstrings, MAX_FACTOR and the documented rounding and compound rules are all clear.

## Round-1 issues
- **1. Ranges: resolved.** `"2-3 eggs"` x2 -> `"4-6 eggs"`. `"1 1/2-2 cups"` -> `"3-4 cups"`. `"1/2-1 cup"` x2 -> `"1-2 cup"`. `"5 - 10 minutes"` x2 -> `"10 - 20 minutes"`.
- **2. Unicode fractions: resolved.** `"½ tsp salt"` x2 -> `"1 tsp salt"`. `"1½ cups flour"` x3 -> `"4.5 cups flour"`. `"1½ cups flour"` x2 -> `"3 cups flour"`. `"⅓ cup"` x3 -> `"1 cup"`. Decimal output is documented.
- **3. Thousands separators: resolved.** `"1,000 g flour"` x0.5 -> `"500 g flour"`. `"12,345 g"` x2 -> `"24,690 g"`.
- **4. Number formatting: resolved.** `"200 g flour"` x1e12 -> `"200000000000000 g flour"`. x1e-6 -> `"0.0002 g flour"`. `"1 egg"` x0.001 -> `"0.001 egg"`. factor=1000001 -> 422, and factor=1000000 -> 200.
- **5. Compound quantities: resolved.** `"2x3 cm"` and `"2 x 4 eggs"` are returned unchanged. `"2 extra large eggs"` -> `"4 extra large eggs"`, so the compound guard does not misfire on words starting with x.
- **6. Rounding: resolved.** `"1 3/4 cups"` x1.5 -> `"2.63 cups"` (half-up), and the rule is documented.
- **7. Test gaps: resolved.** The cases are covered.
- **Unchanged and fine:** `"3 eggs"` x0.5 -> `"1.5 eggs"`, `"1.5kg potatoes"` -> `"3kg potatoes"`, `"200g"` -> `"400g"`, factor 1 is identity.

## New issues
A. **Comma decimals and malformed groups are mis-scaled silently (medium).** The comma is treated as a thousands separator or as plain text:
   - `"1,5 kg potatoes"` x2 -> `"2,5 kg potatoes"`. Expected `"3 kg potatoes"`, or the line left unchanged.
   - `"1,00 g"` x2 -> `"2,00 g"`. `"1,0000 g"` x2 -> `"2,0000 g"`. Expected: unchanged, or scaled correctly.
   - A silent half-scale is worse than leaving the line unchanged. A minimal fix: if the number is followed by `,` and 1-2 or 4+ digits, return the line unchanged.
B. **Hyphenated mixed numbers are read as ranges (medium).** `"1-1/2 cups flour"` x2 -> `"2-1 cups flour"`. Expected `"3 cups flour"`. This notation is common in US recipes. Fix: parse `\d+-\d+/\d+` as a mixed number before the range alternative. A range whose end is smaller than its start is a sign of this bug.
C. **Low severity, no action needed unless trivial:**
   - `"5e-324"` and `"1e-320"` factors return a 300-character decimal string. That is harmless because the factor is cap-bounded only on the upper side.
   - `"1/2 cup - 1 cup"` x2 -> `"1 cup - 1 cup"`. Only the first quantity scales and `"- 1 cup"` is treated as a range. This is a rare form.
   - `"2019 vintage wine"` -> `"4038 vintage wine"`, `"7-Up 1 can"` -> `"14-Up 1 can"`, and `"2-inch piece"` -> `"4-inch piece"`. These follow from the documented leading-number rule.

Please fix A and B and add exact-output tests for them. Both are small regex or guard changes.

VERDICT: REVISE
