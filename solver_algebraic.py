"""
TimesSquare Algebraic Solver

Key insight: For given diagonal values d_1, ..., d_N, the off-diagonal entries
contribute to RowCol through a specific algebraic structure.

Let's analyze the RowCol formula more carefully.

For an NxN matrix M:
  RowCol = sum_i(prod_j(M[i][j])) - sum_j(prod_i(M[i][j]))

Let's separate diagonal and off-diagonal contributions.

For row i: prod_j(M[i][j]) = d_i * prod_{j != i}(M[i][j])
For col j: prod_i(M[i][j]) = d_j * prod_{i != j}(M[i][j])

Let x_ij denote the off-diagonal entry at position (i,j) where i != j.

Row product for row i: R_i = d_i * prod_{j != i}(x_ij)
Col product for col j: C_j = d_j * prod_{i != j}(x_ij)

RowCol = sum_i(d_i * prod_{j != i}(x_ij)) - sum_j(d_j * prod_{i != j}(x_ij))

For the 2x2 case with d_1, d_2, x_12, x_21:
  RowCol = (d_1 * x_12 + d_2 * x_21) - (d_1 * x_21 + d_2 * x_12)
         = (d_1 - d_2) * x_12 - (d_1 - d_2) * x_21
         = (d_1 - d_2)(x_12 - x_21)

  DigitSum: d_1 + d_2 + x_12 + x_21 = S

Two linear equations, unique solution.

For the 3x3 case with diag (d1, d2, d3) and unknowns a,b,c,e,f,g:
  M = [[d1, a, b], [c, d2, e], [f, g, d3]]

  R1 = d1*a*b, R2 = c*d2*e, R3 = f*g*d3
  C1 = d1*c*f, C2 = a*d2*g, C3 = b*e*d3

  RowCol = d1*a*b + d2*c*e + d3*f*g - d1*c*f - d2*a*g - d3*b*e

This is a multilinear form in the unknowns.

KEY OBSERVATION: Each term in RowCol is a product involving one diagonal
element and exactly (N-1) off-diagonal elements from the same row or column.

For N=3, each term has degree 2 in the unknowns.
For general N, each term has degree (N-1) in the unknowns.

NEW APPROACH: Column-by-column with independent subproblems.

Actually, let me reconsider the problem from a different angle entirely.

APPROACH: Reduce to a system of equations using the log-product trick.

If we knew each row product R_i, we could:
1. Determine sum(R_i) from RowCol and sum(C_j)
2. But sum(C_j) depends on the unknowns too.

BETTER APPROACH: Use constraint propagation on individual rows and columns.

For each row i, the unknowns appear only in R_i (for the row products) and
in various C_j (for column products). The RowCol constraint couples all rows
and columns.

PRACTICAL APPROACH: Row-by-row search with DP, but merge states to control
state space growth.

The issue with the naive DP is tracking N partial column products.
Instead, we can:
1. For each row, enumerate feasible digit assignments (filtered by sum budget)
2. Process rows, but instead of tracking exact column products, track the
   contribution to RowCol.

Wait -- the column product is only computable after ALL rows are filled.
We can't compute column contributions incrementally... unless we reformulate.

ACTUAL KEY INSIGHT:

RowCol = sum_i(R_i) - sum_j(C_j)

sum_i(R_i) = sum of row products. Each row product only depends on entries in
that row. So if we choose all entries in row i, R_i is determined.

sum_j(C_j) = sum of column products. Each column product depends on entries
in that column, spanning ALL rows.

So sum_i(R_i) decomposes by rows, but sum_j(C_j) does not.

However: sum_j(C_j) = sum_j(d_j * prod_{i != j}(x_ij))

For column j, the partial product after processing rows 1..k is:
  partial_C_j(k) = d_j * prod_{i=1..k, i!=j}(entry at (i,j))

We need all N-1 off-diagonal entries in each column.

ALTERNATIVE: Process by cells in a specific order that allows decomposition.

Consider processing column by column instead of row by row:
- All entries in column 1 (off-diagonal): x_21, x_31, ..., x_N1
- Then column 2, etc.

For column j, the unknowns are {x_ij : i != j, x_ij was unknown}
These unknowns affect:
- Column product C_j = d_j * prod_{i != j}(x_ij)
- Row products R_i for each row i (but each row has entries in OTHER columns too)

Still coupled.

DECOMPOSITION INSIGHT: What if we process entries that share no rows or columns?

Actually, let me try a much simpler approach that might work well in practice:
assign variables to off-diagonal entries, set up the sum constraint, then use
generate-and-test on a per-row basis with early termination.

PRACTICAL EFFICIENT APPROACH:
1. For each row, enumerate all feasible fillings (digits 1-9 for unknowns,
   respecting per-row sum bounds).
2. Use backtracking over row fillings (not cell fillings).
3. After each row choice, update remaining sum budget and partial column info.
4. After all rows chosen, verify RowCol.
5. Prune: after choosing rows 1..k, compute partial bounds on column products
   to enable early termination.

The key efficiency gain: per-row options are at most 9^(N-1) but after sum
filtering, much fewer. For the 5x5 example with N-1=4 unknowns per row and
tight sum constraints, each row might have only 100s of feasible fillings.

Let me implement this.
"""

