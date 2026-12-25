"""
siam_lab.py -- referee for hand-written defensive strategies in Siam with one animal per side.

A strategy is a function  strategy(board) -> label  where `board` is a tuple of 25 cell codes
(see siam_rules.py) in which the DEFENDER is player 0 (uppercase, to move) and the attacker is
player 1 (lowercase). The returned label must be one of those listed by moves(board).

check(strategy, defender_first, invariant) explores every possible attacker move against the
strategy, from the initial position, and returns either
    (True, number of positions met)                       -- the strategy keeps the invariant forever
    (False, reason, list of moves in readable form)       -- a counterexample line
Invariants: "freeze"   rocks stay on b3 c3 d3
            "layouts5" rocks stay on b3 c3 d3, or one end rock moved one square up or down
            "layouts3" rocks stay on b3 c3 d3, b2 c3 d3 or b3 c3 d2 (one end rock one square down)
            "no_border" no rock ever stands on the border (implies that nobody can win)
Positions are identified up to the 8 symmetries of the board (symmetric=False: not identified; use it
for "layouts3", which is not symmetric under all 8 symmetries).

Also in this file:
  freeze_strategy             Theorem 1, the second player's freezing strategy (hand-written rule)
  check_freeze_odd_n(n)       the same strategy checked on an n x n board, n odd
  certificate_strategy(path)  Alternative first-player strategy from a layout certificate (JSON table)
  safety_game(family)         independent pure-Python computation of who can keep the rocks in a family
"""
import siam_rules as R

GEO = R.Geometry(5)
DIRS = "NESW"
SQ = [f"{'abcde'[s % 5]}{s // 5 + 1}" for s in range(25)]
def sq(name): return SQ.index(name)

