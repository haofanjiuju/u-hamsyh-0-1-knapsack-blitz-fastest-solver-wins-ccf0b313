"""0/1 knapsack exact solver (Python 3.13, standard library only).

Reads a batch of cases from /input/<id>.in and writes one optimal value per
case to /output/<id>.out.  Standard input is closed and standard output is
ignored by the grader, so this program does file I/O only.  The directories
are taken from MAKEFUN_INPUT_DIR / MAKEFUN_OUTPUT_DIR when set (in a
container those equal /input and /output; under the local process driver
they name the staged host directories).

Input format: first line T, then per case a line "N W", then N lines
"weight value".  Output: T lines, one exact optimal total value per case.

Method selection (the whole game): every case meets at least one of four
bounds, so per case the cheapest exact method is picked by estimated cost:

  * all usable items fit (total usable weight <= W) -> their total value.
  * n * W <= 2,000,000   -> DP over capacities (max value per weight).
  * n * total_value <= 2,000,000 -> DP over values (min weight per value).
  * n <= 32              -> meet in the middle.
  * a Pareto frontier (dominance-pruned weight/value pairs) is tried first
    whenever it is provably small (n <= 120 with min(W, total value) <=
    1000, or n <= 32); it aborts past 512 entries and falls back to a DP.
  * otherwise            -> Pareto frontier, uncapped, as an exact fallback;
                            the competition guarantees this cannot be needed
                            unless every usable item fits (handled above).

Items heavier than W are dropped, and items of value 0 are dropped (they can
never raise the optimum); both drops are exact.  The capacity/value DPs use
a tight reversed loop for small tables and a list-comprehension slice update
for large tables (measured crossover around W ~ 256).
"""

import os
import sys
from bisect import bisect_right

INF = 10 ** 30  # larger than any possible total weight (<= 20000 * 10**12)

# A DP table of this size or smaller is faster with a plain reversed loop;
# above it the comprehension slice update wins (benchmarked locally).
_COMP_MIN = 256

# Cost caps: a DP is only considered when its cell count fits the bound.
_DP_MAX_CELLS = 2000000


def _cap_loop(items, W):
    dp = [0] * (W + 1)
    for wt, val in items:
        for w in range(W, wt - 1, -1):
            nv = dp[w - wt] + val
            if nv > dp[w]:
                dp[w] = nv
    return dp[W]


def _cap_comp(items, W):
    dp = [0] * (W + 1)
    for wt, val in items:
        dp[wt:] = [a if a >= b + val else b + val
                   for a, b in zip(dp[wt:], dp[:W + 1 - wt])]
    return dp[W]


def _solve_cap(items, W):
    if W > _COMP_MIN:
        return _cap_comp(items, W)
    return _cap_loop(items, W)


def _val_loop(items, W, sumV):
    dp = [INF] * (sumV + 1)
    dp[0] = 0
    for wt, val in items:
        for v in range(sumV, val - 1, -1):
            nw = dp[v - val] + wt
            if nw < dp[v]:
                dp[v] = nw
    for v in range(sumV, -1, -1):
        if dp[v] <= W:
            return v
    return 0


def _val_comp(items, W, sumV):
    dp = [INF] * (sumV + 1)
    dp[0] = 0
    for wt, val in items:
        dp[val:] = [a if a <= b + wt else b + wt
                    for a, b in zip(dp[val:], dp[:sumV + 1 - val])]
    for v in range(sumV, -1, -1):
        if dp[v] <= W:
            return v
    return 0


def _solve_val(items, W, sumV):
    if sumV > _COMP_MIN:
        return _val_comp(items, W, sumV)
    return _val_loop(items, W, sumV)


def _solve_mitm(items, W):
    n = len(items)
    half = n // 2
    left = items[:half]
    right = items[half:]

    # All subset (weight, value) pairs of the left half that fit.
    subs = [(0, 0)]
    for wt, val in left:
        subs += [(w + wt, v + val) for w, v in subs if w + wt <= W]
    subs.sort()
    # Keep only non-dominated pairs: increasing weight, strictly increasing
    # value.  Aw[0] == 0 and Av[0] == 0, so a lookup always succeeds.
    # Pairs are sorted by (weight, value), so at equal weight the larger
    # value comes later and replaces the smaller one.
    aw = []
    av = []
    best = -1
    for w, v in subs:
        if v > best:
            best = v
            if aw and aw[-1] == w:
                av[-1] = v
            else:
                aw.append(w)
                av.append(v)

    subs2 = [(0, 0)]
    for wt, val in right:
        subs2 += [(w + wt, v + val) for w, v in subs2 if w + wt <= W]
    subs2.sort()
    ans = 0
    best2 = -1
    for w2, v2 in subs2:
        if v2 <= best2:
            continue  # dominated within the right half: a lighter pair
            # already seen is worth at least as much
        best2 = v2
        i = bisect_right(aw, W - w2) - 1
        c = v2 + av[i]
        if c > ans:
            ans = c
    return ans