from functools import reduce
from itertools import product as cprod
import time


def solve_timessquare_rowback(matrix, target_rowcol, target_digitsum):
    """
    Solve by backtracking over row fillings.
    For each row, pre-enumerate feasible digit assignments.
    Then combine rows with backtracking, pruning by digit sum budget.
    """
    n = len(matrix)
    grid = [row[:] for row in matrix]

    # Find unknowns per row
    row_unknowns = []
    for i in range(n):
        unknowns_in_row = [j for j in range(n) if grid[i][j] == 0]
        row_unknowns.append(unknowns_in_row)

    known_sum = sum(grid[i][j] for i in range(n) for j in range(n))
    remaining_sum = target_digitsum - known_sum

    print(f"N={n}, remaining_sum={remaining_sum}")

    # For each row, enumerate feasible fillings
    # Store as list of (digit_sum_added, values_dict)
    def get_row_fillings(row_idx):
        unknown_cols = row_unknowns[row_idx]
        k = len(unknown_cols)
        if k == 0:
            return [(0, {})]

        fillings = []
        for combo in cprod(range(1, 10), repeat=k):
            ds = sum(combo)
            assignment = {unknown_cols[idx]: combo[idx] for idx in range(k)}
            fillings.append((ds, assignment))
        return fillings

    row_fillings = []
    for i in range(n):
        fillings = get_row_fillings(i)
        row_fillings.append(fillings)
        print(f"  Row {i}: {len(fillings)} fillings ({len(row_unknowns[i])} unknowns)")

    # Pre-compute min/max digit sum per remaining rows (for pruning)
    min_future = [0] * (n + 1)
    max_future = [0] * (n + 1)
    for i in range(n - 1, -1, -1):
        k = len(row_unknowns[i])
        min_future[i] = min_future[i + 1] + k      # min: all 1s
        max_future[i] = max_future[i + 1] + k * 9   # max: all 9s

    # Group row fillings by digit sum for faster lookup
    row_fillings_by_sum = []
    for i in range(n):
        by_sum = {}
        for ds, assignment in row_fillings[i]:
            by_sum.setdefault(ds, []).append(assignment)
        row_fillings_by_sum.append(by_sum)

    solutions = []
    nodes = 0

    def backtrack(row_idx, rem_sum, chosen):
        nonlocal nodes
        nodes += 1

        if row_idx == n:
            if rem_sum != 0:
                return
            # Reconstruct full grid and check RowCol
            full = [grid[i][:] for i in range(n)]
            for ri, assignment in enumerate(chosen):
                for j, val in assignment.items():
                    full[ri][j] = val

            rp = sum(reduce(lambda a, b: a * b, row) for row in full)
            cp = sum(
                reduce(lambda a, b: a * b, [full[i][j] for i in range(n)])
                for j in range(n)
            )
            if rp - cp == target_rowcol:
                solutions.append(full)
                print(f"  Found solution #{len(solutions)}")
            return

        # Pruning: remaining sum must be achievable by future rows
        for ds in row_fillings_by_sum[row_idx]:
            new_rem = rem_sum - ds
            # Check if remaining rows (row_idx+1 .. n-1) can achieve new_rem
            if new_rem < min_future[row_idx + 1]:
                continue
            if new_rem > max_future[row_idx + 1]:
                continue

            for assignment in row_fillings_by_sum[row_idx][ds]:
                backtrack(row_idx + 1, new_rem, chosen + [assignment])
                if solutions:
                    return  # found one, stop

    start = time.time()
    backtrack(0, remaining_sum, [])
    elapsed = time.time() - start

    print(f"Nodes explored: {nodes}, time: {elapsed:.2f}s")
    print(f"Solutions found: {len(solutions)}")
    for sol in solutions:
        for row in sol:
            print(f"  {row}")
    return solutions


