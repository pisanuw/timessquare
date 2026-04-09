"""
TimesSquare Solver v4 - Column-independent decomposition.

FUNDAMENTAL INSIGHT FOR POLYNOMIAL-TIME:

Consider the RowCol formula:
  RowCol = sum_i(R_i) - sum_j(C_j)

where R_i = product of row i, C_j = product of column j.

Rewrite: sum_i(R_i) = RowCol + sum_j(C_j)

Each R_i = d_i * product of off-diagonal entries in row i
Each C_j = d_j * product of off-diagonal entries in column j

Now consider: what if we process the problem COLUMN by COLUMN?

For column j, the off-diagonal unknowns are x_{ij} for i != j.
These unknowns appear in:
  - C_j (column product): d_j * prod_{i!=j}(x_{ij})
  - R_i for each i != j: each R_i includes x_{ij} as one factor

The coupling between columns comes through the row products, since
R_i = d_i * prod_{j'!=i}(x_{ij'}) involves unknowns from ALL columns.

So columns are NOT independent through the row products.

DIFFERENT INSIGHT: Relaxation + search.

What if we relax the RowCol constraint and just satisfy DigitSum?
Then among all digit-sum-satisfying solutions, search for ones matching RowCol.

The number of ways to assign N(N-1) digits from {1..9} summing to a specific
value is huge, but maybe we can sample efficiently.

PRACTICAL INSIGHT: For the actual ACME puzzle, many entries ARE given (not just
the diagonal). The real puzzle likely has a moderate number of unknowns
(maybe 30-50% of entries), not N(N-1).

For the examples:
- Example 1: 2 unknowns out of 4 entries (50%)
- Example 2: 4 unknowns out of 9 entries (44%)
- Example 3: 10 unknowns out of 25 entries (40%)

With ~40% unknowns and the digit constraint being very tight (only 1-9),
the problem is highly constrained.

NEW APPROACH: Mixed integer programming (MIP).

Use PuLP or scipy to formulate as a MIP:
- Binary vars x_{ijd} for each unknown cell (i,j) and digit d=1..9
- Linear constraint: sum_d(x_{ijd}) = 1 for each unknown (i,j)
- Linear constraint: sum of d*x_{ijd} over all unknowns = remaining_sum
- For RowCol: approximate via linearization or use piecewise-linear

Actually, the product constraints make MIP hard. But...

LOGARITHMIC MIP APPROACH:
- For each unknown cell, introduce log(x_{ij}) = sum_d(x_{ijd} * log(d))
- Row log-product: sum_j(log(x_{ij})) for each row
- Row product: exp(sum_j(log(x_{ij})))

Still nonlinear.

LET ME TRY: Direct search with a smarter constraint.

CELL-BY-CELL with stronger propagation:

For each unknown cell (i,j), its value d affects:
1. DigitSum (linearly)
2. R_i = d * (product of other entries in row i)
3. C_j = d * (product of other entries in column j)

RowCol = sum_i(R_i) - sum_j(C_j)

When we fix cell (i,j) = d, the change in RowCol is:
  delta_RowCol = (d/old_d) * (partial_R_i_without_ij) - (d/old_d) * (partial_C_j_without_ij)
Wait, this only works if all other cells are already determined.

FINAL PRACTICAL APPROACH: Iterative improvement / local search.

1. Start with a random valid assignment (all unknowns = some digit, satisfying
   DigitSum by adjusting last entry)
2. Compute current RowCol
3. Swap/change digit values to move toward target RowCol while maintaining DigitSum
4. Repeat until target RowCol is reached

This is heuristic, not guaranteed polynomial, but should work well in practice.

ACTUALLY: Let me try something much simpler and potentially polynomial.

APPROACH: Fix all unknowns to satisfy DigitSum, then adjust to match RowCol.

For N unknowns with target sum S:
1. Set all unknowns to S/N (approximately), rounding to get sum exactly S.
2. Compute current RowCol.
3. Swap pairs of unknowns to adjust RowCol toward target.

The key question: can we always reach the target RowCol through pairwise swaps?

When we change x_{ab} from v to v', we change:
- DigitSum by (v' - v) ... to maintain, simultaneously change another entry
- R_a by factor v'/v
- C_b by factor v'/v

If we swap x_{ab}: v->v' and x_{cd}: w->w' with v'-v + w'-w = 0 (maintain sum):
  New RowCol = old RowCol + delta_R_a + delta_R_c - delta_C_b - delta_C_d

This is complex but computable. With O(N^2) unknowns, there are O(N^4) possible
swaps, and each swap changes RowCol by a computable amount. We can greedily
choose swaps that move toward the target.

Let me implement this hill-climbing approach.
"""

