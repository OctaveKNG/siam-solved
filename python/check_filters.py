"""
check_filters.py -- the restrictions of the asymmetric ablation select the same moves in C and in Python.

On random positions of Siam(n,k), compares the multiset of successors allowed to D (player 0) by
`siam_asym MASK dump BOARD` and by asym_check.allowed on the moves of siam_rules.py. Also counts the positions
where the restriction removes at least one move, to show that each restriction was actually exercised.

Usage: python3 -I check_filters.py SOLVER N K COUNT MASK [SEED]
  SOLVER  siam_asym built with the same N and K
Prints one summary line; exit code 1 on any difference.
"""
import os
import random
import subprocess
import sys
from collections import Counter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import siam_rules as R  # noqa: E402
from asym_check import allowed, parse_mask  # noqa: E402
from check_moves import random_board  # noqa: E402


def main():
    if len(sys.argv) < 6:
        print(__doc__); return 2
    solver, n, k, count, mtext = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), int(sys.argv[4]), sys.argv[5]
    seed = int(sys.argv[6]) if len(sys.argv) > 6 else 2027
    mask, rng, geo = parse_mask(mtext), random.Random(seed), R.Geometry(n)
    same = diff = restricted = removed = 0
    for _ in range(count):
        b = random_board(rng, n, k)
        board = R.from_str(b)
        allm = R.moves(board, 0, k, geo)
        py = Counter()
        for lab, (kind, x) in allm:
            if allowed(board, lab, (kind, x), mask, geo):
                py[f"END {x}" if kind == "end" else R.to_str(x)] += 1
        cut = len(allm) - sum(py.values())
        restricted += cut > 0; removed += cut
        tok = subprocess.run([solver, mtext, "dump", b], capture_output=True, text=True, check=True).stdout.split()
        c, i = Counter(), 0
        while i < len(tok):
            if tok[i] == "END": c[f"END {tok[i + 1]}"] += 1; i += 2
            else: c[tok[i]] += 1; i += 1
        if c == py: same += 1
        else:
            diff += 1
            if diff <= 5: print("DIFFERENCE", b, "C only", c - py, "python only", py - c)
    print(f"check_filters Siam({n},{k}) mask {mtext}: {count} positions, {same} identical, {diff} different; "
          f"the restriction removes moves in {restricted} positions ({removed} moves)")
    return 1 if diff else 0


if __name__ == "__main__":
    sys.exit(main())
