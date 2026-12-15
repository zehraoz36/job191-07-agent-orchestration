Coding agent: Claude Code (I reviewed the changes).

# Week 7 Writeup: Recipe Box Sprint

**Tool used:** I used Claude Code, not Antigravity. Its sub-agent feature let me start
several agents at the same time from one session. Each agent was a separate Claude
instance (Sonnet) with its own context, and I ran the main session as the orchestrator.

## Part I: Concurrent agents

**Tasks:** #1 Shopping list (`GET /shopping-list?ids=1,2,3`) and #2 Tag filter
(`GET /recipes?tag=breakfast`).

**Worktree setup** (the commands from the assignment, run from the repo root):
```
$ git worktree add ../recipe-task-a -b task-a
$ git worktree add ../recipe-task-b -b task-b
$ git worktree list
.../job191-07-agent-orchestration  1248f86 [main]
.../recipe-task-a                  1248f86 [task-a]
.../recipe-task-b                  1248f86 [task-b]
```
I launched Agent A (task-a) and Agent B (task-b) in the same message, so they ran at the
same time. Each one wrote its tests first, then the code, ran pytest, and committed in its
own worktree. Evidence that they ran at the same time:

| Agent | Branch | Run time | Commit | Commit time | Tests in its worktree |
|---|---|---|---|---|---|
| A | task-a | 19.7 s | `f4cd82a` Add GET /shopping-list endpoint | 11:47:27 | `9 passed` |
| B | task-b | 17.7 s | `7770b65` Add tag filter to GET /recipes | 11:47:26 | `7 passed` |

The commits were made one second apart, by two agents that were both running.

**How I kept them from colliding.** Both tasks change `main.py`, so I gave each agent fixed
rules in its prompt:
- **A** may only *append* its endpoint and helper at the **end** of `main.py`.
- **B** may only change the body and signature of the existing `list_recipes` function, and
  must **not** add code at the end of the file.
- Each agent writes tests in its **own new file** (`test_shopping_list.py`,
  `test_tag_filter.py`). Neither may edit `test_main.py`, README, docs or static files.
  If both had added tests to the end of `test_main.py`, that would have been a guaranteed
  merge conflict.
- Neither agent may push or touch another branch. I did the merging.

**Result:** `git merge --no-ff task-a` and then `git merge --no-ff task-b` both merged
cleanly with no conflicts, because the two `main.py` changes were in different places.
`pytest` on main gave `13 passed`.

**Other risks I checked:**
- **Shared database:** `DB_PATH = Path(__file__).parent / "recipes.db"`, so each
  worktree got its own SQLite file. The two test runs couldn't write into each other's
  data. If the path had been fixed (for example `~/recipes.db`), parallel test runs would
  have shared state.
- **Shared venv:** both agents used the same `.venv` from the main checkout. That was safe
  because they only read it. Installing different packages at the same time would not
  have been safe.
- **Semantic conflicts git can't see:** a clean merge doesn't prove the features work
  together, so I ran the full suite after each merge.
- **My review of the diffs:**
  - A builds `IN (?,?,?)` with an f-string. It only puts `?` marks in the string and the
    ids are passed as parameters, so it is safe. A SAST tool might still flag it.
  - B loads all rows and filters in Python. That's fine at this size, but a tags table or
    a `json_each` query would be needed for large data.

## Part II: Generator–critic loop (Task #3, ingredient scaling)

**Setup:**
- A third worktree, `../recipe-task-c` on branch `task-c`.
- A **generator** agent could edit and commit in that worktree.
- A **critic** agent was **read-only**: it could read the diff, run tests and probe
  inputs, but not edit or commit.
- Rubric: correctness, tests and clarity, each scored 1–5. The critic signs off only if no
  score is below 4 and no real correctness bug remains.
- I passed each review to the generator and each new commit to the critic. Both agents
  kept their context between rounds.

The full transcript is in [`docs/generator-critic/`](docs/generator-critic/), one file
per turn.

