"""
asym_check.py -- the asymmetric ablation (src/siam_asym.c) redone in pure Python, compared position by position.

D, the defender, plays under a restriction (MASK), A under the full rules. The restrictions are written here
again from the move labels of siam_rules.py, independently of the C code:
  M1   no move by which D wins (a rock pushed off the board in D's favour)
  M2a  no push moving a rock from a border square to an inner square
  M2b  no push moving a rock that stands on a border square
  M4a  no non-simple push (line with two rocks or more, or with an animal facing the pusher)
  M4b  as M4a, only when at least one rock stands on the border
The retrograde analysis is that of exact_check.py (every board, no symmetry, breadth-first propagation along
predecessor lists), with the role of the side to move added to the state.

Usage: python3 -I asym_check.py SOLVER TABLE N K MASK
  SOLVER, TABLE  siam_asym built for Siam(N,K) and its table solved with MASK ('none', 'M1', 'M2a+M4a', ...)
Practical for Siam(3,1), Siam(3,2), Siam(4,1). Exit code 1 on any difference.
"""
import os
import subprocess
import sys
from array import array

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import siam_rules as R  # noqa: E402
from exact_check import all_boards  # noqa: E402

NAMES = ("M1", "M2a", "M2b", "M4a", "M4b")


def parse_mask(text):
    return set() if text == "none" else set(text.split("+"))


def allowed(board, label, outcome, mask, geo):
    """May D (player 0) play this move? `label` and `outcome` as returned by siam_rules.moves."""
    kind, x = outcome
    if "M1" in mask and kind == "end" and x == 0:
        return False
    parts = label.split()
    if parts[0] not in ("push", "enter-push"):
        return True
    s, d = int(parts[1]), int(parts[2])
    q = geo.step[s][d] if parts[0] == "push" else s          # first square of the line ahead of the pusher
    line = []
    while q is not None and board[q] != R.EMPTY:
        line.append(q); q = geo.step[q][d]
    rocks = [q for q in line if board[q] == R.ROCK]
    inward = any(geo.border[q] and geo.step[q][d] is not None and not geo.border[geo.step[q][d]] for q in rocks)
    border_rock = any(geo.border[q] for q in rocks)
    simple = len(rocks) <= 1 and not any(R.is_animal(board[q]) and R.orient(board[q]) == (d + 2) % 4 for q in line)
    if "M2a" in mask and inward:
        return False
    if "M2b" in mask and border_rock:
        return False
    if "M4a" in mask and not simple:
        return False
    if "M4b" in mask and not simple and any(c == R.ROCK and geo.border[q] for q, c in enumerate(board)):
        return False
    return True


def role_moves(board, role, k, mask, geo):
    ms = R.moves(board, 0, k, geo)
    if role == 0:
        ms = [(lab, out) for lab, out in ms if allowed(board, lab, out, mask, geo)]
    return ms


def solve(n, k, mask):
    """Value of every (board, role), side to move = player 0: 'D', 'W<d>' or 'L<d>'."""
    geo = R.Geometry(n)
    boards = list(all_boards(n, k))
    index = {b: i for i, b in enumerate(boards)}
    P = len(boards)
    succ_start, succ = array("q", [0]), array("l")
    immwin = bytearray(2 * P)
    nomove = 0
    for role in (0, 1):
        for i, b in enumerate(boards):
            ms = role_moves(b, role, k, mask, geo)
            nomove += not ms
            for _, (kind, x) in ms:
                if kind == "end":
                    if x == 0: immwin[role * P + i] = 1
                    else: succ.append(-1)
                else:
                    succ.append((1 - role) * P + index[R.swap_colours(x)])
            succ_start.append(len(succ))
    if nomove:
        raise SystemExit(f"{nomove} positions without an allowed move")
    T = 2 * P
    remaining, pred_count = array("l", [0]) * T, array("l", [0]) * T
    for i in range(T):
        for e in range(succ_start[i], succ_start[i + 1]):
            j = succ[e]
            if j >= 0:
                remaining[i] += 1; pred_count[j] += 1
    pred_start = array("q", [0]) * (T + 1)
    for j in range(T):
        pred_start[j + 1] = pred_start[j] + pred_count[j]
    fill, pred = array("q", pred_start[:T]), array("l", [0]) * pred_start[T]
    for i in range(T):
        for e in range(succ_start[i], succ_start[i + 1]):
            j = succ[e]
            if j >= 0:
                pred[fill[j]] = i; fill[j] += 1
    value, frontier = [None] * T, []
    for i in range(T):
        if immwin[i]:
            value[i] = "W1"; frontier.append(i)
        elif remaining[i] == 0:
            value[i] = "L1"; frontier.append(i)            # every allowed move pushes a rock off for the opponent
    d = 1
    while frontier:
        nxt = []
        for j in frontier:
            won = value[j][0] == "W"
            for e in range(pred_start[j], pred_start[j + 1]):
                i = pred[e]
                if value[i] is not None:
                    continue
                if not won:
                    value[i] = f"W{d + 1}"; nxt.append(i)
                else:
                    remaining[i] -= 1
                    if remaining[i] == 0:
                        value[i] = f"L{d + 1}"; nxt.append(i)
        frontier, d = nxt, d + 1
    return {(boards[i % P], i // P): (value[i] or "D") for i in range(T)}


def main():
    if len(sys.argv) < 6:
        print(__doc__); return 2
    solver, table, n, k, mtext = sys.argv[1], sys.argv[2], int(sys.argv[3]), int(sys.argv[4]), sys.argv[5]
    mask = parse_mask(mtext)
    if not mask <= set(NAMES):
        print("unknown restriction", mask - set(NAMES)); return 2
    py = solve(n, k, mask)
    out = subprocess.run([solver, mtext, "list", table], capture_output=True, text=True, check=True).stdout
    diff = classes = 0
    for line in out.splitlines():
        role, b, v = line.split()
        classes += 1
        pv = py[(R.from_str(b), int(role))]
        if pv != v:
            diff += 1
            if diff <= 10: print("DIFFERENCE role", role, b, "C", v, "python", pv)
    from count_positions import MATRICES, symmetry
    syms = [symmetry(m, n) for m in MATRICES]
    asym = 0
    for (bd, role), v in py.items():
        for perm, omap in syms:
            img = [R.EMPTY] * len(bd)
            for s, cell in enumerate(bd):
                img[perm[s]] = cell if cell < 2 else R.animal(R.owner(cell), omap[R.orient(cell)])
            asym += py[(tuple(img), role)] != v
    cnt = {(r, x): sum(1 for (b, rr), v in py.items() if rr == r and v[0] == x) for r in (0, 1) for x in "WLD"}
    print(f"asym_check Siam({n},{k}) mask {mtext}: python {len(py)} states "
          f"(D to move: W {cnt[0, 'W']} L {cnt[0, 'L']} D {cnt[0, 'D']}; A to move: W {cnt[1, 'W']} L {cnt[1, 'L']} D {cnt[1, 'D']}); "
          f"C {classes} classes, {classes - diff} identical values and depths, {diff} different; {asym} values changed by a symmetry")
    return 1 if diff or asym else 0


if __name__ == "__main__":
    sys.exit(main())