def solve_timessquare_smart(matrix, target_rowcol, target_digitsum):
    """
    Smarter solver: backtrack over row fillings, but group by row product
    and prune using partial RowCol bounds.

    Key optimization: after choosing fillings for rows 0..k, we know:
    - Exact row products R_0..R_k
    - Partial column products for each column (product of entries in rows 0..k)
    - Remaining digit sum

    We can compute bounds on the final RowCol:
    - sum(R_i for i=0..k) is known. Future row products have bounds.
    - Column products: we know partial products. Future multipliers are in [1,9].
      So C_j_min = partial_C_j * 1^(remaining_entries_in_col_j)
         C_j_max = partial_C_j * 9^(remaining_entries_in_col_j)

    RowCol = sum(R) - sum(C)
    RowCol_min = sum(known_R) + sum(future_R_min) - sum(C_max)
    RowCol_max = sum(known_R) + sum(future_R_max) - sum(C_min)

    If target_rowcol not in [RowCol_min, RowCol_max], prune.
    """
    n = len(matrix)
    grid = [row[:] for row in matrix]

    row_unknowns = []
    for i in range(n):
        unknowns_in_row = [j for j in range(n) if grid[i][j] == 0]
        row_unknowns.append(unknowns_in_row)

    known_sum = sum(grid[i][j] for i in range(n) for j in range(n))
    remaining_sum = target_digitsum - known_sum

    print(f"N={n}, remaining_sum={remaining_sum}")

    # For each row, enumerate feasible fillings with more info
    # Store: (digit_sum, row_product, col_values_dict)
    def get_row_fillings(row_idx):
        unknown_cols = row_unknowns[row_idx]
        k = len(unknown_cols)
        known_entries = [grid[row_idx][j] for j in range(n) if grid[row_idx][j] != 0]
        known_product = reduce(lambda a, b: a * b, known_entries) if known_entries else 1

        if k == 0:
            return [(0, known_product, {})]

        fillings = []
        for combo in cprod(range(1, 10), repeat=k):
            ds = sum(combo)
            unk_product = reduce(lambda a, b: a * b, combo)
            rp = known_product * unk_product
            assignment = {}
            for idx in range(k):
                assignment[unknown_cols[idx]] = combo[idx]
            fillings.append((ds, rp, assignment))
        return fillings

    row_fillings = []
    for i in range(n):
        fillings = get_row_fillings(i)
        row_fillings.append(fillings)
        print(f"  Row {i}: {len(fillings)} fillings ({len(row_unknowns[i])} unknowns)")

    # Pre-compute bounds on row products for future rows
    # For row i, min/max row product
    row_prod_bounds = []
    for i in range(n):
        if row_fillings[i]:
            min_rp = min(f[1] for f in row_fillings[i])
            max_rp = max(f[1] for f in row_fillings[i])
            row_prod_bounds.append((min_rp, max_rp))
        else:
            row_prod_bounds.append((0, 0))

    # Pre-compute how many unknown entries each column has in each row range
    # col_unknowns_remaining[col][after_row] = number of unknown entries in col
    # for rows after_row+1 .. n-1
    col_unknown_in_row = [[False] * n for _ in range(n)]
    for i in range(n):
        for j in row_unknowns[i]:
            col_unknown_in_row[j][i] = True

    # min/max digit sum for future rows
    min_future_sum = [0] * (n + 1)
    max_future_sum = [0] * (n + 1)
    for i in range(n - 1, -1, -1):
        k = len(row_unknowns[i])
        min_future_sum[i] = min_future_sum[i + 1] + k
        max_future_sum[i] = max_future_sum[i + 1] + k * 9

    # min/max row product sum for future rows
    min_future_rp = [0] * (n + 1)
    max_future_rp = [0] * (n + 1)
    for i in range(n - 1, -1, -1):
        min_future_rp[i] = min_future_rp[i + 1] + row_prod_bounds[i][0]
        max_future_rp[i] = max_future_rp[i + 1] + row_prod_bounds[i][1]

    solutions = []
    nodes = 0

    def backtrack(row_idx, rem_sum, rp_sum, col_partial_prods):
        """
        row_idx: next row to fill
        rem_sum: remaining digit sum budget
        rp_sum: accumulated sum of row products for rows 0..row_idx-1
        col_partial_prods: list of partial column products (rows 0..row_idx-1)
        """
        nonlocal nodes
        nodes += 1

        if row_idx == n:
            if rem_sum != 0:
                return
            # All rows filled, compute column products and check RowCol
            cp_sum = sum(col_partial_prods)
            rc = rp_sum - cp_sum
            if rc == target_rowcol:
                # Reconstruct (we need to pass the assignments down)
                solutions.append(True)  # placeholder
                print(f"  Found solution #{len(solutions)}")
            return

        # Pruning by digit sum
        # Pruning by RowCol bounds
        # RowCol = (rp_sum + future_rp_sum) - (col_products_sum)
        # col_products_sum = sum_j(col_partial_prods[j] * future_multiplier_j)
        # future_multiplier_j depends on entries in future rows for column j

        # For now, just prune by digit sum (fast)
        for ds, rp, assignment in row_fillings[row_idx]:
            new_rem = rem_sum - ds
            if new_rem < min_future_sum[row_idx + 1]:
                continue
            if new_rem > max_future_sum[row_idx + 1]:
                continue

            # Update column partial products
            new_col_prods = col_partial_prods[:]
            for j in range(n):
                if j in assignment:
                    new_col_prods[j] *= assignment[j]
                else:
                    new_col_prods[j] *= grid[row_idx][j]

            new_rp_sum = rp_sum + rp

            # RowCol bounds pruning
            # Future row product sum in [min_future_rp[row_idx+1], max_future_rp[row_idx+1]]
            # Future column products: for each column j, the final product is
            # new_col_prods[j] * (product of entries in future rows for col j)
            # Each future entry in col j is in [1, 9]

            # Count unknown future entries per column
            cp_min = 0
            cp_max = 0
            for j in range(n):
                future_unknowns = sum(
                    1 for r in range(row_idx + 1, n) if col_unknown_in_row[j][r]
                )
                future_knowns_prod = 1
                for r in range(row_idx + 1, n):
                    if not col_unknown_in_row[j][r]:
                        future_knowns_prod *= grid[r][j]
                # min column product: partial * known_future * 1^unknowns
                cp_min += new_col_prods[j] * future_knowns_prod * (1 ** future_unknowns)
                # max column product: partial * known_future * 9^unknowns
                cp_max += new_col_prods[j] * future_knowns_prod * (9 ** future_unknowns)

            # RowCol = (rp_sum_total) - (cp_sum_total)
            # rp_sum_total in [new_rp_sum + min_future_rp, new_rp_sum + max_future_rp]
            # cp_sum_total in [cp_min, cp_max]
            rc_min = (new_rp_sum + min_future_rp[row_idx + 1]) - cp_max
            rc_max = (new_rp_sum + max_future_rp[row_idx + 1]) - cp_min

            if target_rowcol < rc_min or target_rowcol > rc_max:
                continue

            backtrack(row_idx + 1, new_rem, new_rp_sum, new_col_prods)
            if solutions:
                return

    # We need to also track assignments to reconstruct the solution
    # Let's redo with assignment tracking

    solutions.clear()
    nodes = 0

    def backtrack2(row_idx, rem_sum, rp_sum, col_partial_prods, chosen_assignments):
        nonlocal nodes
        nodes += 1

        if nodes % 100000 == 0:
            print(f"  ... {nodes} nodes explored")

        if row_idx == n:
            if rem_sum != 0:
                return
            cp_sum = sum(col_partial_prods)
            rc = rp_sum - cp_sum
            if rc == target_rowcol:
                full = [grid[i][:] for i in range(n)]
                for ri, assignment in enumerate(chosen_assignments):
                    for j, val in assignment.items():
                        full[ri][j] = val
                solutions.append(full)
                print(f"  Found solution #{len(solutions)}")
            return

        for ds, rp, assignment in row_fillings[row_idx]:
            new_rem = rem_sum - ds
            if new_rem < min_future_sum[row_idx + 1]:
                continue
            if new_rem > max_future_sum[row_idx + 1]:
                continue

            new_col_prods = col_partial_prods[:]
            for j in range(n):
                if j in assignment:
                    new_col_prods[j] *= assignment[j]
                else:
                    new_col_prods[j] *= grid[row_idx][j]

            new_rp_sum = rp_sum + rp

            # RowCol bounds pruning
            cp_min = 0
            cp_max = 0
            for j in range(n):
                future_unknowns = sum(
                    1 for r in range(row_idx + 1, n) if col_unknown_in_row[j][r]
                )
                future_knowns_prod = 1
                for r in range(row_idx + 1, n):
                    if not col_unknown_in_row[j][r]:
                        future_knowns_prod *= grid[r][j]
                cp_min += new_col_prods[j] * future_knowns_prod
                cp_max += new_col_prods[j] * future_knowns_prod * (9 ** future_unknowns)

            rc_min = (new_rp_sum + min_future_rp[row_idx + 1]) - cp_max
            rc_max = (new_rp_sum + max_future_rp[row_idx + 1]) - cp_min

            if target_rowcol < rc_min or target_rowcol > rc_max:
                continue

            backtrack2(row_idx + 1, new_rem, new_rp_sum, new_col_prods,
                       chosen_assignments + [assignment])
            if solutions:
                return

    start = time.time()
    init_col_prods = [1] * n
    backtrack2(0, remaining_sum, 0, init_col_prods, [])
    elapsed = time.time() - start

    print(f"Nodes explored: {nodes}, time: {elapsed:.2f}s")
    print(f"Solutions found: {len(solutions)}")
    for sol in solutions:
        for row in sol:
            print(f"  {row}")
    return solutions


if __name__ == "__main__":
    print("=" * 60)
    print("Example 1 (2x2)")
    print("=" * 60)
    solve_timessquare_smart([[4, 0], [0, 2]], target_rowcol=8, target_digitsum=18)
    print()

    print("=" * 60)
    print("Example 2 (3x3)")
    print("=" * 60)
    solve_timessquare_smart(
        [[5, 0, 8], [0, 7, 8], [0, 0, 1]],
        target_rowcol=9, target_digitsum=47
    )
    print()

    print("=" * 60)
    print("Example 3 (5x5)")
    print("=" * 60)
    solve_timessquare_smart(
        [[2, 6, 8, 5, 0],
         [2, 0, 4, 0, 2],
         [0, 4, 4, 8, 0],
         [0, 0, 0, 1, 2],
         [2, 0, 2, 0, 8]],
        target_rowcol=1744, target_digitsum=110
    )
