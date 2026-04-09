"""
TimesSquare Brute Force Solver
Tries all combinations for missing entries.
Only feasible for small numbers of unknowns.
"""

from itertools import product as cartesian_product
from functools import reduce
import time


def row_products_sum(matrix):
    return sum(reduce(lambda a, b: a * b, row) for row in matrix)


def col_products_sum(matrix):
    n = len(matrix)
    return sum(
        reduce(lambda a, b: a * b, [matrix[i][j] for i in range(n)])
        for j in range(n)
    )


def solve_brute_force(matrix, target_rowcol, target_digitsum):
    """
    Solve a TimesSquare puzzle by brute force.
    matrix: NxN list of lists, 0 = unknown
    Returns list of solutions.
    """
    n = len(matrix)
    # Find positions of unknowns
    unknowns = []
    for i in range(n):
        for j in range(n):
            if matrix[i][j] == 0:
                unknowns.append((i, j))

    num_unknowns = len(unknowns)
    print(f"Number of unknowns: {num_unknowns}")
    print(f"Search space: 9^{num_unknowns} = {9**num_unknowns}")

    if num_unknowns > 12:
        print("WARNING: Search space too large for brute force!")
        return []

    # Known digit sum
    known_sum = sum(matrix[i][j] for i in range(n) for j in range(n))
    needed_sum = target_digitsum - known_sum

    solutions = []
    checked = 0
    start = time.time()

    for combo in cartesian_product(range(1, 10), repeat=num_unknowns):
        checked += 1
        # Quick check: digit sum
        if sum(combo) != needed_sum:
            continue

        # Fill in matrix
        for idx, (i, j) in enumerate(unknowns):
            matrix[i][j] = combo[idx]

        # Check RowCol
        rc = row_products_sum(matrix) - col_products_sum(matrix)
        if rc == target_rowcol:
            solution = [row[:] for row in matrix]
            solutions.append(solution)
            print(f"  Found solution #{len(solutions)}: {solution}")

    # Reset unknowns to 0
    for i, j in unknowns:
        matrix[i][j] = 0

    elapsed = time.time() - start
    print(f"Checked {checked} combinations in {elapsed:.2f}s")
    print(f"Found {len(solutions)} solution(s)")
    return solutions


if __name__ == "__main__":
    # Example 1
    print("=== Example 1 (2x2) ===")
    solve_brute_force([[4, 0], [0, 2]], target_rowcol=8, target_digitsum=18)
    print()

    # Example 2
    print("=== Example 2 (3x3) ===")
    solve_brute_force(
        [[5, 0, 8], [0, 7, 8], [0, 0, 1]],
        target_rowcol=9, target_digitsum=47
    )
    print()

    # Example 3 (5x5 -- may be slow)
    print("=== Example 3 (5x5) ===")
    solve_brute_force(
        [[2, 6, 8, 5, 0],
         [2, 0, 4, 0, 2],
         [0, 4, 4, 8, 0],
         [0, 0, 0, 1, 2],
         [2, 0, 2, 0, 8]],
        target_rowcol=1744, target_digitsum=110
    )
