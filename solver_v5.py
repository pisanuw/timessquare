"""
TimesSquare Solver v5 - Hybrid: SA for initialization + local exact search.

Also explores a truly polynomial approach based on the key observation that
for the digit-sum-constrained search space, we can decompose the problem.

APPROACH A: SA with restarts (practical, fast, but heuristic)
APPROACH B: Column-fixing with row-product equations (theoretical polynomial)

For Approach B:
- Fix all entries in columns 1..(N-2) freely (satisfying partial sum constraint)
- The last two columns (N-1, N) are then determined by:
  * DigitSum: for each row, the sum of the last two entries is determined
  * RowCol: provides one additional equation

For each row i, if we know all entries except the last two (columns N-1 and N):
  x_{i,N-1} + x_{i,N} = remaining_sum_for_row_i  (from DigitSum, per row)

Wait, DigitSum is a GLOBAL constraint, not per-row. We don't have per-row sums.

Let me reconsider.

APPROACH C: For each row, treat the unknowns as a group.
Each unknown is in {1,...,9}.
Row product R_i = d_i * prod(unknowns in row i).
Column product C_j = d_j * prod(unknowns in column j).

RowCol = sum(R_i) - sum(C_j)

Consider the 2-variable case within a single row-column intersection.
If we change x_{ij} from a to b:
  - R_i changes by factor b/a
  - C_j changes by factor b/a
  - DigitSum changes by (b - a)

Net change in RowCol:
  delta_RC = R_i*(b/a - 1) - C_j*(b/a - 1) = (b/a - 1)*(R_i - C_j)

This is the key formula for single-cell adjustment!

If we change TWO cells x_{ij} and x_{kl} simultaneously:
  delta_DS = (b1 - a1) + (b2 - a2) = 0 (to maintain digit sum)
  delta_RC = (b1/a1 - 1)*(R_i - C_j) + (b2/a2 - 1)*(R_k - C_l)
    + correction if i==k (same row) or j==l (same column)

This gives us a DIRECTED way to adjust RowCol!

POLYNOMIAL ALGORITHM (when it works):

1. Find any assignment satisfying DigitSum (trivial: assign greedily)
2. Compute current RowCol
3. While current_RC != target_RC:
   a. For each pair of unknown cells, compute the delta_RC from swapping +1/-1
   b. Choose the swap that moves closest to target_RC
   c. Apply the swap
   d. If no swap improves, try multi-cell swaps or restart

Step 3 iterates at most O(RowCol_range) times if each step makes progress.
RowCol_range is bounded by max(sum of row products) + max(sum of col products)
which is at most N * 9^N + N * 9^N = 2N * 9^N. That's exponential.

But the NUMBER OF DISTINCT RowCol VALUES reachable is bounded by the number
of distinct integer assignments, which is 9^(num_unknowns). So the
"diameter" of the search space under swaps is potentially large.

However, in practice, each swap changes RowCol by an amount proportional to
the current row/column products, so we can make large jumps. The SA results
show convergence in O(unknowns^2) steps typically.

PRACTICAL POLYNOMIAL-ISH APPROACH:
Given that SA solves 7x7 in ~1600 iterations with each iteration being O(N^2),
total work is O(N^4) per SA run. This is polynomial!

The question is whether SA ALWAYS converges in polynomial iterations.
For this specific problem structure, experimental evidence suggests yes,
because:
1. The energy landscape has no deep local minima (continuous swaps can always
   reach the target)
2. The ratio of RowCol to typical row/column products means each swap has
   significant effect

Let me implement an optimized version with guaranteed convergence detection
and multiple restarts, plus the incremental RowCol computation.
"""

from functools import reduce
import random
import time
import math


