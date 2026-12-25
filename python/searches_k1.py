"""searches_k1.py -- searches for one animal per side (Siam(5,1)), checking Section 5 of the paper.
Pure Python, uses siam_rules.py (same folder). Run:  python3 -I python/searches_k1.py
  * safety_game: independent safety games (no symmetry) for families of rock layouts;
  * lemma_check(n): Lemmas 1-2 (Strategy G) on every position satisfying (P) and (O), n = 5, 7, 9, 11
    (309, 637, 1093, 1677 positions);
  * Proposition 1: the first player cannot freeze the rocks (broken in 8 plies);
  * see check_families.py for all 64 families in Proposition 2;
  * the four entries on c5 are the only first moves keeping the rocks in {W, V, V'}.
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import time, collections
import siam_rules as RR
G5 = RR.Geometry(5)

def rockset(b): return frozenset(s for s, c in enumerate(b) if c == RR.ROCK)

def safety_game(family, K=1, geo=G5, n=5):
    """Independent pure-Python safety game (no symmetry). States: (board with mover = player 0, role) role 0 = attacker to move.
    Returns dict state -> plies until the attacker breaks the family (None = defender holds), for every reachable state."""
    start = RR.initial_board(n)
    succ = {}
    stack = [(start, 0), (start, 1)]
    while stack:
        st = stack.pop()
        if st in succ: continue
        b, role = st
        out = []
        for lab, (kind, x) in RR.moves(b, 0, K, geo):
            if kind == 'end' or rockset(x) not in family:
                out.append(None)            # family broken by this move
            else:
                nxt = (RR.swap_colours(x), 1 - role)
                out.append(nxt)
                if nxt not in succ: stack.append(nxt)
        succ[st] = out
    # least fixed point: depth = plies until break, attacker optimal (min), defender optimal (max)
    INF = None
    val = {st: None for st in succ}
    t = 0
    while True:
        t += 1; changed = []
        for st, out in succ.items():
            if val[st] is not None: continue
            b, role = st
            if role == 0:   # attacker to move: needs one move that breaks or leads to a broken state within t-1
                best = None
                for nx in out:
                    d = 1 if nx is None else (None if val[nx] is None else val[nx] + 1)
                    if d is not None and d <= t and (best is None or d < best): best = d
                if best is not None: changed.append((st, best))
            else:           # defender to move: every move breaks or leads to a broken state
                worst = 0; ok = True
                for nx in out:
                    d = 1 if nx is None else (None if val[nx] is None else val[nx] + 1)
                    if d is None or d > t: ok = False; break
                    worst = max(worst, d)
                if ok: changed.append((st, worst))
        for st, d in changed: val[st] = d
        if not changed: break
    return start, succ, val

def sqi(name): return (int(name[1]) - 1) * 5 + 'abcde'.index(name[0])
WALLS = frozenset(sqi(s) for s in ('b3','c3','d3'))
FAM = {
  'freeze': {WALLS},
  'layouts5': {WALLS} | {frozenset((WALLS - {sqi(a)}) | {sqi(b)}) for a, b in (('b3','b2'),('b3','b4'),('d3','d2'),('d3','d4'))},
}
res = {}
for name, fam in FAM.items():
    t0 = time.time()
    start, succ, val = safety_game(fam)
    att_first = val[(start, 0)]; def_first = val[(start, 1)]
    held = sum(v is None for v in val.values())
    res[name] = (len(succ), held, att_first, def_first)
    if att_first is not None or def_first != (8 if name == 'freeze' else None):
        raise SystemExit('Unexpected safety value for ' + name)
    if name == 'freeze':
        depths = {}
        for label, (kind, after) in RR.moves(start, 0, 1, G5):
            if kind != 'board':
                raise SystemExit('Unexpected terminal opening')
            wait = val[(RR.swap_colours(after), 0)]
            depths[label] = None if wait is None else 1 + wait
        if len(depths) != 64 or any(
                t != (8 if int(label.split()[1]) in (sqi('c1'), sqi('c5')) else 6)
                for label, t in depths.items()):
            raise SystemExit('Proposition 1 failed')
        print('Proposition 1: 56 openings at 6 plies, 8 at 8 plies')
    print(f"{name}: {len(succ)} raw states, held {held}; first player attacks -> {'holds' if att_first is None else 'broken in %d plies' % att_first}; "
          f"first player defends -> {'holds' if def_first is None else 'broken in %d plies' % def_first}  ({time.time()-t0:.0f} s)")

def lemma_check(n):
    g = RR.Geometry(n); mid = n // 2
    rocks0 = {mid * n + x for x in range(1, n - 1)}
    ends = {mid * n, mid * n + n - 1}
    VECn = {0: (0, 1), 1: (1, 0), 2: (0, -1), 3: (-1, 0)}
    def msq(s): return (n - 1 - s // n) * n + s % n
    def tow(s, t):
        sx, sy, tx, ty = s % n, s // n, t % n, t // n
        if sx == tx and sy != ty: return 0 if ty > sy else 2
        if sy == ty and sx != tx: return 1 if tx > sx else 3
        return None
    def betw(s, t):
        dx, dy = VECn[tow(s, t)]; x, y = s % n + dx, s // n + dy; out = []
        while (x, y) != (t % n, t // n): out.append(y * n + x); x += dx; y += dy
        return out
    def an(b, p):
        for s, c in enumerate(b):
            if RR.is_animal(c) and RR.owner(c) == p: return (s, RR.orient(c))
        return None
    def aim(b, a, d):
        return (a is not None and d is not None and tow(a[0], d[0]) == a[1]
                and all(b[q] == RR.ROCK for q in betw(a[0], d[0])))
    def could(a):
        s = a[0]; x, y = s % n, s // n
        return ((y in (mid - 1, mid + 1) and 1 <= x <= n - 2) or s in ends
                or (x in (0, n - 1) and y in (mid - 1, mid + 1)))
    def invariant(b):
        """b: attacker = player 0 (to move), defender = player 1."""
        if {s for s, c in enumerate(b) if c == RR.ROCK} != rocks0: return False
        a, d = an(b, 0), an(b, 1)
        if a is None: return d is None
        if d is None: return False
        if a[0] in ends:
            if abs(d[0] - a[0]) != n: return False
        elif d[0] != msq(a[0]): return False
        fa = tow(d[0], a[0]) == d[1]
        if aim(b, a, d): return fa
        if could(a): return not fa
        return True
    # enumerate every position satisfying the invariant (attacker to move)
    base = list(RR.initial_board(n)); empties = [s for s in range(n * n) if base[s] == RR.EMPTY]
    positions = [tuple(base)]
    for s in empties:
        for o in range(4):
            if s in ends: dsqs = [s + n, s - n]
            else: dsqs = [msq(s)]
            for ds in dsqs:
                for od in range(4):
                    b = list(base); b[s] = RR.animal(0, o); b[ds] = RR.animal(1, od); b = tuple(b)
                    if invariant(b): positions.append(b)
    n_push = 0; n_fail = 0; n_moves = 0
    for b in positions:
        for lab, (kind, x) in RR.moves(b, 0, 1, g):
            n_moves += 1
            if lab.split()[0] in ('push', 'enter-push'): n_push += 1; continue
            after = RR.swap_colours(x)          # defender to move, as player 0
            ok = False
            for lab2, (k2, x2) in RR.moves(after, 0, 1, g):
                if k2 != 'board' or lab2.split()[0] in ('push', 'enter-push'): continue
                if invariant(RR.swap_colours(x2)): ok = True; break
            if not ok: n_fail += 1
    return len(positions), n_moves, n_push, n_fail

for n in (5, 7, 9, 11):
    t0 = time.time(); r = lemma_check(n)
    if r[2:] != (0, 0) or r[0] != {5:309, 7:637, 9:1093, 11:1677}[n]:
        raise SystemExit(f'Unexpected results for Lemmas 1-2, n={n}: {r}')
    print(f"n={n}: {r[0]} positions satisfy the invariant; {r[1]} attacker moves; legal pushes {r[2]}; moves with no restoring reply {r[3]}  ({time.time()-t0:.1f} s)")

def layout(moves_):
    s = set(WALLS)
    for a, b in moves_: s.discard(sqi(a)); s.add(sqi(b))
    return frozenset(s)
FAM3 = {WALLS, layout((('b3','b2'),)), layout((('d3','d2'),))}
start, succ3, val3 = safety_game(FAM3)
print('states', len(succ3), 'held', sum(x is None for x in val3.values()))
SQN = [f"{'abcde'[s % 5]}{s // 5 + 1}" for s in range(25)]
def lab_read(lab):
    p = lab.split(); D='NESW'
    if p[0]=='enter': return f"entre {SQN[int(p[1])]} {D[int(p[2])]}"
    if p[0]=='enter-push': return f"entre-pousse {SQN[int(p[1])]} {D[int(p[2])]}"
    if p[0]=='move': return f"{SQN[int(p[1])]}-{SQN[int(p[2])]} {D[int(p[3])]}"
    if p[0]=='rotate': return f"tourne {SQN[int(p[1])]} {D[int(p[2])]}"
    if p[0]=='exit': return f"sort {SQN[int(p[1])]}"
    return f"pousse {SQN[int(p[1])]} {D[int(p[2])]}"
good_first = []
for lab, (kind, x) in RR.moves(start, 0, 1, G5):
    if kind == 'board' and rockset(x) in FAM3 and val3[(RR.swap_colours(x), 0)] is None:
        good_first.append(lab_read(lab))
print(len(good_first), good_first)
if sorted(good_first) != sorted("entre c5 " + d for d in "NESW"):
    raise SystemExit('Unexpected openings for the three-layout family')