_SYMS = [(1,0,0,1),(0,-1,1,0),(-1,0,0,-1),(0,1,-1,0),(-1,0,0,1),(1,0,0,-1),(0,1,1,0),(0,-1,-1,0)]
_PERM, _OMAP = [], []
for M in _SYMS:
    perm = []
    for s in range(25):
        cx, cy = 2 * (s % 5) - 4, 2 * (s // 5) - 4
        nx, ny = M[0] * cx + M[1] * cy, M[2] * cx + M[3] * cy
        perm.append(((ny + 4) // 2) * 5 + (nx + 4) // 2)
    om = []
    for o in range(4):
        vx, vy = M[0] * R.DX[o] + M[1] * R.DY[o], M[2] * R.DX[o] + M[3] * R.DY[o]
        om.append([k for k in range(4) if (R.DX[k], R.DY[k]) == (vx, vy)][0])
    _PERM.append(perm); _OMAP.append(om)

def key(board):
    best = None
    for perm, om in zip(_PERM, _OMAP):
        t = [0] * 25
        for s, c in enumerate(board):
            t[perm[s]] = c if c < 2 else R.animal(R.owner(c), om[R.orient(c)])
        t = tuple(t)
        if best is None or t < best: best = t
    return best

def moves(board):
    """Legal moves of the side to move (player 0): list of (label, outcome)."""
    return R.moves(board, 0, 1, GEO)

def animal_of(board, p):
    """(square, orientation) of player p's animal, or None if it is in reserve."""
    for s, c in enumerate(board):
        if R.is_animal(c) and R.owner(c) == p: return s, R.orient(c)
    return None

WALL = {sq("b3"), sq("c3"), sq("d3")}
_LAYOUTS5 = [WALL] + [WALL - {sq(a)} | {sq(b)} for a, b in (("b3","b2"),("b3","b4"),("d3","d2"),("d3","d4"))]
_LAYOUTS3 = [WALL] + [WALL - {sq(a)} | {sq(b)} for a, b in (("b3","b2"),("d3","d2"))]
def rocks(board): return {s for s, c in enumerate(board) if c == R.ROCK}
INVARIANTS = {
    "freeze": lambda b: rocks(b) == WALL,
    "layouts5": lambda b: rocks(b) in _LAYOUTS5,
    "layouts3": lambda b: rocks(b) in _LAYOUTS3,     # b3 c3 d3, b2 c3 d3, b3 c3 d2
    "no_border": lambda b: not any(GEO.border[s] for s in rocks(b)),
}

def readable(label, who):
    p = label.split()
    if p[0] == "enter": t = f"entre en {SQ[int(p[1])]} tourné {DIRS[int(p[2])]}"
    elif p[0] == "enter-push": t = f"entre en poussant en {SQ[int(p[1])]} vers {DIRS[int(p[2])]}"
    elif p[0] == "move": t = f"va {SQ[int(p[1])]}-{SQ[int(p[2])]} tourné {DIRS[int(p[3])]}"
    elif p[0] == "rotate": t = f"se tourne en {SQ[int(p[1])]} vers {DIRS[int(p[2])]}"
    elif p[0] == "exit": t = f"sort de {SQ[int(p[1])]}"
    else: t = f"pousse depuis {SQ[int(p[1])]} vers {DIRS[int(p[2])]}"
    return f"{who} {t}"

def check(strategy, defender_first, invariant="freeze", limit=200000, symmetric=True):
    """symmetric=False: no identification up to symmetry (slower, but certifies the strategy
    exactly as written, not its symmetric version)."""
    inv = INVARIANTS[invariant]
    names = ("éléphants", "rhinocéros")
    defender_name = names[0] if defender_first else names[1]
    attacker_name = names[1] if defender_first else names[0]
    def defend(board, path):
        lab = strategy(board)
        legal = dict(moves(board))
        if lab is None or lab not in legal:
            return None, ("la stratégie ne propose aucun coup légal", path)
        kind, x = legal[lab]
        path = path + [readable(lab, defender_name)]
        if kind == "end" or not inv(x): return None, ("le défenseur casse lui-même l'invariant", path)
        return R.swap_colours(x), path
    start = R.initial_board(5)
    stack, seen = [], set()
    if defender_first:
        b, p = defend(start, [])
        if b is None: return (False,) + p
        stack.append((b, p))
    else:
        stack.append((start, []))
    while stack:
        board, path = stack.pop()
        k = key(board) if symmetric else board
        if k in seen: continue
        seen.add(k)
        if len(seen) > limit: return False, "trop de positions", path
        for lab, (kind, x) in moves(board):
            p = path + [readable(lab, attacker_name)]
            if kind == "end" or not inv(x): return False, "l'attaquant casse l'invariant", p
            b2, p2 = defend(R.swap_colours(x), p)
            if b2 is None: return (False,) + p2
            stack.append((b2, p2))
    return True, len(seen)

# ---------------------------------------------------------------- example: the plain mirror
def mirror_square(s): return (4 - s // 5) * 5 + s % 5
MIRROR_DIR = {0: 2, 1: 1, 2: 0, 3: 3}          # N <-> S, E and W unchanged

def mirror_strategy(board):
    """Put the defender's animal on the mirror image of the attacker's across row 3
    (same column, rows 1<->5 and 2<->4, orientation N<->S), or in reserve if the attacker is."""
    a = animal_of(board, 1)
    target = None if a is None else (mirror_square(a[0]), MIRROR_DIR[a[1]])
    for lab, (kind, x) in moves(board):
        if kind == "board" and animal_of(x, 0) == target:
            return lab
    return None

# ---------------------------------------------------------------- Theorem 1: the second player freezes the rocks
# check(freeze_strategy, defender_first=False, invariant="freeze")                  -> (True, 78)
# check(freeze_strategy, defender_first=False, invariant="freeze", symmetric=False) -> (True, 183)
ROW_ENDS = {sq("a3"), sq("e3")}
VEC = {0: (0, 1), 1: (1, 0), 2: (0, -1), 3: (-1, 0)}   # N, E, S, W  (row 1 at the bottom)

def toward(s, t):
    """Direction (0..3) from square s to square t if they share a row or a column, else None."""
    sx, sy, tx, ty = s % 5, s // 5, t % 5, t // 5
    if sx == tx and sy != ty: return 0 if ty > sy else 2
    if sy == ty and sx != tx: return 1 if tx > sx else 3
    return None

def between(s, t):
    dx, dy = VEC[toward(s, t)]; x, y = s % 5 + dx, s // 5 + dy; out = []
    while (x, y) != (t % 5, t // 5):
        out.append(y * 5 + x); x += dx; y += dy
    return out

def aims(board, a, d):
    """The attacker (square a[0], facing a[1]) faces the defender's square, with only rocks in between."""
    return (a is not None and d is not None and toward(a[0], d[0]) == a[1]
            and all(board[q] == R.ROCK for q in between(a[0], d[0])))

def could_aim(a):
    """Squares from which the attacker could, by a rotation, come to aim at a defender standing on the
    mirror square: rows 2 and 4 in columns b-d, the row ends a3 and e3, and a2, a4, e2, e4."""
    s = a[0]; x, y = s % 5, s // 5
    return (y in (1, 3) and 1 <= x <= 3) or s in ROW_ENDS or (x in (0, 4) and y in (1, 3))

def freeze_strategy(board):
    """Defender = player 0 (to move). Never pushes.
    Placement: attacker in reserve -> defender in reserve;
               attacker on a row end (a3/e3) -> defender on a square next to it in the same column;
               otherwise -> defender on the mirror square of the attacker (same column, rows 1<->5, 2<->4).
    Orientation: if the attacker aims at the defender, the defender faces the attacker;
                 otherwise, if could_aim(attacker), the defender must NOT face the attacker;
                 otherwise free. Among the moves allowed, the first in alphabetical order."""
    a = animal_of(board, 1); cands = []
    for lab, (kind, x) in moves(board):
        if kind != "board" or lab.split()[0] in ("push", "enter-push"): continue
        d = animal_of(x, 0)
        if a is None:
            if d is not None: continue
        elif a[0] in ROW_ENDS:
            if d is None or abs(d[0] - a[0]) != 5: continue
        else:
            if d is None or d[0] != mirror_square(a[0]): continue
        if d is not None and a is not None:
            facing_a = toward(d[0], a[0]) == d[1]
            if aims(x, a, d):
                if not facing_a: continue
            elif could_aim(a) and facing_a:
                continue
        cands.append(lab)
    return sorted(cands)[0] if cands else None

def check_freeze_odd_n(n, max_positions=2_000_000):
    """Same strategy on an n x n board (n odd), rocks on the n-2 inner squares of the middle row,
    one animal per side, the attacker (first player) moving first. No symmetry reduction.
    Returns (True, number of positions) or (False, reason)."""
    g = R.Geometry(n); mid = n // 2
    rocks0 = {mid * n + x for x in range(1, n - 1)}
    ends = {mid * n, mid * n + n - 1}
    def msq(s): return (n - 1 - s // n) * n + s % n
    def tow(s, t):
        sx, sy, tx, ty = s % n, s // n, t % n, t // n
        if sx == tx and sy != ty: return 0 if ty > sy else 2
        if sy == ty and sx != tx: return 1 if tx > sx else 3
        return None
    def betw(s, t):
        dx, dy = VEC[tow(s, t)]; x, y = s % n + dx, s // n + dy; out = []
        while (x, y) != (t % n, t // n): out.append(y * n + x); x += dx; y += dy
        return out
    def an(b, p):
        for s, c in enumerate(b):
            if R.is_animal(c) and R.owner(c) == p: return (s, R.orient(c))
        return None
    def aim(b, a, d):
        return (a is not None and d is not None and tow(a[0], d[0]) == a[1]
                and all(b[q] == R.ROCK for q in betw(a[0], d[0])))
    def could(a):
        s = a[0]; x, y = s % n, s // n
        return ((y in (mid - 1, mid + 1) and 1 <= x <= n - 2) or s in ends
                or (x in (0, n - 1) and y in (mid - 1, mid + 1)))
    def strat(board):
        a = an(board, 1); cands = []
        for lab, (kind, x) in R.moves(board, 0, 1, g):
            if kind != "board" or lab.split()[0] in ("push", "enter-push"): continue
            d = an(x, 0)
            if a is None:
                if d is not None: continue
            elif a[0] in ends:
                if d is None or abs(d[0] - a[0]) != n: continue
            else:
                if d is None or d[0] != msq(a[0]): continue
            if d is not None and a is not None:
                fa = tow(d[0], a[0]) == d[1]
                if aim(x, a, d):
                    if not fa: continue
                elif could(a) and fa: continue
            cands.append(lab)
        return sorted(cands)[0] if cands else None
    def frozen(b): return {s for s, c in enumerate(b) if c == R.ROCK} == rocks0
    start = R.initial_board(n); seen = set(); stack = [start]
    while stack:
        b = stack.pop()
        if b in seen: continue
        seen.add(b)
        if len(seen) > max_positions: return None, len(seen)
        for lab, (kind, x) in R.moves(b, 0, 1, g):
            if kind == "end" or not frozen(x): return False, ("attacker breaks", R.to_str(b), lab)
            after = R.swap_colours(x)
            l2 = strat(after)
            if l2 is None: return False, ("no reply", R.to_str(after))
            k2, x2 = dict(R.moves(after, 0, 1, g))[l2]
            if k2 == "end" or not frozen(x2): return False, ("defender breaks", R.to_str(after), l2)
            stack.append(R.swap_colours(x2))
    return True, len(seen)

# ---------------------------------------------------------------- Alternative certificates for 5 (or 3) layouts
# The strategy is a table (computed, not hand-written):
# check(certificate_strategy("certificate_first_player_k1.json"), True, "layouts5", symmetric=False)          -> (True, 1048)
# check(certificate_strategy("certificate_first_player_k1_3layouts.json"), True, "layouts3", symmetric=False) -> (True, 689)
def certificate_strategy(path="certificate_first_player_k1.json"):
    import json
    with open(path) as f: cert = json.load(f)
    first = cert["first_move"]; table = {}
    for entry in cert["positions"]:
        b = R.from_str(entry["position"])
        legal = dict(moves(b))
        for lab_r, lab_e in entry["replies"].items():
            kind, x = legal[lab_r]
            if kind == "board":
                table.setdefault(R.swap_colours(x), lab_e)
    start = R.initial_board(5)
    def strategy(board):
        return first if board == start else table.get(board)
    return strategy

# ---------------------------------------------------------------- safety games, pure Python (independent of the C code)
def layout_family(*names):
    """layout_family("b3 c3 d3", "b2 c3 d3") -> set of rock sets."""
    return {frozenset(sq(s) for s in name.split()) for name in names}

def safety_game(family, n=5, K=1):
    """Who can keep the rocks inside `family` (a set of frozensets of squares)? The attacker wins as soon
    as the rocks leave the family (whoever moved them) or a rock leaves the board. No symmetry reduction;
    fine for small families with K = 1 (a few seconds for n = 5), too big in memory for n = 7 beyond ~5 layouts.
    Returns {"second player defends": d, "first player defends": d} where d is None if the defender holds,
    else the number of plies the attacker needs from the initial position."""
    geo = R.Geometry(n); start = R.initial_board(n)
    index, boards, roles, succ = {}, [], [], []
    def node(b, role):
        k = (b, role)
        if k not in index:
            index[k] = len(boards); boards.append(b); roles.append(role); succ.append(None)
        return index[k]
    todo = [node(start, 0), node(start, 1)]          # role 0: attacker to move
    while todo:
        i = todo.pop()
        if succ[i] is not None: continue
        out = []
        for _, (kind, x) in R.moves(boards[i], 0, K, geo):
            if kind == "end" or frozenset(s for s, c in enumerate(x) if c == R.ROCK) not in family:
                out.append(-1)
            else:
                j = node(R.swap_colours(x), 1 - roles[i]); out.append(j)
                if succ[j] is None: todo.append(j)
        succ[i] = out
    val = [None] * len(boards); t = 0
    while True:
        t += 1; new = []
        for i, out in enumerate(succ):
            if val[i] is not None: continue
            ds = [1 if j < 0 else (None if val[j] is None else val[j] + 1) for j in out]
            if roles[i] == 0:
                ok = [d for d in ds if d is not None and d <= t]
                if ok: new.append((i, min(ok)))
            elif all(d is not None and d <= t for d in ds):
                new.append((i, max(ds)))
        for i, d in new: val[i] = d
        if not new: break
    return {"second player defends": val[index[(start, 0)]], "first player defends": val[index[(start, 1)]]}

# Examples (n = 5, one animal per side):
#   safety_game(layout_family("b3 c3 d3"))                                 -> second holds, first broken in 8
#   safety_game(layout_family("b3 c3 d3", "b2 c3 d3", "b3 c3 d2"))         -> both hold
#   safety_game(layout_family("b3 c3 d3", "b2 c3 d3", "b3 c3 d4"))         -> first broken in 8
