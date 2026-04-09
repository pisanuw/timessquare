# TimesSquare

This problem appeared in the April 2026 edition of the Communications of the ACM magazine.

Problem - finding an efficient solution, that is not an exponential algorithm for the N x N matrix puzzle.

Definition: TimesSquare is a square grid of single digits between 1 and 9 such that sum of the products of the the row values minus sum of the products of the column values is equal to a value called RowCol.

The goal is to fill in the missing numbers, but we need to find a way to do this WITHOUT an exponential algorithm.

## Examples

### Example-1

Given a 2x2 TimesSquare with the diagonal numbers 4 and 2, a RowCol number 8 and sum of the digit values 18, what are the missing numbers.

We can imagine the matrix as [[4 x] [y 2]]. Since the sum of the digits is 18, we can say that `4 + x + y + 2 = 18`. This gives us `x + y = 12`.

Since this is a small problem, we can enumarate all possible values of x and y adding up to 12.

Since the RowCol is 8, we can say `(4x + 2y) - (4y + 2x) = 8`. This gives us `2x - 2y = 8` or `x - y = 4`. Just by looking at the equation, we can say `x > y` and eliminate some of the values from the previously enumerated list of x and y.

The answer to this puzzle is `[[4 8] [4 2]]`. We can check that digits add up to 18 and the RowCol is 8.

### Example-2:

Given a 3x3 TimesSquare with the RowCol number of 9, and sum of the digit values 47, what are the missing numbers. I will use 0 for the missing numbers for convenience.

Currently the TimesSquare has: `[[5 0 8] [0 7 8] [0 0 1]]`

The answer to this puzzle is `[[5 2 8] [2 7 8] [7 7 1]]`

### Example-3

Here is 5x5 TimesSquare with a RowCol of 1744 and a sum of digits 110.

`[2 6 8 5 0] [2 0 4 0 2] [0 4 4 8 0] [0 0 0 1 2] [2 0 2 0 8]]`

The answer to this puzzle is

`[2 6 8 5 4] [2 5 4 6 2] [6 4 4 8 6] [2 4 8 1 2] [2 4 2 5 8]]`

## Plan of action

I think constraint based reasoning might be helpful here, but not sure how to apply it yet.

Should build a simple python program that uses brute-force search to check these above examples.

Should also build a another script that will calculate the RowCol and sum of digits, given a complete TimesSquare matrix. That way I can more easily check some solutions.

The two scripts are just warm up exercises and does not get us close to finding an algorithm that is not exponential in nature. I want you to help me brainstorm and help solve this puzzle.

Need ideas from constraint reasoning but maybe some other domains as well. Need to write programs using those ideas, and evaluate the programs to make sure they are not exponential before even testing to see if it works.

Our ultimate goal is given a TimesSquare NxN, the RowCol and the sum of digits and the diagonals, to be ebale to find an algorithm that is NOT exponential to fill in AT LEAST ONE solution to the puzzle.

Make a detailed plan on how to approach this puzzle. What ideas from constraint reasoning may be applicable? What other research areas or problems might help in solving this puzzle?

We can take as much time as needed. Ask me questions as necessary. Write down your plan and your thought process to a file, so you can read those files in a future session to continue the project.