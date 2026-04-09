"""
TimesSquare Solver v2 - Cell-by-cell backtracking with aggressive RowCol bounds pruning.

Instead of pre-enumerating all row fillings, we do cell-by-cell backtracking
with bounds propagation at every step.

Key optimizations:
1. Digit sum budget tracking (linear constraint)
2. RowCol bounds computation using partial row/column products
3. Process cells in order that maximizes pruning (MRV heuristic)
4. Precompute product bounds for remaining cells
"""

from functools import reduce
import time
import sys


def solve_timessquare_v2(matrix, target_rowcol, target_digitsum, verbose=True):
    n = len(matrix)
    grid = [row[:] for row in matrix]

    # Find unknowns -- order by row, then column
    unknowns = [(i, j) for i in range(n) for j in range(n) if grid[i][j] == 0]
    num_unknowns = len(unknowns)

    known_sum = sum(grid[i][j] for i in range(n) for j in range(n))
    remaining_sum_target = target_digitsum - known_sum

    if verbose:
        print(f"N={n}, unknowns={num_unknowns}, remaining_sum={remaining_sum_target}")

    # Precompute: for each row and column, which unknowns are in it
    row_unknown_count = [0] * n
    col_unknown_count = [0] * n
    for i, j in unknowns:
        row_unknown_count[i] += 1
        col_unknown_count[j] += 1

    # For efficient bounds: track known products per row/column
    # and how many unknowns remain per row/column

    solutions = []
    nodes = [0]

    # Current state
    remaining_sum = [remaining_sum_target]
    # For each row: product of known (filled) entries
    row_known_prod = [1] * n
    row_unfilled = [0] * n  # count of unfilled cells per row
    col_known_prod = [1] * n
    col_unfilled = [0] * n

    for i in range(n):
        for j in range(n):
            if grid[i][j] != 0:
                row_known_prod[i] *= grid[i][j]
                col_known_prod[j] *= grid[i][j]
            else:
                row_unfilled[i] += 1
                col_unfilled[j] += 1

    def compute_rowcol_bounds():
        """Compute [min, max] bounds on RowCol given current grid state."""
        rp_min = 0
        rp_max = 0
        for i in range(n):
            # Row product = row_known_prod[i] * product of unfilled entries
            # Each unfilled entry in [1, 9]
            rp_min += row_known_prod[i] * (1 ** row_unfilled[i])
            rp_max += row_known_prod[i] * (9 ** row_unfilled[i])

        cp_min = 0
        cp_max = 0
        for j in range(n):
            cp_min += col_known_prod[j] * (1 ** col_unfilled[j])
            cp_max += col_known_prod[j] * (9 ** col_unfilled[j])

        # RowCol = sum(RP) - sum(CP)
        # min RowCol = min(sum RP) - max(sum CP)
        # max RowCol = max(sum RP) - min(sum CP)
        return rp_min - cp_max, rp_max - cp_min

    def backtrack(idx):
        nodes[0] += 1

        if nodes[0] % 1000000 == 0 and verbose:
            print(f"  ... {nodes[0]} nodes")

        if idx == num_unknowns:
            if remaining_sum[0] != 0:
                return False
            # Verify RowCol exactly
            rp = sum(reduce(lambda a, b: a * b, grid[i]) for i in range(n))
            cp = sum(
                reduce(lambda a, b: a * b, [grid[i][j] for i in range(n)])
                for j in range(n)
            )
            if rp - cp == target_rowcol:
                solutions.append([row[:] for row in grid])
                return True
            return False

        i, j = unknowns[idx]
        cells_remaining = num_unknowns - idx - 1

        for d in range(1, 10):
            # Digit sum pruning
            new_rem = remaining_sum[0] - d
            if new_rem < cells_remaining:  # remaining cells need at least 1 each
                continue
            if new_rem > cells_remaining * 9:
                continue

            # Place digit
            grid[i][j] = d
            remaining_sum[0] = new_rem
            row_known_prod[i] *= d
            row_unfilled[i] -= 1
            col_known_prod[j] *= d
            col_unfilled[j] -= 1

            # RowCol bounds pruning
            rc_min, rc_max = compute_rowcol_bounds()
            if rc_min <= target_rowcol <= rc_max:
                if backtrack(idx + 1):
                    return True

            # Undo
            grid[i][j] = 0
            remaining_sum[0] = new_rem + d
            row_known_prod[i] //= d
            row_unfilled[i] += 1
            col_known_prod[j] //= d
            col_unfilled[j] += 1

        return False

    start = time.time()
    backtrack(0)
    elapsed = time.time() - start

    if verbose:
        print(f"Nodes explored: {nodes[0]}, time: {elapsed:.2f}s")
        print(f"Solutions found: {len(solutions)}")
        for sol in solutions:
            for row in sol:
                print(f"  {row}")

    return solutions


if __name__ == "__main__":
    print("=" * 60)
    print("Example 1 (2x2)")
    print("=" * 60)
    solve_timessquare_v2([[4, 0], [0, 2]], 8, 18)
    print()

    print("=" * 60)
    print("Example 2 (3x3)")
    print("=" * 60)
    solve_timessquare_v2([[5, 0, 8], [0, 7, 8], [0, 0, 1]], 9, 47)
    print()

    print("=" * 60)
    print("Example 3 (5x5)")
    print("=" * 60)
    solve_timessquare_v2(
        [[2, 6, 8, 5, 0],
         [2, 0, 4, 0, 2],
         [0, 4, 4, 8, 0],
         [0, 0, 0, 1, 2],
         [2, 0, 2, 0, 8]],
        1744, 110
    )
    print()

    # Test scaling with 7x7
    print("=" * 60)
    print("Random 7x7")
    print("=" * 60)
    from verifier import rowcol, digit_sum
    import random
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

    solve_timessquare_v2(puzzle, rc, ds)
    print()

    # Test with 10x10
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
    solve_timessquare_v2(puzzle, rc, ds)
