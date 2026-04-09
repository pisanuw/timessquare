"""
TimesSquare Solver v3 - Polynomial-time approach using linearization.

KEY MATHEMATICAL INSIGHT:

For an NxN matrix M, define:
  RowCol = sum_i(prod_j(M[i][j])) - sum_j(prod_i(M[i][j]))

Taking logarithms won't linearize this (sum of products, not product of sums).
But there's a different approach: work in the MULTIPLICATIVE domain.

INSIGHT 1: Consider each digit as a product of prime powers.
  digit d = 2^a * 3^b * 5^c * 7^d where (a,b,c,d) is from a fixed set of 9 vectors
  (for digits 1-9).

INSIGHT 2: Row products and column products are multilinear in the entries.
  But RowCol is a SUM of these products, which makes it hard.

NEW APPROACH: Relaxation to continuous domain + rounding.

Instead of requiring digits 1-9 (integer), first solve the CONTINUOUS relaxation:
find real values x_ij in [1, 9] satisfying the DigitSum and RowCol constraints.
Then round to integers.

For the 2x2 case this is exact (two linear equations).
For larger cases, we have 2 equations and many unknowns -- infinitely many
continuous solutions. We need to choose one that rounds to integers.

BETTER APPROACH: Parameterize the off-diagonal entries and use gradient methods.

Actually, let me think about this differently.

APPROACH: Convert to a SATISFIABILITY or LP problem.

For each cell (i,j) and each possible digit d in {1,...,9}, create a binary
variable x_{ijd} = 1 if cell (i,j) contains digit d.

Constraints:
1. Each cell has exactly one digit: sum_d(x_{ijd}) = 1 for each (i,j) unknown
2. DigitSum: sum_{(i,j) unknown, d} d * x_{ijd} = remaining_sum
3. RowCol: this is the hard one -- products of variables.

The RowCol constraint involves products like prod_j(sum_d(d * x_{ijd})) for
row i. This is a polynomial in the binary variables.

For LP/ILP, we'd need to linearize the products. This is possible but creates
exponentially many auxiliary variables.

PRACTICAL POLYNOMIAL APPROACH: Successive fixing with constraint propagation.

Key idea: Fix one cell at a time, and after each fix, propagate constraints to
reduce domains of other cells. If propagation is strong enough, we never
backtrack (or backtrack very rarely).

The question is: what propagation rules can we derive?

RULE 1 (DigitSum): Maintain running sum. If remaining cells have remaining sum S
and there are k cells left, each cell's domain is restricted to
[max(1, S - 9*(k-1)), min(9, S - (k-1))].

RULE 2 (Row product divisibility): For a row where only one cell is unknown,
the row product divided by the product of known cells must be in {1,...,9}.
This uniquely determines the cell.

RULE 3 (Column product divisibility): Same for columns.

RULE 4 (RowCol partial): If all rows are fully determined except row i, and
all columns are fully determined except for entries in row i, then:
  RowCol = known_rp_sum + R_i - (known_cp_sum + delta_i)
  where R_i and delta_i depend only on the unknowns in row i.

Let me implement an iterative solver that repeatedly applies these rules.

EVEN BETTER: For the problem as stated (diagonals given + DigitSum + RowCol),
the NUMBER of unknowns per row and column is at most (N-1).

When all but one cell in a row/column is known, the product constraint
can directly determine the last cell (if the required value is in {1,...,9}).

Strategy:
1. Start with known cells
2. Use DigitSum constraint to narrow all domains
3. Look for rows/columns with only one unknown -> determine it from product
4. After each determination, re-propagate
5. If stuck (no row/column has exactly one unknown), try candidate values for
   the most constrained cell and recurse

This is essentially arc consistency + unit propagation, analogous to how
Sudoku solvers work.

But the problem says we're given only DIAGONALS, DigitSum, and RowCol --
that means EVERY off-diagonal entry is unknown initially! No row or column
starts with only one unknown (for N >= 3).

So pure propagation won't get us started. We need something else.

REVISED APPROACH: Algebraic decomposition for the standard problem variant.

In the standard problem (only diagonals given), for NxN:
- N known diagonal entries
- N(N-1) unknown off-diagonal entries
- 1 DigitSum constraint
- 1 RowCol constraint

That's massively underdetermined. We have N(N-1) - 2 degrees of freedom.

For the ACME problem variant shown in examples, SOME off-diagonal entries
are also given, reducing the unknowns significantly.

Let me focus on what's actually asked: given a partially filled grid (not just
diagonals), find the missing entries.

PRACTICAL SOLUTION: Solve using a hybrid approach:
1. Domain reduction from DigitSum
2. Row-by-row backtracking with RowCol bounds pruning
3. ORDER rows by number of unknowns (fewest first) for maximum pruning

Let me also try: fix all the easy rows first (few unknowns), then the hard ones.
This way, by the time we get to hard rows, column product bounds are tighter.

Also: precompute tighter bounds by considering the RowCol contribution per row.
"""

