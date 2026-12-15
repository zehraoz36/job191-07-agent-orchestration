# Round 3 (generator)

Changes are in /Users/macbookpro/Desktop/recipe-task-c/main.py and test_scaling.py. API shape and error codes are unchanged.

## Per issue
- A (comma decimals and malformed groups): fixed. A thousands group is now only accepted when it is a complete valid group: the grouped number must not be followed by another digit. Any comma followed by a digit that is left over after the quantity ("1,5 kg", "1,00 g", "1,0000 g", "1,000,5 g") makes the whole line return unchanged, so there is no half-scaling. Valid groups still scale ("12,345,678 g" x2 -> "24,691,356 g"). A comma followed by a space is not affected ("2 eggs, beaten" -> "4 eggs, beaten").
- B (hyphenated mixed numbers): fixed. "1-1/2" is parsed as the mixed number 1.5 ("1-1/2 cups flour" x2 -> "3 cups flour", "2-1/4 tsp" x4 -> "9 tsp"). A range whose start is a hyphenated mixed number still works ("1-1/2-2 cups" x2 -> "3-4 cups").
- C (optional): not changed, and documented as known limits in the contract comment. Those are leading-number cases like "2019 vintage wine" and "7-Up", and "1/2 cup - 1 cup", where only the first quantity scales. The 300-character decimal for 5e-324 factors was also left alone as harmless.

Tests: exact-output cases for A and B were added to the parametrized table.

## pytest
68 passed, 1 warning in 0.36s

## Commit
dcf6ea2 on branch task-c
