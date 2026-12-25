"""
siam_rules.py -- reference implementation of the rules of Siam (Didier Dhorbait, Ferti 2005),
as formalised for exhaustive solving. Independent of the C solver, used to cross-check it.

Board n x n (standard n = 5). Square s = y*n + x, x = column (a, b, ...), y = row (1, 2, ...).
Cell codes: 0 empty, 1 rock, 2 + 4*p + o animal of player p (0 = elephants, who move first;
1 = rhinos) facing o (0 N, 1 E, 2 S, 3 W). Each player owns K animals; the others are in reserve.

Conventions:
  * ENTER       a reserve animal on an empty border square, any orientation;
  * ENTER-PUSH  a reserve animal on an occupied border square, facing inward, pushing the line
                (a corner can be entered from either of its two outer sides);
  * MOVE        an animal to an orthogonally adjacent empty square, any orientation;
  * ROTATE      an animal in place, to a different orientation;
  * EXIT        an animal standing on a border square back to reserve;
  * PUSH        an animal facing an occupied square moves one square forward, pushing the line.
  The line is the pusher plus the contiguous pieces ahead of it, up to the first empty square or
  the edge. net = (#animals of the line facing the push direction, pusher included, either owner)
  - (#animals facing the opposite way); sideways animals count 0. Legal iff net >= 1 and
  net >= #rocks of the line. A piece pushed off the board: an animal goes back to its owner's
  reserve; a rock ends the game, won by the owner of the animal of the line closest to that rock
  among those facing the push direction (possibly the pusher's opponent). No repetition rule:
  play that never ends is a draw.
"""
EMPTY, ROCK = 0, 1
DX, DY = (0, 1, 0, -1), (1, 0, -1, 0)          # N E S W
ECH, RCH = "NESW", "nesw"

def animal(p, o): return 2 + 4 * p + o
def is_animal(c): return c >= 2
def owner(c): return (c - 2) // 4
def orient(c): return (c - 2) % 4

class Geometry:
    def __init__(self, n=5):
        self.n, self.S = n, n * n
        self.step = []
        for s in range(self.S):
            x, y = s % n, s // n
            row = []
            for d in range(4):
                X, Y = x + DX[d], y + DY[d]
                row.append(Y * n + X if 0 <= X < n and 0 <= Y < n else None)
            self.step.append(row)
        self.border = [s % n in (0, n - 1) or s // n in (0, n - 1) for s in range(self.S)]

def to_str(board):
    out = []
    for c in board:
        if c == EMPTY: out.append(".")
        elif c == ROCK: out.append("#")
        else: out.append((ECH if owner(c) == 0 else RCH)[orient(c)])
    return "".join(out)

def from_str(text):
    b = []
    for ch in text:
        if ch == ".": b.append(EMPTY)
        elif ch == "#": b.append(ROCK)
        elif ch in ECH: b.append(animal(0, ECH.index(ch)))
        elif ch in RCH: b.append(animal(1, RCH.index(ch)))
        else: raise ValueError(ch)
    return tuple(b)

def swap_colours(board):
    return tuple(c if c < 2 else (c + 4 if c < 6 else c - 4) for c in board)

def initial_board(n=5):
    b = [EMPTY] * (n * n)
    mid = n // 2
    for x in range(1, n - 1):
        b[mid * n + x] = ROCK
    return tuple(b)

def push(board, start, d, pusher, from_sq, geo):
    """`pusher` (an animal facing d) arrives on `start`, pushing the line ahead in direction d.
    Returns None if illegal, ('end', winner) if a rock leaves the board, else ('board', board)."""
    squares, sq = [], start
    while sq is not None and board[sq] != EMPTY:
        squares.append(sq)
        sq = geo.step[sq][d]
    pieces = [board[q] for q in squares]
    animals = [pusher] + [c for c in pieces if is_animal(c)]
    net = sum(1 if orient(c) == d else (-1 if orient(c) == (d + 2) % 4 else 0) for c in animals)
    if net < 1 or net < pieces.count(ROCK):
        return None
    moved = [pusher] + pieces                      # in order, from the pusher towards the edge
    targets = squares + ([sq] if sq is not None else [])
    if len(targets) < len(moved):                  # the last piece leaves the board
        fallen, moved = moved[-1], moved[:-1]
        if fallen == ROCK:
            facing = [c for c in moved if is_animal(c) and orient(c) == d]
            return ("end", owner(facing[-1]))      # last one listed = closest to the rock
    b = list(board)
    if from_sq is not None:
        b[from_sq] = EMPTY
    for q, c in zip(targets, moved):
        b[q] = c
    return ("board", tuple(b))

def moves(board, p, K, geo):
    """All legal moves of player p: list of (label, outcome), outcome ('end', winner) or ('board', b)."""
    out = []
    mine = [s for s in range(geo.S) if is_animal(board[s]) and owner(board[s]) == p]
    if len(mine) < K:
        for s in range(geo.S):
            if not geo.border[s]:
                continue
            if board[s] == EMPTY:
                for o in range(4):
                    b = list(board); b[s] = animal(p, o)
                    out.append((f"enter {s} {o}", ("board", tuple(b))))
            else:
                for d in range(4):
                    if geo.step[s][(d + 2) % 4] is None:      # arriving from outside, moving d
                        r = push(board, s, d, animal(p, d), None, geo)
                        if r is not None:
                            out.append((f"enter-push {s} {d}", r))
    for s in mine:
        c = board[s]; o = orient(c)
        for u in range(4):
            t = geo.step[s][u]
            if t is not None and board[t] == EMPTY:
                for o2 in range(4):
                    b = list(board); b[s] = EMPTY; b[t] = animal(p, o2)
                    out.append((f"move {s} {t} {o2}", ("board", tuple(b))))
        for o2 in range(4):
            if o2 != o:
                b = list(board); b[s] = animal(p, o2)
                out.append((f"rotate {s} {o2}", ("board", tuple(b))))
        if geo.border[s]:
            b = list(board); b[s] = EMPTY
            out.append((f"exit {s}", ("board", tuple(b))))
        t = geo.step[s][o]
        if t is not None and board[t] != EMPTY:
            r = push(board, t, o, c, s, geo)
            if r is not None:
                out.append((f"push {s} {o}", r))
    return out

def win_within(board, d, K, geo, memo):
    """Player 0 (to move) can force a rock off the board in his favour within d plies."""
    key = ("W", board, d)
    if key in memo: return memo[key]
    if d < 1:
        return False
    res = False
    for _, (kind, x) in moves(board, 0, K, geo):
        if kind == "end":
            if x == 0: res = True; break
        elif d >= 2 and loss_within(swap_colours(x), d - 1, K, geo, memo):
            res = True; break
    memo[key] = res
    return res

def loss_within(board, d, K, geo, memo):
    """Whatever player 0 (to move) does, player 1 wins within d plies."""
    key = ("L", board, d)
    if key in memo: return memo[key]
    res = d >= 1
    if res:
        for _, (kind, x) in moves(board, 0, K, geo):
            if kind == "end":
                if x == 0: res = False; break
            elif not (d >= 2 and win_within(swap_colours(x), d - 1, K, geo, memo)):
                res = False; break
    memo[key] = res
    return res