from functools import reduce
import time
import sys
from itertools import product as cprod


def solve_timessquare_v3(matrix, target_rowcol, target_digitsum, verbose=True):
    """
    Solver with row-ordering optimization and tighter bounds.
    """
    n = len(matrix)
    grid = [row[:] for row in matrix]

    # Find unknowns per row
    row_unknowns = {}
    for i in range(n):
        cols = [j for j in range(n) if grid[i][j] == 0]
        if cols:
            row_unknowns[i] = cols

    known_sum = sum(grid[i][j] for i in range(n) for j in range(n))
    rem_sum = target_digitsum - known_sum

    if verbose:
        total_unknowns = sum(len(v) for v in row_unknowns.values())
        print(f"N={n}, total unknowns={total_unknowns}, remaining_sum={rem_sum}")
        for i in sorted(row_unknowns.keys()):
            print(f"  Row {i}: {len(row_unknowns[i])} unknowns")

    # Process rows in order of increasing number of unknowns
    row_order = sorted(row_unknowns.keys(), key=lambda i: len(row_unknowns[i]))

    if verbose:
        print(f"Row processing order: {row_order}")

    # For each row in our order, we'll enumerate feasible fillings
    # But we'll do it lazily during backtracking

    # For rows with 0 unknowns, they're already determined
    fully_known_rows = [i for i in range(n) if i not in row_unknowns]

    # Precompute row products for fully known rows
    known_rp_sum = 0
    for i in fully_known_rows:
        rp = reduce(lambda a, b: a * b, grid[i])
        known_rp_sum += rp

    # Track column partial products for known rows
    col_known_prod = [1] * n
    for i in fully_known_rows:
        for j in range(n):
            col_known_prod[j] *= grid[i][j]

    solutions = []
    nodes = [0]

    def generate_row_fillings(row_idx, max_sum, min_sum):
        """Generate feasible fillings for a row given sum bounds."""
        cols = row_unknowns[row_idx]
        k = len(cols)
        known_in_row = [grid[row_idx][j] for j in range(n) if grid[row_idx][j] != 0]
        known_prod = reduce(lambda a, b: a * b, known_in_row) if known_in_row else 1

        # Use recursive generation with pruning
        results = []

        def gen(pos, rem_min, rem_max, partial_prod, partial_vals):
            if pos == k:
                if rem_min <= 0 <= rem_max:
                    ds = sum(partial_vals)
                    rp = known_prod * partial_prod
                    results.append((ds, rp, dict(zip(cols, partial_vals))))
                return

            remaining = k - pos - 1
            for d in range(1, 10):
                new_min = rem_min - d
                new_max = rem_max - d
                # remaining cells each contribute 1-9
                if new_min > remaining * 9:
                    continue
                if new_max < remaining:
                    continue
                gen(pos + 1, new_min, new_max, partial_prod * d,
                    partial_vals + (d,))

        gen(0, min_sum, max_sum, 1, ())
        return results

    def backtrack(order_idx, rem_sum_budget, current_rp_sum, col_prods):
        nodes[0] += 1

        if nodes[0] % 500000 == 0 and verbose:
            print(f"  ... {nodes[0]} nodes at order_idx={order_idx}")

        if order_idx == len(row_order):
            if rem_sum_budget != 0:
                return False
            # All rows filled, compute column products
            cp_sum = sum(
                reduce(lambda a, b: a * b, [grid[i][j] for i in range(n)])
                for j in range(n)
            )
            rc = current_rp_sum + known_rp_sum - cp_sum
            if rc == target_rowcol:
                solutions.append([row[:] for row in grid])
                return True
            return False

        row_idx = row_order[order_idx]
        remaining_rows = len(row_order) - order_idx - 1

        # Sum bounds for this row's unknowns
        future_unknowns = sum(len(row_unknowns[row_order[oi]])
                             for oi in range(order_idx + 1, len(row_order)))
        min_this = max(len(row_unknowns[row_idx]),
                       rem_sum_budget - future_unknowns * 9)
        max_this = min(len(row_unknowns[row_idx]) * 9,
                       rem_sum_budget - future_unknowns)

        if min_this > max_this:
            return False

        fillings = generate_row_fillings(row_idx, max_this, min_this)

        for ds, rp, assignment in fillings:
            new_rem = rem_sum_budget - ds
            if new_rem < future_unknowns or new_rem > future_unknowns * 9:
                continue

            new_rp_sum = current_rp_sum + rp

            # Apply assignment
            for j, val in assignment.items():
                grid[row_idx][j] = val

            # RowCol bounds pruning
            # Compute bounds on final RowCol
            # Known row products: known_rp_sum + new_rp_sum + future_rp_range
            # Column products depend on all entries

            # Quick bounds on future row products
            future_rp_min = 0
            future_rp_max = 0
            for oi in range(order_idx + 1, len(row_order)):
                ri = row_order[oi]
                known_in_row = [grid[ri][j] for j in range(n) if grid[ri][j] != 0]
                kp = reduce(lambda a, b: a * b, known_in_row) if known_in_row else 1
                k = len(row_unknowns[ri])
                future_rp_min += kp  # all unknowns = 1
                future_rp_max += kp * (9 ** k)

            total_rp_min = known_rp_sum + new_rp_sum + future_rp_min
            total_rp_max = known_rp_sum + new_rp_sum + future_rp_max

            # Column product bounds
            cp_min = 0
            cp_max = 0
            for j in range(n):
                partial = 1
                unfilled = 0
                for i in range(n):
                    if grid[i][j] != 0:
                        partial *= grid[i][j]
                    else:
                        unfilled += 1
                cp_min += partial  # unfilled entries = 1
                cp_max += partial * (9 ** unfilled)

            rc_min = total_rp_min - cp_max
            rc_max = total_rp_max - cp_min

            if target_rowcol >= rc_min and target_rowcol <= rc_max:
                if backtrack(order_idx + 1, new_rem, new_rp_sum, None):
                    return True

            # Undo
            for j in assignment:
                grid[row_idx][j] = 0

        return False

    start = time.time()
    backtrack(0, rem_sum, 0, col_known_prod[:])
    elapsed = time.time() - start

    if verbose:
        print(f"Nodes explored: {nodes[0]}, time: {elapsed:.2f}s")
        print(f"Solutions found: {len(solutions)}")
        for sol in solutions:
            for row in sol:
                print(f"  {row}")

    return solutions