| Round | Generator commit | Tests | Critic scores (C/T/Cl) | Verdict |
|---|---|---|---|---|
| 1 (first draft) | `09cd50f` | 29 passed | 2 / 3 / 4 | REVISE (7 issues) |
| 2 (revision 1) | `559e79e` | 59 passed | 4 / 4 / 5 | REVISE (2 new issues) |
| 3 (revision 2) | `dcf6ea2` | 68 passed | 5 / 4 / 5 | **SIGN-OFF** |

**Round 1 critic, main findings** (I re-ran two of them myself before sending them on):
- **Ranges:** `"2-3 eggs"` ×2 → `"4-3 eggs"`. Only the first number was scaled.
- **Thousands separators:** `"1,000 g flour"` ×0.5 → `"0.5,000 g flour"`.
- **Unicode fractions:** `"½ tsp salt"` was returned unchanged.
- **Formatting:** factor 1e12 gave `"2e+14 g flour"`, and tiny factors rounded a
  quantity down to `"0 eggs"`.

My own run gave the same results:
```
['4-3 eggs', '2,000 g flour', '½ tsp salt']      # factor 2
['1-3 eggs', '0.5,000 g flour', '½ tsp salt']    # factor 0.5
```

**Round 2 generator:**
- Rewrote the parser using `Fraction` arithmetic and decimal output.
- Ranges, unicode fractions and thousands groups now work.
- Added a guard for `2x3 cm`, so it is left unchanged.
- Added a factor cap (`MAX_FACTOR`, 422 above it) and documented the rounding rule.
- Added 30 tests.

**Round 2 critic:** all 7 round-1 issues were resolved, but the new regex introduced two
silent errors:
- (A) `"1,5 kg potatoes"` ×2 → `"2,5 kg potatoes"`, so a European decimal was half-scaled.
- (B) `"1-1/2 cups flour"` ×2 → `"2-1 cups flour"`, so a US mixed number was read as a
  range.

**Round 3 generator:**
- A comma that isn't a valid thousands group now leaves the line **unchanged** rather
  than half-scaling it.
- `\d+-\d+/\d+` is parsed as a mixed number.
- The rare forms that remain are documented as known limits.

**Round 3 critic:**
- `"1-1/2 cups flour"` ×2 → `"3 cups flour"`, and `"1,5 kg"` is unchanged.
- No regressions in ranges, unicode, rounding or the cap.
- Verdict: **SIGN-OFF**.

I checked task-c myself (`68 passed`, read the final code), merged it, and ran the full
suite on main: `68 passed`.

## Autonomy levels and supervision
| Agent | Allowed | Not allowed | How I supervised |
|---|---|---|---|
| A, B (parallel) | edit + run tests + commit **in its own worktree only**, in the zone of `main.py` I assigned | editing `test_main.py`, README or docs; other branches; push | read both diffs, re-ran each branch's tests, merged them myself, ran the full suite after each merge |
| Generator | edit + test + commit in `task-c` | other files and branches; push | compared each round note with the actual commit and test run |
| Critic | read, run tests, run probe scripts | any edit or commit | reproduced its key bug claims myself before passing them on |

Nothing went to main without me merging it. The agents never had push access. All pushes
were done by me at the end.

## What I learned
- Splitting the code by area was what prevented collisions, not luck. "A appends at the
  end, B edits only `list_recipes`, each writes its own test file" turned a likely merge
  conflict into a clean auto-merge.
- Worktrees isolate files but not everything else. I had to check that the SQLite file and
  the venv weren't shared in a harmful way.
- The critic was useful because it ran real inputs, not because it read the code. Every
  finding had an input, the actual output and the expected output, which the generator
  could act on directly.
- The second round shows why one review isn't enough. The round-2 fix for thousands
  separators created the `"1,5 kg"` bug, and only a second review pass caught it.
- Even with two agents checking each other, I still verified the important claims myself,
  because a report saying "tests pass" is not the same as me running the tests.
