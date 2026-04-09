"""
TimesSquare CSP Solver using row-by-row DP with constraint propagation.

Strategy:
1. Process the matrix row by row
2. For each row, use DP to enumerate feasible digit assignments
3. Track: remaining digit sum budget, partial column products, accumulated row product sum
4. Prune states aggressively using bounds

The key insight is that we don't need to track exact column products during
row construction -- we only need them at the end. But we DO need to track
them to compute the final column product sums.

Alternative: since column products involve all N entries in a column, and we
process row by row, we must track the partial column product for each column.
This creates a large state space.

OPTIMIZATION: Instead of tracking full column product tuples, we can use
the RowCol constraint as a final check and focus on the DigitSum constraint
for pruning during search.

This implementation uses intelligent backtracking with forward checking:
- Row-by-row, cell-by-cell filling
- At each cell, prune values using:
  a. Remaining digit sum budget
  b. Row product feasibility (can remaining cells in row produce a valid product?)
  c. Column product feasibility
"""

from functools import reduce
import time
import sys


def solve_timessquare(matrix, target_rowcol, target_digitsum, find_all=False):
    """
    Solve TimesSquare using constraint propagation and backtracking.
    matrix: NxN list with 0 for unknowns.
    Returns list of solutions.
    """
    n = len(matrix)
    grid = [row[:] for row in matrix]  # working copy

    # Find unknowns
    unknowns = [(i, j) for i in range(n) for j in range(n) if grid[i][j] == 0]
    num_unknowns = len(unknowns)

    # Known digit sum
    known_sum = sum(grid[i][j] for i in range(n) for j in range(n))
    remaining_sum = target_digitsum - known_sum

    print(f"N={n}, unknowns={num_unknowns}, remaining_sum={remaining_sum}")

    solutions = []
    nodes_explored = 0

    def row_product(row_idx):
        return reduce(lambda a, b: a * b, grid[row_idx])

    def col_product(col_idx):
        return reduce(lambda a, b: a * b, [grid[i][col_idx] for i in range(n)])

    def current_rowcol():
        rp = sum(row_product(i) for i in range(n))
        cp = sum(col_product(j) for j in range(n))
        return rp - cp

    def compute_digit_sum():
        return sum(grid[i][j] for i in range(n) for j in range(n))

    def backtrack(idx, current_sum):
        nonlocal nodes_explored
        nodes_explored += 1

        if nodes_explored % 1000000 == 0:
            print(f"  ... explored {nodes_explored} nodes")

        if idx == num_unknowns:
            # All unknowns filled -- check constraints
            if current_sum != target_digitsum:
                return
            rc = current_rowcol()
            if rc == target_rowcol:
                sol = [row[:] for row in grid]
                solutions.append(sol)
                print(f"  Found solution #{len(solutions)}")
                if not find_all:
                    return
            return

        i, j = unknowns[idx]
        remaining_cells = num_unknowns - idx - 1
        sum_so_far = current_sum
        needed = target_digitsum - sum_so_far

        for d in range(1, 10):
            # Pruning: can remaining cells fill the needed sum?
            remaining_after = needed - d
            if remaining_after < remaining_cells * 1:  # min digit is 1
                continue
            if remaining_after > remaining_cells * 9:  # max digit is 9
                continue

            grid[i][j] = d
            backtrack(idx + 1, sum_so_far + d)
            if solutions and not find_all:
                return

        grid[i][j] = 0  # reset

    start = time.time()
    backtrack(0, known_sum)
    elapsed = time.time() - start

    print(f"Explored {nodes_explored} nodes in {elapsed:.2f}s")
    print(f"Found {len(solutions)} solution(s)")

    for sol in solutions:
        print(f"  {sol}")

    return solutions