def _solve_pareto(items, W, cap=512):
    # Exact: the list of (weight, value) pairs no other pair beats, built
    # item by item.  Returns None if the frontier grows past `cap`, so the
    # caller can fall back to a DP instead of paying for a huge frontier.
    # At equal weight only the largest value is kept (pairs are sorted by
    # (weight, value), so the larger value replaces the smaller one).
    frontier = [(0, 0)]
    for wt, val in items:
        new = [(w + wt, v + val) for w, v in frontier if w + wt <= W]
        if not new:
            continue
        merged = frontier + new
        merged.sort()
        frontier = []
        best = -1
        for w, v in merged:
            if v > best:
                best = v
                if frontier and frontier[-1][0] == w:
                    frontier[-1] = (w, v)
                else:
                    frontier.append((w, v))
        if cap is not None and len(frontier) > cap:
            return None
    return frontier[-1][1]


def _solve_case(items, W, sumW, sumV):
    n = len(items)
    if n == 0:
        return 0
    if sumW <= W:
        return sumV
    # Pareto frontier first when it is cheap and bounded: either the
    # frontier cannot exceed min(W, sumV) + 1 <= 1001 entries, or n is
    # small enough that meet-in-the-middle is the alternative (the frontier
    # there is usually tiny).  It aborts past 512 entries and falls through
    # to the DP / MITM choice, so a hostile case costs only a few ms.
    if (n <= 120 and (W if W < sumV else sumV) <= 1000) or n <= 32:
        ans = _solve_pareto(items, W)
        if ans is not None:
            return ans
    cap_cost = n * W
    val_cost = n * sumV
    # Meet in the middle costs roughly 2**(n/2) subsets at ~16 DP-cells each.
    mitm_cost = (1 << (n // 2 + 4)) if n <= 32 else None

    method = None
    best_cost = None
    if cap_cost <= _DP_MAX_CELLS and (best_cost is None or cap_cost < best_cost):
        best_cost = cap_cost
        method = 0
    if val_cost <= _DP_MAX_CELLS and (best_cost is None or val_cost < best_cost):
        best_cost = val_cost
        method = 1
    if mitm_cost is not None and (best_cost is None or mitm_cost < best_cost):
        best_cost = mitm_cost
        method = 2
    if method == 0:
        return _solve_cap(items, W)
    if method == 1:
        return _solve_val(items, W, sumV)
    if method == 2:
        return _solve_mitm(items, W)
    return _solve_pareto(items, W, None)


def _io_paths():
    if len(sys.argv) >= 3:
        return sys.argv[1], sys.argv[2]
    # The sandbox mounts the test's batch at /input and takes answers from
    # /output, and also names those directories in MAKEFUN_INPUT_DIR /
    # MAKEFUN_OUTPUT_DIR.  In a container the variables equal the literal
    # paths; under the local process driver they name the staged host
    # directories (there is no real /input there), so read them first.
    in_dir = os.environ.get('MAKEFUN_INPUT_DIR') or '/input'
    out_dir = os.environ.get('MAKEFUN_OUTPUT_DIR') or '/output'
    names = os.listdir(in_dir)
    name = None
    for candidate in names:
        if candidate.endswith('.in'):
            name = candidate
            break
    if name is None:
        name = names[0]
    os.makedirs(out_dir, exist_ok=True)
    return os.path.join(in_dir, name), os.path.join(
        out_dir, name[:-3] + '.out' if name.endswith('.in') else name + '.out')


def main():
    in_path, out_path = _io_paths()
    with open(in_path, 'rb') as f:
        data = f.read()
    nums = list(map(int, data.split()))
    if not nums:
        with open(out_path, 'w') as f:
            f.write('')
        return
    idx = 0
    t = nums[0]
    idx = 1
    out = []
    append_out = out.append
    for _ in range(t):
        n_in = nums[idx]
        W = nums[idx + 1]
        idx += 2
        items = []
        append_item = items.append
        sumW = 0
        sumV = 0
        for _ in range(n_in):
            w = nums[idx]
            v = nums[idx + 1]
            idx += 2
            if w <= W and v:
                append_item((w, v))
                sumW += w
                sumV += v
        append_out(str(_solve_case(items, W, sumW, sumV)))
    with open(out_path, 'w') as f:
        f.write('\n'.join(out))
        f.write('\n')


if __name__ == '__main__':
    main()