if __name__ == "__main__":
    from verifier import rowcol, digit_sum
    import random

    print("=" * 60)
    print("Example 1 (2x2)")
    print("=" * 60)
    solve_timessquare_v3([[4, 0], [0, 2]], 8, 18)
    print()

    print("=" * 60)
    print("Example 2 (3x3)")
    print("=" * 60)
    solve_timessquare_v3([[5, 0, 8], [0, 7, 8], [0, 0, 1]], 9, 47)
    print()

    print("=" * 60)
    print("Example 3 (5x5)")
    print("=" * 60)
    solve_timessquare_v3(
        [[2, 6, 8, 5, 0],
         [2, 0, 4, 0, 2],
         [0, 4, 4, 8, 0],
         [0, 0, 0, 1, 2],
         [2, 0, 2, 0, 8]],
        1744, 110)
    print()

    # Random 7x7
    print("=" * 60)
    print("Random 7x7")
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
    solve_timessquare_v3(puzzle, rc, ds)
    print()

    # Random 10x10
    print("=" * 60)
    print("Random 10x10")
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
    unknowns = sum(1 for i in range(n) for j in range(n) if puzzle[i][j] == 0)
    print(f"Unknowns: {unknowns}")
    solve_timessquare_v3(puzzle, rc, ds)