from functools import reduce
import random
import time
import sys


def solve_timessquare_hill(matrix, target_rowcol, target_digitsum,
                           max_iters=100000, verbose=True):
    """
    Solve TimesSquare using hill climbing with pair swaps.
    """
    n = len(matrix)
    grid = [row[:] for row in matrix]

    unknowns = [(i, j) for i in range(n) for j in range(n) if grid[i][j] == 0]
    num_unknowns = len(unknowns)

    if num_unknowns == 0:
        return [grid]

    known_sum = sum(grid[i][j] for i in range(n) for j in range(n))
    rem = target_digitsum - known_sum

    if verbose:
        print(f"N={n}, unknowns={num_unknowns}, remaining_sum={rem}")

    # Initialize: distribute remaining sum across unknowns
    base = max(1, min(9, rem // num_unknowns))
    for idx, (i, j) in enumerate(unknowns):
        grid[i][j] = base

    # Adjust to match exact sum
    current_unknown_sum = base * num_unknowns
    diff = rem - current_unknown_sum

    # Add/subtract from individual cells
    idx = 0
    while diff != 0:
        i, j = unknowns[idx % num_unknowns]
        if diff > 0:
            add = min(diff, 9 - grid[i][j])
            grid[i][j] += add
            diff -= add
        else:
            sub = min(-diff, grid[i][j] - 1)
            grid[i][j] -= sub
            diff += sub
        idx += 1
        if idx > num_unknowns * 9:
            break

    def compute_rc():
        rp = sum(reduce(lambda a, b: a * b, grid[r]) for r in range(n))
        cp = sum(
            reduce(lambda a, b: a * b, [grid[r][c] for r in range(n)])
            for c in range(n)
        )
        return rp - cp

    def compute_ds():
        return sum(grid[i][j] for i in range(n) for j in range(n))

    current_rc = compute_rc()

    if verbose:
        print(f"Initial RowCol: {current_rc}, target: {target_rowcol}, "
              f"DigitSum: {compute_ds()}")

    start = time.time()
    best_diff = abs(current_rc - target_rowcol)

    for iteration in range(max_iters):
        if current_rc == target_rowcol:
            if verbose:
                elapsed = time.time() - start
                print(f"Solution found in {iteration} iterations, {elapsed:.2f}s")
                for row in grid:
                    print(f"  {row}")
            return [[row[:] for row in grid]]

        # Try all pair swaps: change one unknown by +delta, another by -delta
        improved = False

        # Shuffle unknowns for randomness
        order = list(range(num_unknowns))
        random.shuffle(order)

        for a_idx in order:
            if improved:
                break
            ia, ja = unknowns[a_idx]
            va = grid[ia][ja]

            for b_idx in order:
                if a_idx == b_idx:
                    continue
                ib, jb = unknowns[b_idx]
                vb = grid[ib][jb]

                # Try delta = +1/-1 for cell a, -1/+1 for cell b
                for delta in [1, -1, 2, -2, 3, -3]:
                    new_va = va + delta
                    new_vb = vb - delta
                    if new_va < 1 or new_va > 9 or new_vb < 1 or new_vb > 9:
                        continue

                    # Apply
                    grid[ia][ja] = new_va
                    grid[ib][jb] = new_vb
                    new_rc = compute_rc()
                    new_diff = abs(new_rc - target_rowcol)

                    if new_diff < best_diff:
                        best_diff = new_diff
                        current_rc = new_rc
                        improved = True
                        break
                    else:
                        # Revert
                        grid[ia][ja] = va
                        grid[ib][jb] = vb

                if improved:
                    break

        if not improved:
            # Try single-cell changes that maintain digit sum via another cell
            # Or restart with random perturbation
            # Random restart: shuffle some unknowns
            for _ in range(5):
                a_idx = random.randint(0, num_unknowns - 1)
                b_idx = random.randint(0, num_unknowns - 1)
                if a_idx == b_idx:
                    continue
                ia, ja = unknowns[a_idx]
                ib, jb = unknowns[b_idx]
                delta = random.choice([-3, -2, -1, 1, 2, 3])
                new_va = grid[ia][ja] + delta
                new_vb = grid[ib][jb] - delta
                if 1 <= new_va <= 9 and 1 <= new_vb <= 9:
                    grid[ia][ja] = new_va
                    grid[ib][jb] = new_vb
                    current_rc = compute_rc()
                    best_diff = abs(current_rc - target_rowcol)

    elapsed = time.time() - start
    if verbose:
        print(f"Failed to find solution in {max_iters} iterations, {elapsed:.2f}s")
        print(f"Best RowCol diff: {best_diff}")

    return []


def solve_timessquare_simulated_annealing(matrix, target_rowcol, target_digitsum,
                                           max_iters=500000, verbose=True):
    """
    Solve using simulated annealing.
    Energy = |current_RowCol - target_RowCol|
    Move: swap delta between two unknowns (maintaining digit sum)
    """
    import math

    n = len(matrix)
    grid = [row[:] for row in matrix]

    unknowns = [(i, j) for i in range(n) for j in range(n) if grid[i][j] == 0]
    num_unknowns = len(unknowns)

    if num_unknowns == 0:
        return [grid]

    known_sum = sum(grid[i][j] for i in range(n) for j in range(n))
    rem = target_digitsum - known_sum

    if verbose:
        print(f"N={n}, unknowns={num_unknowns}, remaining_sum={rem}")

    # Initialize randomly
    vals = []
    remaining = rem
    for idx in range(num_unknowns):
        left = num_unknowns - idx
        avg = remaining / left
        v = max(1, min(9, round(avg + random.gauss(0, 1))))
        v = max(1, min(9, min(v, remaining - (left - 1))))
        v = max(1, min(9, max(v, remaining - 9 * (left - 1))))
        vals.append(v)
        remaining -= v

    # Adjust if sum is off
    diff = rem - sum(vals)
    idx = 0
    while diff != 0 and idx < num_unknowns * 20:
        ci = idx % num_unknowns
        if diff > 0 and vals[ci] < 9:
            add = min(diff, 9 - vals[ci])
            vals[ci] += add
            diff -= add
        elif diff < 0 and vals[ci] > 1:
            sub = min(-diff, vals[ci] - 1)
            vals[ci] -= sub
            diff += sub
        idx += 1

    for idx, (i, j) in enumerate(unknowns):
        grid[i][j] = vals[idx]

    def compute_rc():
        rp = sum(reduce(lambda a, b: a * b, grid[r]) for r in range(n))
        cp = sum(
            reduce(lambda a, b: a * b, [grid[r][c] for r in range(n)])
            for c in range(n)
        )
        return rp - cp

    current_rc = compute_rc()
    current_energy = abs(current_rc - target_rowcol)

    if verbose:
        print(f"Initial energy: {current_energy}")

    best_energy = current_energy
    best_grid = [row[:] for row in grid]

    start = time.time()
    T0 = max(1.0, current_energy * 0.1)
    T_min = 0.01

    for iteration in range(max_iters):
        if current_energy == 0:
            if verbose:
                elapsed = time.time() - start
                print(f"Solution found in {iteration} iterations, {elapsed:.2f}s")
                for row in grid:
                    print(f"  {row}")
            return [[row[:] for row in grid]]

        T = T0 * (T_min / T0) ** (iteration / max_iters)

        # Random move: swap delta between two unknowns
        a_idx = random.randint(0, num_unknowns - 1)
        b_idx = random.randint(0, num_unknowns - 1)
        while b_idx == a_idx:
            b_idx = random.randint(0, num_unknowns - 1)

        ia, ja = unknowns[a_idx]
        ib, jb = unknowns[b_idx]

        delta = random.choice([-3, -2, -1, 1, 2, 3])
        new_va = grid[ia][ja] + delta
        new_vb = grid[ib][jb] - delta

        if new_va < 1 or new_va > 9 or new_vb < 1 or new_vb > 9:
            continue

        old_va = grid[ia][ja]
        old_vb = grid[ib][jb]

        grid[ia][ja] = new_va
        grid[ib][jb] = new_vb

        new_rc = compute_rc()
        new_energy = abs(new_rc - target_rowcol)

        if new_energy < current_energy:
            current_energy = new_energy
            current_rc = new_rc
            if new_energy < best_energy:
                best_energy = new_energy
                best_grid = [row[:] for row in grid]
        elif T > 0 and random.random() < math.exp(-(new_energy - current_energy) / T):
            current_energy = new_energy
            current_rc = new_rc
        else:
            grid[ia][ja] = old_va
            grid[ib][jb] = old_vb

    elapsed = time.time() - start
    if verbose:
        print(f"SA: {max_iters} iterations, {elapsed:.2f}s, best energy: {best_energy}")
        if best_energy == 0:
            print("Solution found!")
            for row in best_grid:
                print(f"  {row}")

    return [[row[:] for row in best_grid]] if best_energy == 0 else []


if __name__ == "__main__":
    from verifier import rowcol, digit_sum, verify

    random.seed(42)

    print("=" * 60)
    print("Example 3 (5x5) - Hill Climbing")
    print("=" * 60)
    sols = solve_timessquare_hill(
        [[2, 6, 8, 5, 0],
         [2, 0, 4, 0, 2],
         [0, 4, 4, 8, 0],
         [0, 0, 0, 1, 2],
         [2, 0, 2, 0, 8]],
        1744, 110)
    if sols:
        verify(sols[0], 1744, 110)
    print()

    print("=" * 60)
    print("Example 3 (5x5) - Simulated Annealing")
    print("=" * 60)
    sols = solve_timessquare_simulated_annealing(
        [[2, 6, 8, 5, 0],
         [2, 0, 4, 0, 2],
         [0, 4, 4, 8, 0],
         [0, 0, 0, 1, 2],
         [2, 0, 2, 0, 8]],
        1744, 110)
    if sols:
        verify(sols[0], 1744, 110)
    print()

    # 7x7 test
    print("=" * 60)
    print("Random 7x7 - SA")
    print("=" * 60)
    random.seed(42)
    n = 7
    full = [[random.randint(1, 9) for _ in range(n)] for _ in range(n)]
    rc = rowcol(full)
    ds = digit_sum(full)
    puzzle = [row[:] for row in full]
    for i in range(n):
        for j in range(n):
            if i != j and random.random() < 0.5:
                puzzle[i][j] = 0
    unknowns_count = sum(1 for i in range(n) for j in range(n) if puzzle[i][j] == 0)
    print(f"Unknowns: {unknowns_count}")
    sols = solve_timessquare_simulated_annealing(puzzle, rc, ds, max_iters=1000000)
    if sols:
        verify(sols[0], rc, ds)
    print()

    # 10x10 test
    print("=" * 60)
    print("Random 10x10 - SA")
    print("=" * 60)
    random.seed(123)
    n = 10
    full = [[random.randint(1, 9) for _ in range(n)] for _ in range(n)]
    rc = rowcol(full)
    ds = digit_sum(full)
    puzzle = [row[:] for row in full]
    for i in range(n):
        for j in range(n):
            if i != j and random.random() < 0.5:
                puzzle[i][j] = 0
    unknowns_count = sum(1 for i in range(n) for j in range(n) if puzzle[i][j] == 0)
    print(f"Unknowns: {unknowns_count}")
    sols = solve_timessquare_simulated_annealing(puzzle, rc, ds, max_iters=2000000)
    if sols:
        verify(sols[0], rc, ds)