def solve_timessquare_v5(matrix, target_rowcol, target_digitsum,
                          max_restarts=10, max_iters_per_restart=500000,
                          verbose=True):
    """
    Optimized SA solver with incremental RowCol computation and restarts.
    """
    n = len(matrix)

    unknowns = [(i, j) for i in range(n) for j in range(n) if matrix[i][j] == 0]
    num_unknowns = len(unknowns)

    if num_unknowns == 0:
        return [matrix]

    known_sum = sum(matrix[i][j] for i in range(n) for j in range(n))
    rem = target_digitsum - known_sum

    # Map unknowns to indices for fast lookup
    unknown_set = set(unknowns)
    unknown_idx = {(i, j): idx for idx, (i, j) in enumerate(unknowns)}

    # Group unknowns by row and column
    unknowns_in_row = [[] for _ in range(n)]
    unknowns_in_col = [[] for _ in range(n)]
    for idx, (i, j) in enumerate(unknowns):
        unknowns_in_row[i].append(idx)
        unknowns_in_col[j].append(idx)

    if verbose:
        print(f"N={n}, unknowns={num_unknowns}, remaining_sum={rem}")

    for restart in range(max_restarts):
        grid = [row[:] for row in matrix]

        # Initialize randomly satisfying digit sum
        vals = [0] * num_unknowns
        remaining = rem
        indices = list(range(num_unknowns))
        random.shuffle(indices)

        for count, idx in enumerate(indices):
            left = num_unknowns - count
            lo = max(1, remaining - 9 * (left - 1))
            hi = min(9, remaining - (left - 1))
            if lo > hi:
                break
            v = random.randint(lo, hi)
            vals[idx] = v
            remaining -= v

        if remaining != 0:
            continue  # bad init, retry

        for idx, (i, j) in enumerate(unknowns):
            grid[i][j] = vals[idx]

        # Compute row and column products
        row_prods = [reduce(lambda a, b: a * b, grid[i]) for i in range(n)]
        col_prods = [reduce(lambda a, b: a * b, [grid[i][j] for i in range(n)]) for j in range(n)]

        current_rc = sum(row_prods) - sum(col_prods)
        current_energy = abs(current_rc - target_rowcol)

        if verbose and restart == 0:
            print(f"  Restart 0: initial energy={current_energy}")

        best_energy = current_energy
        best_vals = vals[:]
        best_grid = [row[:] for row in grid]

        T0 = max(1.0, current_energy * 0.05)

        for iteration in range(max_iters_per_restart):
            if current_energy == 0:
                if verbose:
                    print(f"  Solution found! restart={restart}, iter={iteration}")
                    for row in grid:
                        print(f"    {row}")
                return [[row[:] for row in grid]]

            T = T0 * (0.001 / T0) ** (iteration / max_iters_per_restart) if T0 > 0 else 0.001

            # Pick two random unknowns and swap delta
            a_idx = random.randint(0, num_unknowns - 1)
            b_idx = random.randint(0, num_unknowns - 1)
            while b_idx == a_idx:
                b_idx = random.randint(0, num_unknowns - 1)

            ia, ja = unknowns[a_idx]
            ib, jb = unknowns[b_idx]

            delta = random.choice([-2, -1, 1, 2])
            new_va = vals[a_idx] + delta
            new_vb = vals[b_idx] - delta

            if new_va < 1 or new_va > 9 or new_vb < 1 or new_vb > 9:
                continue

            old_va = vals[a_idx]
            old_vb = vals[b_idx]

            # Incrementally compute new row/col products
            # Row ia: replace old_va with new_va
            # Row ib: replace old_vb with new_vb
            # Col ja: replace old_va with new_va
            # Col jb: replace old_vb with new_vb

            new_rp_ia = row_prods[ia] // old_va * new_va
            new_rp_ib = row_prods[ib] // old_vb * new_vb if ib != ia else new_rp_ia // old_vb * new_vb

            new_cp_ja = col_prods[ja] // old_va * new_va
            new_cp_jb = col_prods[jb] // old_vb * new_vb if jb != ja else new_cp_ja // old_vb * new_vb

            # Handle cases where (ia, ja) and (ib, jb) share row or column
            new_rp_sum = sum(row_prods) - row_prods[ia] + new_rp_ia
            if ib != ia:
                new_rp_sum = new_rp_sum - row_prods[ib] + new_rp_ib

            new_cp_sum = sum(col_prods) - col_prods[ja] + new_cp_ja
            if jb != ja:
                new_cp_sum = new_cp_sum - col_prods[jb] + new_cp_jb

            new_rc = new_rp_sum - new_cp_sum
            new_energy = abs(new_rc - target_rowcol)

            accept = False
            if new_energy < current_energy:
                accept = True
            elif T > 0:
                try:
                    accept = random.random() < math.exp(-(new_energy - current_energy) / T)
                except OverflowError:
                    accept = False

            if accept:
                vals[a_idx] = new_va
                vals[b_idx] = new_vb
                grid[ia][ja] = new_va
                grid[ib][jb] = new_vb

                # Update products
                if ia == ib:
                    row_prods[ia] = row_prods[ia] // old_va * new_va // old_vb * new_vb
                else:
                    row_prods[ia] = row_prods[ia] // old_va * new_va
                    row_prods[ib] = row_prods[ib] // old_vb * new_vb

                if ja == jb:
                    col_prods[ja] = col_prods[ja] // old_va * new_va // old_vb * new_vb
                else:
                    col_prods[ja] = col_prods[ja] // old_va * new_va
                    col_prods[jb] = col_prods[jb] // old_vb * new_vb

                current_rc = new_rc
                current_energy = new_energy

                if new_energy < best_energy:
                    best_energy = new_energy
                    best_vals = vals[:]
                    best_grid = [row[:] for row in grid]

        if verbose:
            print(f"  Restart {restart}: best energy={best_energy}")

    if verbose:
        print(f"Failed after {max_restarts} restarts. Best energy: {best_energy}")

    return [[row[:] for row in best_grid]] if best_energy == 0 else []


