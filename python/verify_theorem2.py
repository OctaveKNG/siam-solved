"""
verify_theorem2.py -- three-layout strategy for Siam(5,1), at the end of Section 5.2.
The filename was retained from an earlier manuscript. For the new Theorem 2 and
its five cases on general boards, see verify_general_k1.py.

The first player (elephants, here the defender D) keeps the rocks in the three layouts
    W = {b3, c3, d3},  V = {b2, c3, d3},  V' = {b3, c3, d2}
with a strategy made of four parts:
    * the opening (Lemma "opening"): enter c5 facing N, then reach a position where (P) and (O)
      of Strategy G hold, or the "sag" position (V, A on b3 facing S, D on b1 facing N);
    * Strategy G (Theorem 1), valid for either player once (P) and (O) hold;
    * the sagged guard on V (and V'), until A pushes the rock back from b1 to b3;
    * the row-2 guard on W, which freezes the rocks for ever.
This script checks each lemma on every position it is stated for (not only on the positions reached
from the start), then plays every attacker line from the initial position against the combined strategy.

Run: python3 -I python/verify_theorem2.py
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import siam_rules as R
import siam_lab as L

GEO = L.GEO
WALL = L.WALL
V = (WALL - {L.sq('b3')}) | {L.sq('b2')}           # b2 c3 d3
VP = (WALL - {L.sq('d3')}) | {L.sq('d2')}          # b3 c3 d2
FAMILY = [WALL, V, VP]
FIRING = {s for s in range(25) if s // 5 in (1, 3)} | L.ROW_ENDS     # rows 2 and 4, a3 and e3
START = R.initial_board(5)
NESW = 'NESW'

def nm(s): return L.SQ[s]
def row(s): return s // 5 + 1
def col(s): return 'abcde'[s % 5]

def lr(b):
    """left-right reflection of a board (columns a <-> e), orientations E <-> W"""
    t = [0] * 25
    for s, c in enumerate(b):
        s2 = (s // 5) * 5 + 4 - s % 5
        if c >= 2: c = R.animal(R.owner(c), {0: 0, 1: 3, 2: 2, 3: 1}[R.orient(c)])
        t[s2] = c
    return tuple(t)

# In all predicates below, b is a board with the attacker A (rhinoceros) as player 0, to move,
# and the defender D (elephant) as player 1.
def parts(b):
    return L.animal_of(b, 0), L.animal_of(b, 1)

# ---------------------------------------------------------------- Strategy G (Theorem 1)
def is_G(b):
    if L.rocks(b) != WALL: return False
    a, d = parts(b)
    if a is None: return d is None
    if d is None: return False
    if a[0] in L.ROW_ENDS:
        if abs(d[0] - a[0]) != 5: return False
    elif d[0] != L.mirror_square(a[0]): return False
    facing = L.toward(d[0], a[0]) == d[1]
    if L.aims(b, a, d): return facing
    if a[0] in FIRING: return not facing
    return True

# ---------------------------------------------------------------- threats
def threatens(b, a, d):
    """A faces D, only rocks strictly between them, and the line of A's push contains a rock
    (between them or right behind D): the push is then illegal iff D faces A."""
    if a is None or d is None or L.toward(a[0], d[0]) != a[1]: return False
    betw = L.between(a[0], d[0])
    if not all(b[q] == R.ROCK for q in betw): return False
    if betw: return True
    dx, dy = L.VEC[a[1]]
    x, y = d[0] % 5 + dx, d[0] // 5 + dy
    return 0 <= x < 5 and 0 <= y < 5 and b[y * 5 + x] == R.ROCK

def toward_A(d, a): return L.toward(d[0], a[0])

# ---------------------------------------------------------------- row-2 guard on W (Lemma "row-2 guard")
def g_row2(a):
    if a is None: return 'c2'
    c = col(a[0])
    return 'b2' if c in 'ab' else 'c2' if c == 'c' else 'd2'

def row2_guard(b):
    if L.rocks(b) != WALL: return False
    a, d = parts(b)
    if d is None: return False
    if a is not None and nm(a[0]) in ('b2', 'd2'):            # standoff
        return (nm(a[0]), NESW[a[1]], nm(d[0]), NESW[d[1]]) in {('b2', 'E', 'c2', 'W'), ('d2', 'W', 'c2', 'E')}
    if a is not None and nm(a[0]) == 'c2': return False
    if nm(d[0]) != g_row2(a): return False
    if threatens(b, a, d): return d[1] == toward_A(d, a)
    o = NESW[d[1]]
    if a is None: return o != 'S'
    if row(a[0]) >= 4 and o == 'N': return False
    if row(a[0]) == 1 and o == 'S': return False
    return True

# ---------------------------------------------------------------- sagged guard on V (Lemma "sagged guard")
def h_sag(a):
    if a is None: return 'c2'
    s = nm(a[0])
    if s == 'b3': return 'b1'
    if s in ('a3', 'a4', 'a5', 'b4', 'b5'): return 'c1'
    if s in ('a1', 'a2', 'b1', 'c1', 'c4', 'c5'): return 'c2'
    if s[0] in 'de' and s not in ('d2', 'd3'): return 'd2'
    return None

def sag_guard(b):
    if L.rocks(b) != V: return False
    a, d = parts(b)
    if d is None: return False
    if a is not None and (nm(a[0]), NESW[a[1]], nm(d[0]), NESW[d[1]]) == ('d2', 'W', 'c2', 'E'):
        return True                                              # standoff
    X = h_sag(a)
    if X is None or nm(d[0]) != X: return False
    o = NESW[d[1]]
    if threatens(b, a, d): return d[1] == toward_A(d, a)
    if a is not None and nm(a[0]) == 'b1' and a[1] == 0: return o == 'W'      # special rule
    if a is None: return o in ('N', 'E')
    if row(a[0]) >= 4 and o == 'N': return False
    if row(a[0]) == 1 and o == 'S': return False
    if X == 'b1' and o == 'N': return False
    if X == 'c2' and o == 'W' and (col(a[0]) == 'a' or row(a[0]) == 1): return False
    return True

def sag_guard_mirror(b):
    return L.rocks(b) == VP and sag_guard(lr(b))

# ---------------------------------------------------------------- opening (Lemma "opening")
def opening(b):
    if L.rocks(b) != WALL: return False
    a, d = parts(b)
    sa = None if a is None else nm(a[0]); sd = None if d is None else nm(d[0])
    if a is None and sd == 'c5' and d[1] == 0: return True                                # (i)
    if (sa, sd) in (('a2', 'b5'), ('e2', 'd5')): return True                              # (ii)
    if d is None and sa in ('a1', 'a3', 'a4', 'a5', 'b5', 'e1', 'e3', 'e4', 'e5', 'd5'):  # (iii)
        return True
    if sd == 'c1' and sa in ('b4', 'd4'): return True                                     # (iv)
    return False

# ---------------------------------------------------------------- closure checks
def all_positions(rocks):
    free = [s for s in range(25) if s not in rocks]
    places = [None] + [(s, o) for s in free for o in range(4)]
    for pa in places:
        for pd in places:
            if pa and pd and pa[0] == pd[0]: continue
            b = [0] * 25
            for s in rocks: b[s] = R.ROCK
            if pa: b[pa[0]] = R.animal(0, pa[1])
            if pd: b[pd[0]] = R.animal(1, pd[1])
            yield tuple(b)

def check_lemma(name, pred, layouts, same_target, change_target=None, change_ok=None):
    """For every position b (A to move) with pred(b): every move of A must either keep the rocks, and
    then D must have a move (keeping the rocks) into same_target; or change the rocks in an allowed way
    (change_ok), and then D must have a move into change_target. The game must never end."""
    n, failures = 0, []
    for rocks in layouts:
        for b in all_positions(rocks):
            if not pred(b): continue
            n += 1
            for lab, (kind, x) in R.moves(b, 0, 1, GEO):
                if kind == 'end':
                    failures.append((R.to_str(b), lab, 'game ends')); continue
                changed = L.rocks(x) != L.rocks(b)
                if changed and not (change_ok and change_ok(b, x)):
                    failures.append((R.to_str(b), lab, 'rock moved')); continue
                target = change_target if changed else same_target
                after = R.swap_colours(x)                       # D to move
                ok = False
                for lab2, (k2, y) in R.moves(after, 0, 1, GEO):
                    if k2 == 'board' and L.rocks(y) == L.rocks(after) and target(R.swap_colours(y)):
                        ok = True; break
                if not ok: failures.append((R.to_str(b), lab, 'no reply'))
    print(f'{name}: {n} positions, {len(failures)} failures')
    for f in failures[:5]: print('   ', f)
    expected = {'row-2 guard (W)': 237, 'sagged guard (V)': 231, 'opening (W)': 105}
    if failures or n != expected.get(name, n):
        raise SystemExit('Unexpected auxiliary check: ' + name)
    return n, failures

def back_up(b, x): return L.rocks(b) == V and L.rocks(x) == WALL      # A pushes b2 back to b3 from b1
def sag(b, x):     return L.rocks(b) == WALL and L.rocks(x) in (V, VP) # A pushes b3 (d3) down from b4 (d4)

def check_rock_count(policy):
    """Explore the given policy with the count as part of the state."""
    from collections import Counter, deque

    def reply(board):
        action = policy(board)
        if board == START and action != 'enter 22 0':
            raise SystemExit('Expected c5 N')
        kind, after = dict(L.moves(board))[action]
        if kind != 'board' or L.rocks(after) != L.rocks(board):
            raise SystemExit('Unexpected rock move by the defender')
        return R.swap_colours(after)

    queue = deque([(reply(START), 0)])
    seen = set()
    while queue:
        board, count = queue.popleft()
        if (board, count) in seen:
            continue
        seen.add((board, count))
        before = L.rocks(board)
        if before not in (WALL, V, VP) or (before == WALL) != (count in (0, 2)):
            raise SystemExit('Unexpected rock configuration or count')
        for label, (kind, after) in L.moves(board):
            if kind != 'board':
                raise SystemExit('A rock was ejected')
            now = L.rocks(after)
            if now not in (WALL, V, VP) or (before != now and WALL not in (before, now)):
                raise SystemExit('Unexpected rock transition after ' + label)
            new_count = count + int(before != now)
            if new_count > 2:
                raise SystemExit('More than two rock moves are possible')
            queue.append((reply(R.swap_colours(after)), new_count))

    boards = len({b for b, _ in seen})
    counts = Counter(c for _, c in seen)
    print('Three-layout strategy: distinct boards', boards, 'board-counter pairs', len(seen))
    print('By number of rock moves:', sorted(counts.items()))
    if boards != 675 or counts != {0: 256, 1: 315, 2: 287}:
        raise SystemExit('Unexpected counts for the three-layout strategy')


if __name__ == '__main__':
    # Lemma "row-2 guard": closed, no rock ever moves
    check_lemma('row-2 guard (W)', row2_guard, [WALL], row2_guard)
    # Lemma "sagged guard": closed; the only rock move is b2 back to b3, answered into the row-2 guard
    check_lemma('sagged guard (V)', sag_guard, [V], sag_guard, row2_guard, back_up)
    # Lemma "opening": into G or the opening situations; the only rock move is the sag, answered into the sagged guard
    check_lemma('opening (W)', opening, [WALL], lambda y: is_G(y) or opening(y),
                lambda y: sag_guard(y) or sag_guard_mirror(y), sag)

    # The combined strategy, from the initial position, against every line of the second player.
    def strategy(board):                    # board: D (elephant) = player 0, to move
        if board == START: return 'enter 22 0'          # c5 facing N
        best = []
        for lab, (kind, x) in R.moves(board, 0, 1, GEO):
            if kind != 'board': continue
            y = R.swap_colours(x)
            if L.rocks(y) != L.rocks(board): continue   # D never moves a rock
            r = L.rocks(board)
            if r == WALL:
                rank = 0 if is_G(y) else 1 if row2_guard(y) else 2 if opening(y) else None
            elif r == V:  rank = 0 if sag_guard(y) else None
            else:         rank = 0 if sag_guard_mirror(y) else None
            if rank is not None: best.append((rank, lab))
        return min(best)[1] if best else None
    result = L.check(strategy, True, 'layouts3', symmetric=False, limit=500000)
    print('referee from the initial position:', result[:2])
    if result[:2] != (True, 675):
        raise SystemExit('Unexpected result for the combined strategy')
    check_rock_count(strategy)
