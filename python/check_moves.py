"""
check_moves.py -- the two implementations of the rules generate exactly the same moves.

On random positions of Siam(n,k) (n-2 rocks, at most k animals per side), compares, for each player, the
multiset of successors produced by the C solver (`dump BOARD PLAYER`) and by siam_rules.py: resulting
boards, and the winner when a rock leaves the board.

Usage: python3 -I check_moves.py SOLVER N K COUNT [SEED]
  SOLVER  a solver binary built with the same N and K (gcc -O2 -DN=5 -DNROCKS=3 -DK=2 src/siam_solver.c)
Prints one summary line; exit code 1 on any difference.
"""
import os
import random
import subprocess
import sys
from collections import Counter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import siam_rules as R  # noqa: E402


def random_board(rng, n, k):
    cells = ["."] * (n * n)
    free = list(range(n * n))
    rng.shuffle(free)
    for _ in range(n - 2):
        cells[free.pop()] = "#"
    for chars in ("NESW", "nesw"):
        for _ in range(min(rng.randint(0, k), len(free))):
            cells[free.pop()] = rng.choice(chars)
    return "".join(cells)


def python_successors(b, player, k, geo):
    out = Counter()
    for _, (kind, x) in R.moves(R.from_str(b), player, k, geo):
        out[f"END {x}" if kind == "end" else R.to_str(x)] += 1
    return out


def c_successors(solver, b, player):
    tok = subprocess.run([solver, "dump", b, str(player)], capture_output=True, text=True, check=True).stdout.split()
    out, i = Counter(), 0
    while i < len(tok):
        if tok[i] == "END":
            out[f"END {tok[i + 1]}"] += 1; i += 2
        else:
            out[tok[i]] += 1; i += 1
    return out


def main():
    if len(sys.argv) < 5:
        print(__doc__); return 2
    solver, n, k, count = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), int(sys.argv[4])
    seed = int(sys.argv[5]) if len(sys.argv) > 5 else 2027
    rng, geo = random.Random(seed), R.Geometry(n)
    same = diff = moves = 0
    for _ in range(count):
        b = random_board(rng, n, k)
        for player in (0, 1):
            py, c = python_successors(b, player, k, geo), c_successors(solver, b, player)
            moves += sum(py.values())
            if py == c:
                same += 1
            else:
                diff += 1
                print("DIFFERENCE", b, "player", player, "python-only", dict(py - c), "C-only", dict(c - py))
    print(f"check_moves Siam({n},{k}): {count} positions x 2 players: {same} identical, {diff} different; {moves} moves compared")
    return 1 if diff else 0


if __name__ == "__main__":
    sys.exit(main())