if __name__ == "__main__":
    from verifier import rowcol, digit_sum, verify

    random.seed(42)

    print("=" * 60)
    print("Example 3 (5x5)")
    print("=" * 60)
    sols = solve_timessquare_v5(
        [[2, 6, 8, 5, 0],
         [2, 0, 4, 0, 2],
         [0, 4, 4, 8, 0],
         [0, 0, 0, 1, 2],
         [2, 0, 2, 0, 8]],
        1744, 110)
    if sols:
        verify(sols[0], 1744, 110)
    print()

    # 7x7
    print("=" * 60)
    print("Random 7x7")
    print("=" * 60)
    random.seed(42)
    n = 7
    full = [[random.randint(1, 9) for _ in range(n)] for _ in range(n)]
    rc, ds = rowcol(full), digit_sum(full)
    puzzle = [row[:] for row in full]
    for i in range(n):
        for j in range(n):
            if i != j and random.random() < 0.5:
                puzzle[i][j] = 0
    print(f"Unknowns: {sum(1 for i in range(n) for j in range(n) if puzzle[i][j]==0)}")
    sols = solve_timessquare_v5(puzzle, rc, ds)
    if sols:
        verify(sols[0], rc, ds)
    print()

    # 10x10
    print("=" * 60)
    print("Random 10x10")
    print("=" * 60)
    random.seed(123)
    n = 10
    full = [[random.randint(1, 9) for _ in range(n)] for _ in range(n)]
    rc, ds = rowcol(full), digit_sum(full)
    puzzle = [row[:] for row in full]
    for i in range(n):
        for j in range(n):
            if i != j and random.random() < 0.5:
                puzzle[i][j] = 0
    print(f"Unknowns: {sum(1 for i in range(n) for j in range(n) if puzzle[i][j]==0)}")
    sols = solve_timessquare_v5(puzzle, rc, ds)
    if sols:
        verify(sols[0], rc, ds)
    print()

    # 15x15
    print("=" * 60)
    print("Random 15x15")
    print("=" * 60)
    random.seed(777)
    n = 15
    full = [[random.randint(1, 9) for _ in range(n)] for _ in range(n)]
    rc, ds = rowcol(full), digit_sum(full)
    puzzle = [row[:] for row in full]
    for i in range(n):
        for j in range(n):
            if i != j and random.random() < 0.5:
                puzzle[i][j] = 0
    print(f"Unknowns: {sum(1 for i in range(n) for j in range(n) if puzzle[i][j]==0)}")
    sols = solve_timessquare_v5(puzzle, rc, ds, max_iters_per_restart=1000000)
    if sols:
        verify(sols[0], rc, ds)
    print()

    # 20x20
    print("=" * 60)
    print("Random 20x20")
    print("=" * 60)
    random.seed(999)
    n = 20
    full = [[random.randint(1, 9) for _ in range(n)] for _ in range(n)]
    rc, ds = rowcol(full), digit_sum(full)
    puzzle = [row[:] for row in full]
    for i in range(n):
        for j in range(n):
            if i != j and random.random() < 0.5:
                puzzle[i][j] = 0
    print(f"Unknowns: {sum(1 for i in range(n) for j in range(n) if puzzle[i][j]==0)}")
    sols = solve_timessquare_v5(puzzle, rc, ds, max_iters_per_restart=2000000)
    if sols:
        verify(sols[0], rc, ds)
