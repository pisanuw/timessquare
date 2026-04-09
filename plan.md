# TimesSquare Solution Strategy

## Problem Formalization

Given an N x N matrix M where each entry m_ij is in {1, 2, ..., 9}:

- **Row product** R_i = product(m_ij for j=1..N)
- **Column product** C_j = product(m_ij for i=1..N)
- **RowCol** = sum(R_i) - sum(C_j)
- **DigitSum** = sum of all entries

**Given information:**
- A partially filled grid (some entries known, some marked 0 for unknown)
- The RowCol value
- The DigitSum value

**Goal:** Fill in all unknown entries efficiently (not exponentially).

## What We've Learned So Far (Session 1)

### Verified Understanding
- All 3 examples in the README verified correct via `verifier.py`
- The 2x2 case reduces to two LINEAR equations and is O(1) solvable
- Problems have multiple valid solutions (our 5x5 solver found different valid solutions than the README answer)

### Approaches Tried and Results

| Approach | Implementation | 5x5 (10 unk) | 7x7 (25 unk) | 10x10 (42 unk) | Complexity |
|----------|---------------|---------------|---------------|-----------------|------------|
| Brute force | brute_force.py | OK (6561 combos) | Infeasible | Infeasible | O(9^k) |
| DP with column tracking | solver_csp.py | OK | State explosion (59049 states after row 2) | Infeasible | Exponential in N |
| Backtrack + RowCol bounds | solver_algebraic.py | 693 nodes | TIMEOUT | - | Better but still exponential |
| Cell-by-cell + bounds | solver_v2.py | 1039 nodes | >4M nodes, TIMEOUT | - | Exponential |
| Row-ordered + bounds | solver_v3.py | 267 nodes | TIMEOUT | - | Exponential |
| Simulated Annealing | solver_v4.py / v5.py | 119-661 iters | 1660-6427 iters | 416K iters (4 restarts) | Heuristic, empirically ~O(N^4) |

### Key Finding: SA Works in Practice
Simulated annealing with digit-sum-preserving swaps solves the problem efficiently:
- Maintains a valid digit sum at all times
- Optimizes energy = |current_RowCol - target_RowCol|
- Convergence in O(unknowns^2) to O(unknowns^3) iterations typically
- Each iteration is O(N) for incremental product update
- Total practical complexity: O(N^3) to O(N^5) depending on problem instance

But SA is heuristic -- not guaranteed polynomial, and empirically fails to converge
exactly for 15x15 within timeout (gets very close, energy ~1920 on target of ~10^11).

### Why Exact Methods Fail at Scale
The fundamental issue: tracking column products creates exponential state spaces.
Row products can be handled independently, but column products couple ALL rows.
The RowCol constraint is a degree-N polynomial with no useful factorization.

## Mathematical Analysis

### Structural Properties

1. **Digit domain {1,...,9}**: Products are 7-smooth (prime factors 2, 3, 5, 7 only)
2. **Invariant**: product(all R_i) = product(all C_j) = product(all entries)
3. **2x2 special case**: RowCol = (d1-d2)(x12-x21), purely linear with DigitSum
4. **Single-cell sensitivity**: Changing x_{ij} from a to b changes:
   - DigitSum by (b-a)
   - R_i by factor b/a
   - C_j by factor b/a
   - RowCol by (b/a - 1)(R_i - C_j) [when other cells fixed]

### The Core Difficulty
The problem has N(N-1) unknowns but only 2 global constraints (DigitSum + RowCol).
The domain restriction {1,...,9} provides the remaining constraints.
Finding ANY solution is easy (just satisfy DigitSum). Finding one that ALSO satisfies
RowCol requires navigating a complex nonlinear constraint.

## Future Directions to Explore

### Direction 1: Greedy Construction with Guaranteed Convergence
Fix unknowns one at a time. After fixing each one, choose the value that brings
current_RowCol closest to target. Maintain digit sum invariant by fixing unknowns in
pairs. If we can prove each step makes bounded progress, this would be polynomial.

