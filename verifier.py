"""
TimesSquare Verifier
Given a complete NxN matrix, compute RowCol and DigitSum.
"""

import math
from functools import reduce

def row_products(matrix):
    """Return list of products of each row."""
    return [reduce(lambda a, b: a * b, row) for row in matrix]

def col_products(matrix):
    """Return list of products of each column."""
    n = len(matrix)
    return [reduce(lambda a, b: a * b, [matrix[i][j] for i in range(n)]) for j in range(n)]

def digit_sum(matrix):
    """Return sum of all entries."""
    return sum(sum(row) for row in matrix)

def rowcol(matrix):
    """Return RowCol = sum(row_products) - sum(col_products)."""
    return sum(row_products(matrix)) - sum(col_products(matrix))

def verify(matrix, expected_rowcol=None, expected_digitsum=None):
    """Verify a TimesSquare and print diagnostics."""
    n = len(matrix)
    print(f"Matrix ({n}x{n}):")
    for row in matrix:
        print(f"  {row}")

    rp = row_products(matrix)
    cp = col_products(matrix)
    ds = digit_sum(matrix)
    rc = sum(rp) - sum(cp)

    print(f"Row products:    {rp}  (sum={sum(rp)})")
    print(f"Column products: {cp}  (sum={sum(cp)})")
    print(f"DigitSum:  {ds}")
    print(f"RowCol:    {rc}")
    print(f"Diagonal:  {[matrix[i][i] for i in range(n)]}")

    # Check all digits in range
    all_valid = all(1 <= matrix[i][j] <= 9 for i in range(n) for j in range(n))
    print(f"All digits 1-9: {all_valid}")

    if expected_rowcol is not None:
        print(f"RowCol match:    {rc == expected_rowcol} (expected {expected_rowcol})")
    if expected_digitsum is not None:
        print(f"DigitSum match:  {ds == expected_digitsum} (expected {expected_digitsum})")
    print()


if __name__ == "__main__":
    # Example 1: 2x2
    print("=== Example 1 ===")
    verify([[4, 8], [4, 2]], expected_rowcol=8, expected_digitsum=18)

    # Example 2: 3x3
    print("=== Example 2 ===")
    verify([[5, 2, 8], [2, 7, 8], [7, 7, 1]], expected_rowcol=9, expected_digitsum=47)

    # Example 3: 5x5
    print("=== Example 3 ===")
    verify(
        [[2, 6, 8, 5, 4],
         [2, 5, 4, 6, 2],
         [6, 4, 4, 8, 6],
         [2, 4, 8, 1, 2],
         [2, 4, 2, 5, 8]],
        expected_rowcol=1744, expected_digitsum=110
    )
