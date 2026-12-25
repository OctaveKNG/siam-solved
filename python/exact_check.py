"""
exact_check.py -- an exhaustive retrograde analysis of a small variant, written in pure Python on top of
siam_rules.py, compared position by position with a table of the C solver, draws and depths included.

It shares nothing with the C solver but the conventions: no symmetry reduction (every board, side to move
normalised), no passes over the table but a breadth-first propagation along predecessor lists, depth by
depth (fastest win, slowest loss), from the moves of siam_rules.py.

Usage: python3 -I exact_check.py SOLVER TABLE N K
  SOLVER, TABLE  a solver binary and its table for Siam(N,K) (out/nNkK/siam_v16, out/nNkK/table.bin)
Practical for Siam(3,1), Siam(3,2), Siam(4,1) (seconds to minutes). Exit code 1 on any difference.
"""
import itertools
import os
import subprocess
import sys
from array import array

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import siam_rules as R  # noqa: E402


def all_boards(n, k):
    S, r = n * n, n - 2
    for rocks in itertools.combinations(range(S), r):
        free = [s for s in range(S) if s not in rocks]
        for a in range(k + 1):
            for el in itertools.combinations(free, a):
                rest = [s for s in free if s not in el]
                for b in range(k + 1):
                    for rh in itertools.combinations(rest, b):
                        for oe in itertools.product(range(4), repeat=a):
                            for orh in itertools.product(range(4), repeat=b):
                                cells = [R.EMPTY] * S
                                for s in rocks: cells[s] = R.ROCK
                                for s, o in zip(el, oe): cells[s] = R.animal(0, o)
                                for s, o in zip(rh, orh): cells[s] = R.animal(1, o)
                                yield tuple(cells)


def solve(n, k):
    """Value of every board, side to move = player 0: 'D', 'W<d>' or 'L<d>'."""
    geo = R.Geometry(n)
    boards = list(all_boards(n, k))
    index = {b: i for i, b in enumerate(boards)}
    P = len(boards)
    succ_start, succ = array("q", [0]), array("l")        # successors of each position (one entry per move)
    immwin = bytearray(P)                                  # a move pushes a rock off in the mover's favour
    for i, b in enumerate(boards):
        for _, (kind, x) in R.moves(b, 0, k, geo):
            if kind == "end":
                if x == 0: immwin[i] = 1
                else: succ.append(-1)                      # a move that loses at once: opponent's W at depth 0
            else:
                succ.append(index[R.swap_colours(x)])
        succ_start.append(len(succ))
    remaining = array("l", [0]) * P                        # moves not yet known to lead to an opponent's win
    pred_count = array("l", [0]) * P
    for i in range(P):
        for e in range(succ_start[i], succ_start[i + 1]):
            j = succ[e]
            if j >= 0:
                remaining[i] += 1; pred_count[j] += 1
    pred_start = array("q", [0]) * (P + 1)
    for j in range(P):
        pred_start[j + 1] = pred_start[j] + pred_count[j]
    fill, pred = array("q", pred_start[:P]), array("l", [0]) * pred_start[P]
    for i in range(P):
        for e in range(succ_start[i], succ_start[i + 1]):
            j = succ[e]
            if j >= 0:
                pred[fill[j]] = i; fill[j] += 1
    value = [None] * P
    frontier = []
    for i in range(P):                                     # depth 1
        if immwin[i]:
            value[i] = "W1"; frontier.append(i)
        elif remaining[i] == 0 and succ_start[i + 1] > succ_start[i]:
            value[i] = "L1"; frontier.append(i)            # every move pushes a rock off for the opponent
    d = 1
    while frontier:
        nxt = []
        for j in frontier:
            won = value[j][0] == "W"
            for e in range(pred_start[j], pred_start[j + 1]):
                i = pred[e]
                if value[i] is not None:
                    continue
                if not won:                                # i can move to a lost position: i wins at d+1
                    value[i] = f"W{d + 1}"; nxt.append(i)
                else:
                    remaining[i] -= 1
                    if remaining[i] == 0:                  # every move of i leads to a win of the opponent
                        value[i] = f"L{d + 1}"; nxt.append(i)
        frontier, d = nxt, d + 1
    return {b: (v or "D") for b, v in zip(boards, value)}


def c_table(solver, table, maxdepth=400):
    """Every class of the C table, as (canonical board, value), via `find`."""
    out = {}
    for v in ["D"] + [f"{c}{d}" for d in range(1, maxdepth) for c in "WL"]:
        res = subprocess.run([solver, "find", table, v, "1000000000000"], capture_output=True, text=True, check=True)
        for line in res.stdout.split("\n"):
            if line.strip():
                b, val = line.split()
                out[b] = val
    return out


def main():
    if len(sys.argv) < 5:
        print(__doc__); return 2
    solver, table, n, k = sys.argv[1], sys.argv[2], int(sys.argv[3]), int(sys.argv[4])
    py = solve(n, k)
    c = c_table(solver, table)
    diff = 0
    for b, v in c.items():
        pv = py[R.from_str(b)]
        if pv != v:
            diff += 1
            if diff <= 10: print("DIFFERENCE", b, "C", v, "python", pv)
    from count_positions import MATRICES, symmetry   # the 8 symmetries, acting on squares and orientations
    syms = [symmetry(m, n) for m in MATRICES]
    asym = 0
    for bd, v in py.items():                           # the values must not depend on the symmetry
        for perm, omap in syms:
            img = [R.EMPTY] * len(bd)
            for s, cell in enumerate(bd):
                img[perm[s]] = cell if cell < 2 else R.animal(R.owner(cell), omap[R.orient(cell)])
            asym += py[tuple(img)] != v
    counts = {x: sum(1 for v in py.values() if v[0] == x) for x in "WLD"}
    print(f"exact_check Siam({n},{k}): python {len(py)} positions (W {counts['W']}, L {counts['L']}, D {counts['D']}); "
          f"C {len(c)} classes, {len(c) - diff} identical values and depths, {diff} different; "
          f"{asym} values changed by a symmetry")
    return 1 if diff or asym else 0


if __name__ == "__main__":
    sys.exit(main())