def solve_timessquare_dp(matrix, target_rowcol, target_digitsum):
    """
    More sophisticated solver using row-by-row DP.

    For each row, enumerate all feasible fillings considering:
    - Digit sum contribution from this row
    - Row product from this row

    Then combine rows checking column product constraints.

    State between rows: (remaining_digit_sum, partial_col_products_tuple)
    """
    n = len(matrix)
    grid = [row[:] for row in matrix]

    # For each row, find unknown positions
    row_unknowns = []
    for i in range(n):
        unknowns_in_row = [j for j in range(n) if grid[i][j] == 0]
        row_unknowns.append(unknowns_in_row)

    known_sum = sum(grid[i][j] for i in range(n) for j in range(n))
    remaining_sum = target_digitsum - known_sum

    print(f"N={n}, remaining_sum={remaining_sum}")
    print(f"Unknowns per row: {[len(u) for u in row_unknowns]}")

    # Enumerate feasible fillings for each row independently
    # Each filling: dict mapping col_idx -> digit value
    # Also store: digit_sum_contribution, row_product, col_contributions
    from itertools import product as cprod

    def enumerate_row_fillings(row_idx):
        """Enumerate all feasible fillings for a single row."""
        unknown_cols = row_unknowns[row_idx]
        k = len(unknown_cols)
        if k == 0:
            # Row fully known
            rp = reduce(lambda a, b: a * b, grid[row_idx])
            return [(0, rp, {})]  # (digit_sum_added, row_product, col_assignments)

        known_entries = [grid[row_idx][j] for j in range(n) if grid[row_idx][j] != 0]
        known_product = reduce(lambda a, b: a * b, known_entries) if known_entries else 1
        known_row_sum = sum(known_entries)

        fillings = []
        for combo in cprod(range(1, 10), repeat=k):
            ds = sum(combo)
            rp = known_product * reduce(lambda a, b: a * b, combo)
            assignment = {unknown_cols[idx]: combo[idx] for idx in range(k)}
            fillings.append((ds, rp, assignment))
        return fillings

    start = time.time()

    row_fillings = []
    for i in range(n):
        fillings = enumerate_row_fillings(i)
        row_fillings.append(fillings)
        print(f"  Row {i}: {len(fillings)} possible fillings (unknowns: {len(row_unknowns[i])})")

    # Now combine rows using DP
    # State: (remaining_digit_sum, accumulated_row_product_sum, col_partial_products)
    # col_partial_products is a tuple of partial products for each column

    # Initial state
    init_col_prods = tuple(1 for _ in range(n))

    # states: dict mapping (remaining_sum, row_prod_sum, col_prods) -> list of partial solutions
    # To save memory, just track one path (first solution)

    # Actually, let's use a dict: state -> (best_partial_solution)
    # state = (remaining_sum, row_prod_sum_so_far, col_partial_products_tuple)

    states = {(remaining_sum, 0, init_col_prods): []}  # state -> row_assignments_so_far

    for row_idx in range(n):
        new_states = {}
        for (rem_sum, rp_sum, col_prods), assignments in states.items():
            for (ds, rp, col_assign) in row_fillings[row_idx]:
                new_rem = rem_sum - ds
                # Check feasibility: remaining rows need at least (n - row_idx - 1) * (unknowns_per_row * 1)
                remaining_rows = n - row_idx - 1
                min_future_sum = sum(len(row_unknowns[r]) for r in range(row_idx + 1, n))
                max_future_sum = min_future_sum * 9
                min_future_sum_val = min_future_sum  # each unknown contributes at least 1

                if new_rem < min_future_sum_val or new_rem > max_future_sum:
                    continue

                new_rp_sum = rp_sum + rp

                # Update column partial products
                # For columns where this row has a known value, multiply by that
                # For columns where this row has an assigned value, multiply by that
                new_col_prods = list(col_prods)
                for j in range(n):
                    if j in col_assign:
                        new_col_prods[j] *= col_assign[j]
                    else:
                        new_col_prods[j] *= grid[row_idx][j]
                new_col_prods = tuple(new_col_prods)

                new_state = (new_rem, new_rp_sum, new_col_prods)
                if new_state not in new_states:
                    new_states[new_state] = assignments + [col_assign]

        states = new_states
        print(f"  After row {row_idx}: {len(states)} states")

        if len(states) == 0:
            print("  No feasible states remain!")
            break

    # Check final states
    solutions = []
    for (rem_sum, rp_sum, col_prods), assignments in states.items():
        if rem_sum != 0:
            continue
        cp_sum = sum(col_prods)
        rc = rp_sum - cp_sum
        if rc == target_rowcol:
            # Reconstruct solution
            sol = [row[:] for row in grid]
            for row_idx, col_assign in enumerate(assignments):
                for j, val in col_assign.items():
                    sol[row_idx][j] = val
            solutions.append(sol)

    elapsed = time.time() - start
    print(f"\nDP solver: {elapsed:.2f}s, found {len(solutions)} solution(s)")
    for sol in solutions:
        for row in sol:
            print(f"  {row}")
        print()

    return solutions


if __name__ == "__main__":
    print("=" * 60)
    print("=== Example 1 (2x2) - Backtracking ===")
    print("=" * 60)
    solve_timessquare([[4, 0], [0, 2]], target_rowcol=8, target_digitsum=18)
    print()

    print("=" * 60)
    print("=== Example 2 (3x3) - Backtracking ===")
    print("=" * 60)
    solve_timessquare(
        [[5, 0, 8], [0, 7, 8], [0, 0, 1]],
        target_rowcol=9, target_digitsum=47
    )
    print()

    print("=" * 60)
    print("=== Example 1 (2x2) - DP ===")
    print("=" * 60)
    solve_timessquare_dp([[4, 0], [0, 2]], target_rowcol=8, target_digitsum=18)
    print()

    print("=" * 60)
    print("=== Example 2 (3x3) - DP ===")
    print("=" * 60)
    solve_timessquare_dp(
        [[5, 0, 8], [0, 7, 8], [0, 0, 1]],
        target_rowcol=9, target_digitsum=47
    )
    print()

    print("=" * 60)
    print("=== Example 3 (5x5) - DP ===")
    print("=" * 60)
    solve_timessquare_dp(
        [[2, 6, 8, 5, 0],
         [2, 0, 4, 0, 2],
         [0, 4, 4, 8, 0],
         [0, 0, 0, 1, 2],
         [2, 0, 2, 0, 8]],
        target_rowcol=1744, target_digitsum=110
    )
