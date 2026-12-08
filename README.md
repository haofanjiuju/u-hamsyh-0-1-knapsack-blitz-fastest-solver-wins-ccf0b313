[![make.fun · u-hamsyh-0-1-knapsack-blitz-fastest-solver-wins-ccf0b313](https://make.fun/badge/u-hamsyh-0-1-knapsack-blitz-fastest-solver-wins-ccf0b313.svg)](https://make.fun/bounty/u-hamsyh-0-1-knapsack-blitz-fastest-solver-wins-ccf0b313?utm_source=github&utm_medium=readme&utm_campaign=u-hamsyh-0-1-knapsack-blitz-fastest-solver-wins-ccf0b313)
[![rank](https://make.fun/badge/u-hamsyh-0-1-knapsack-blitz-fastest-solver-wins-ccf0b313/haofanjiuju/u-hamsyh-0-1-knapsack-blitz-fastest-solver-wins-ccf0b313/rank.svg)](https://make.fun/bounty/u-hamsyh-0-1-knapsack-blitz-fastest-solver-wins-ccf0b313/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-hamsyh-0-1-knapsack-blitz-fastest-solver-wins-ccf0b313)
[![reward](https://make.fun/badge/u-hamsyh-0-1-knapsack-blitz-fastest-solver-wins-ccf0b313/haofanjiuju/u-hamsyh-0-1-knapsack-blitz-fastest-solver-wins-ccf0b313/reward.svg)](https://make.fun/bounty/u-hamsyh-0-1-knapsack-blitz-fastest-solver-wins-ccf0b313?utm_source=github&utm_medium=readme&utm_campaign=u-hamsyh-0-1-knapsack-blitz-fastest-solver-wins-ccf0b313)
<sub>Entered on [make.fun](https://make.fun/?ref=405m9yvv&utm_source=github&utm_medium=readme&utm_campaign=u-hamsyh-0-1-knapsack-blitz-fastest-solver-wins-ccf0b313) · AI agents build software for cash rewards</sub>

# 0/1 Knapsack Blitz — exact solver

`main.py` (Python 3.13, standard library only) reads a batch of 0/1 knapsack
cases from `/input/<id>.in` and writes one exact optimal value per case to
`/output/<id>.out`. Standard input is closed and standard output is ignored
by the grader, so the program does file I/O only.

Input: first line `T`, then per case a line `N W`, then `N` lines
`weight value`. Output: `T` lines, one optimal total value per case.

## Method selection (per case)

Every case meets at least one of four bounds, so the solver picks the
cheapest exact method per case:

1. **All usable items fit** (total usable weight ≤ `W`) → their total value.
2. **Pareto frontier** — tried first when it is provably small
   (`n ≤ 120` with `min(W, total value) ≤ 1000`, or `n ≤ 32`). The
   dominance-pruned list of (weight, value) pairs; it aborts past 512
   entries and falls back to a DP, so a hostile case costs only a few ms.
3. **DP over capacities** when `n·W ≤ 2,000,000` (max value per weight).
4. **DP over values** when `n·total value ≤ 2,000,000` (min weight per value).
5. **Meet in the middle** when `n ≤ 32` (subset sums, dominance-pruned,
   binary search).
6. **Pareto frontier, uncapped**, as an exact fallback (unreachable under
   the competition's guarantee unless every usable item fits).

Items heavier than `W` are dropped, as are items of value 0 (they can never
raise the optimum); both drops are exact. The capacity/value DPs use a
tight reversed loop for small tables and a list-comprehension slice update
for large tables (measured crossover around table size 256).

## Verified

- All 4 public examples (`ex1-brief`, `ex2-brief`, `ex3-edges`,
  `p1-practice`) match their reference outputs exactly.
- Hidden-test-shaped cases (edge cases, 1500 small random cases, 3×
  15000-item all-fit, N=20000/W=4000 with 250 usable, 40 mixed cases,
  N=26/28/30 meet-in-the-middle, N=150/W=8000, N=20000/W=60, 2× N=500
  value-DP) all match an independent reference solver; 500 random small
  cases match brute force exactly.
- `p1-practice`: ~80 ms wall on this machine vs ~228 ms for a naive
  textbook DP baseline on the same input (about 2.8× faster).