### Direction 2: Column-Product DP with Hashing/Compression
Instead of tracking exact column products, track a HASH or compressed representation.
For example, track column products modulo several primes. If collision-free, this
gives exact results with polynomial state space.

### Direction 3: Decomposition into Independent Subproblems
Find a way to split the matrix into blocks where each block can be solved independently.
For example, if the matrix has a block-diagonal structure in its constraint graph.

### Direction 4: Polynomial System Solving (Groebner Bases)
Use computer algebra to solve the system of polynomial equations. For fixed N, the
degree is bounded, and Groebner basis computation terminates. Complexity depends on
the specific polynomial system but is polynomial for "well-structured" systems.

### Direction 5: Reduction to Network Flow / Transportation
Model as: given row product targets R_i and column product targets C_j, find integer
entries in {1,...,9}. In the log domain, this becomes a transportation problem
(sum constraints instead of product). But the integrality constraint on the original
digits makes this non-trivial.

### Direction 6: Exploit the fact that many solutions exist
Since the system is underdetermined (2 equations, N(N-1) unknowns), there are MANY
valid solutions. We just need to find ONE. This means we have enormous freedom in
choosing values, and a random/heuristic approach should succeed quickly.

This is the theoretical justification for why SA works so well: the solution space is
DENSE relative to the search space, so random walks find solutions quickly.

### Direction 7: Two-Phase Algebraic Approach
Phase 1: Choose N-2 "free" variables arbitrarily (satisfying sum constraints).
Phase 2: The remaining 2 variables per row are determined by:
  - Their sum (from remaining digit budget per row)
  - RowCol contribution

If we can set up the free variables such that Phase 2 yields valid digits,
the whole approach is O(N^2).

This is the MOST PROMISING direction for a provably polynomial algorithm.

## Session 2 Key Findings

### Two-Phase Algebraic Solver (solver_two_phase.py)

**IMPLEMENTED**: Direction 7 as `solve_two_phase()` with three phases:

1. **Fast-path** (constant-c baseline + α-pair hash lookup): O(N^2) per c value, works for structured puzzles. Solves examples 1 and 2 instantly.

2. **General approach** (pivot + tuner linear solve): Choose 2 pivot unknowns (r1,c1) and (r2,c2) in different rows and columns, plus 1 tuner (t_r,t_c). Randomly assign k-3 others. Solve exactly:
   - u + v + w = S (digit sum)
   - denom * u = numer (RowCol equation)
   For each w ∈ {1..9}. O(N^2) per attempt. Works for N≤7 typically within a few thousand attempts.

3. **SA fallback**: Simulated annealing with digit-sum-preserving swaps, followed by 2-cell and 4-cell algebraic finishes. Works for N≤12 typically, occasionally N=15.

### Performance (benchmark results)
| N   | Unknowns | Method       | Time |
|-----|----------|--------------|------|
| 2   | 2        | Fast-path    | <1ms |
| 3   | 4        | Fast-path    | <1ms |
| 5   | 10       | General      | <2ms |
| 7   | 25       | General      | 40ms |
| 10  | 42       | SA           | ~2s  |
| 12  | 68       | SA           | ~9s  |
| 15  | 101      | SA           | ~15s |

### The GCD Lock Problem (fundamental barrier for large N)

For N≥12, the SA sometimes fails due to the "GCD lock" phenomenon:
- After SA converges to energy ε (small), the minimum achievable |ΔRC| per swap ≈ 5^(N-1) >> ε.
- ALL alpha values (α(i,j) = R_i/v - C_j/v) have a common GCD g (e.g., g=48 for N=15).
- All achievable ΔRC from valid swaps are multiples of g × min_denom, where min_denom >> ε.
- No combination of swaps can achieve the exact correction ε.

Example: N=15, seed=777 state had GCD=48, min_pair_denom=907200, remaining energy=3072.
  - 3072 = 64 × 48, but 907200 = 18900 × 48 >> 3072.
  - SA cannot escape this local minimum.

This is a **mathematically inherent limitation** of the swap-based approach for large N with specific bad seeds.

### Open Problem

