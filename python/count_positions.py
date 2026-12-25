"""
count_positions.py -- number of positions of Siam(n,k), in total and up to the 8 symmetries of the square
(Burnside's lemma), as in Table 1 of the paper.

A position is a board with the side to move normalised (it owns the elephants): n-2 rocks, at most k
elephants and at most k rhinoceroses, each facing N, E, S or W. A symmetry g maps square s to g(s) and
orientation o to g(o); a board is fixed by g iff it is constant along each cycle of g on the squares, an
animal on a cycle of length L having an orientation o with g^L(o) = o.

Usage: python3 -I count_positions.py [--check]
  --check  also compare with the numbers printed in the paper and with the number of valid slots
           reported by the solver in results/*/log.txt (the tables hold exactly one slot per class)
"""
import glob
import os
import re
import sys
from math import comb

MATRICES = [(1, 0, 0, 1), (0, -1, 1, 0), (-1, 0, 0, -1), (0, 1, -1, 0),      # rotations
            (-1, 0, 0, 1), (1, 0, 0, -1), (0, 1, 1, 0), (0, -1, -1, 0)]      # reflections
DIRS = [(0, 1), (1, 0), (0, -1), (-1, 0)]                                    # N E S W


def symmetry(m, n):
    a, b, c, d = m
    perm = []
    for s in range(n * n):
        x, y = 2 * (s % n) - (n - 1), 2 * (s // n) - (n - 1)                  # centred, doubled coordinates
        X, Y = a * x + b * y, c * x + d * y
        perm.append(((Y + n - 1) // 2) * n + (X + n - 1) // 2)
    omap = [DIRS.index((a * dx + b * dy, c * dx + d * dy)) for dx, dy in DIRS]
    return perm, omap


def fixed_boards(perm, omap, n, r, k):
    seen, cycles = set(), []
    for s in range(n * n):
        if s in seen:
            continue
        L, t = 0, s
        while t not in seen:
            seen.add(t); t = perm[t]; L += 1
        cycles.append(L)
    poly = {(0, 0, 0): 1}                         # (rocks, elephants, rhinos) -> number of fixed boards
    for L in cycles:
        orients = 0
        for o in range(4):
            q = o
            for _ in range(L):
                q = omap[q]
            orients += q == o
        new = {}
        for (x, a, b), v in poly.items():
            for dx, da, db, w in ((0, 0, 0, 1), (L, 0, 0, 1), (0, L, 0, orients), (0, 0, L, orients)):
                key = (x + dx, a + da, b + db)
                if w and key[0] <= r and key[1] <= k and key[2] <= k:
                    new[key] = new.get(key, 0) + v * w
        poly = new
    return sum(v for (x, a, b), v in poly.items() if x == r)


def count(n, k):
    """(positions, positions up to symmetry) of Siam(n,k)."""
    r = n - 2
    fix = [fixed_boards(*symmetry(m, n), n, r, k) for m in MATRICES]
    assert sum(fix) % 8 == 0
    total = comb(n * n, r) * sum(comb(n * n - r, a) * comb(n * n - r - a, b) * 4 ** (a + b)
                                 for a in range(k + 1) for b in range(k + 1))
    assert total == fix[0]
    return total, sum(fix) // 8


# Table 1 of the paper: (n, k) -> (positions, up to symmetry); None where the paper gives a rounded value
PAPER = {(3, 1): (8649, 1095), (3, 2): (1177929, 147613), (3, 3): (33498441, 4189045),
         (3, 4): (193810761, 24232753), (3, 5): (322834761, 40365073),
         (4, 1): (363000, 45381), (4, 2): (201989880, 25252257), (4, 3): ("3.5e10", 4361802657),
         (4, 4): ("2.2e12", "2.8e11"), (5, 1): (17408700, 2176959), (5, 2): ("2.7e10", 3404697751),
         (5, 3): ("1.5e13", "1.9e12"), (5, 4): ("3.9e15", "4.8e14"), (5, 5): ("4.8e17", "6.0e16")}


def agrees(exact, printed):
    if isinstance(printed, int):
        return exact == printed
    mant, exp = printed.split("e")
    return f"{exact / 10 ** int(exp):.1f}" == mant


def main():
    check = "--check" in sys.argv
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    slots = {}
    for path in glob.glob(os.path.join(root, "results", "n*k*", "log.txt")):
        job = os.path.basename(os.path.dirname(path))
        m = re.search(r"valid classes (\d+)", open(path).read())
        if m and re.fullmatch(r"n\dk\d", job):
            slots[(int(job[1]), int(job[3]))] = int(m.group(1))
    bad = 0
    print(f"{'n':>2} {'k':>2} {'positions':>22} {'up to symmetry':>20} {'2-bit table':>12}  check")
    for (n, k) in sorted(PAPER):
        total, orbits = count(n, k)
        size = orbits / 4
        unit = next(u for u, f in (("PB", 1e15), ("TB", 1e12), ("GB", 1e9), ("MB", 1e6), ("kB", 1e3), ("B", 1)) if size >= f)
        mem = f"{size / dict(PB=1e15, TB=1e12, GB=1e9, MB=1e6, kB=1e3, B=1)[unit]:.3g} {unit}"
        notes = []
        if check:
            p_tot, p_orb = PAPER[(n, k)]
            ok = agrees(total, p_tot) and agrees(orbits, p_orb)
            notes.append("paper ok" if ok else f"PAPER DIFFERS ({p_tot}, {p_orb})")
            if (n, k) in slots:
                ok2 = slots[(n, k)] == orbits
                notes.append("solver valid slots ok" if ok2 else f"SOLVER DIFFERS ({slots[(n, k)]})")
                ok = ok and ok2
            bad += not ok
        print(f"{n:>2} {k:>2} {total:>22,} {orbits:>20,} {mem:>12}  {', '.join(notes)}")
    if check:
        print("all counts agree" if not bad else f"{bad} disagreement(s)")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