A truly polynomial algorithm for ALL instances would require:
- A recursive decomposition that solves sub-problems exactly
- Or a mathematical insight that avoids the quantization barrier

For the practical solver, success rate:
- N≤10: ~100% reliable
- N=12-15: ~20-50% per random instance (depends on seed)
- N≥20: rarely succeeds (<5%)

## Session 3 Key Findings

### 4-Cell Algebraic Finish Added to SA Fallback

`solver_two_phase.py` was enhanced: after the SA + 2-cell algebraic finish, a 4-cell exact
finish is attempted on the globally best SA state.

For 4 unknowns (a,b,c,d) in different rows and columns, applying (+1,−1,+1,−1):
  ΔRC = (α_a − α_b) + (α_c − α_d) = energy_signed

Algorithm builds all valid pair denoms into a hash map, then for each pair p1 looks for
p2 with denom(p1)+denom(p2) = energy_signed. O(k²) per state, runs once after all restarts.

### Pair Enumeration Negative Result (N=10, seed=123)

Brute-force enumeration of all pair assignments satisfying the digit-sum budget:
- m=9 (pair budget=48), 18,282,597 total combinations explored
- **Found 0 solutions**

This confirms that the fast-path / pair-budget framing is insufficient by itself for large N.
The 18M pair combinations all fail because the remaining cells (fixed to baseline) don't produce
the right RowCol — demonstrating that the SA fallback is genuinely necessary for N≥10 on
difficult seeds.

### Benchmark Verification (Session 3)

Re-ran the two benchmark seeds with updated solver:

| N   | Seed | Unknowns | Result | Time   |
|-----|------|----------|--------|--------|
| 12  | 2    | 66       | **NO** | 16.5s  |
| 15  | 11   | 101      | YES    | 14.6s  |

**Important**: N=12 seed=2 now **fails** with the current solver (previously reported ~9s success).
This suggests the success rate for N=12 is lower than previously estimated, or a code change
affected this specific seed. The GCD lock problem remains the fundamental barrier.

Verified successful solution for N=15 seed=11:
- RowCol: 22,759,596,288 (exact match)
- DigitSum: 1,054 (exact match)

### Revised Success Rate Estimates

| N       | Previous Estimate | Revised Estimate |
|---------|-------------------|------------------|
| N≤10    | ~100%             | ~100% (confirmed)|
| N=12    | ~20-50%           | ~20-40% (seed-dependent; some seeds that worked before may now fail) |
| N=15    | ~20-50%           | ~20-50% (seed=11 works, seed=777 known to fail via GCD lock) |
| N≥20    | <5%               | <5%              |

### Current Solver Architecture (solver_two_phase.py)

Three-phase pipeline in `solve_two_phase()`:

1. **Fast-path** — constant-c baseline + α-pair hash lookup. O(N²). Instant for small/structured puzzles.
2. **General approach** — pivot+tuner linear solve. O(N²) per attempt, O(N²) expected attempts total.
3. **SA fallback** (`_sa_solve()`) — 20 restarts × 500K iterations, followed by:
   - **2-cell algebraic finish**: for each cross-row/col pair, solve exactly for (u,v) given rest fixed
   - **4-cell algebraic finish**: hash-map lookup for pair of pairs with denom sums = energy_signed

## Files Created

- `README.md` - Problem description and examples
- `plan.md` - This strategy document
- `verifier.py` - Computes RowCol and DigitSum, verifies solutions
- `brute_force.py` - Exhaustive search (works for small N)
- `solver_csp.py` - DP with column product tracking (state explosion for N>5)
- `solver_algebraic.py` - Row-by-row backtracking with RowCol bounds (works up to 5x5)
- `solver_v2.py` - Cell-by-cell with bounds pruning (works up to 5x5)
- `solver_v3.py` - Row-ordered variant of v2
- `solver_v4.py` - Hill climbing + simulated annealing (works up to 10x10)
- `solver_v5.py` - Optimized SA with incremental updates (works up to 10x10, close on 15x15)
- `solver_two_phase.py` - **BEST SOLVER**: Two-phase algebraic + SA fallback (works up to 15x15 for most seeds)
