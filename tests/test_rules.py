"""
test_rules.py -- the delicate rules of Siam, checked on both implementations: the C solver (through its
`dump` command) and python/siam_rules.py. Each case gives a 5x5 position with the Elephants (uppercase)
to move, and the result that a given move must, or must not, produce.

Usage: python3 -I tests/test_rules.py [SOLVER]
  SOLVER  a solver binary for the 5x5 board (default: built here with gcc from src/siam_solver.c, K = 5)
Exit code 0 if every case passes in both implementations.
"""
import os
import subprocess
import sys
import tempfile
from collections import Counter

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "python"))
import siam_rules as R  # noqa: E402

N, K = 5, 5


def board(pieces):
    """pieces: {'c2': 'N', 'c3': '#', ...} -> 25-character board string (row 1 first, column a first)."""
    cells = ["."] * (N * N)
    for sq, ch in pieces.items():
        cells[(int(sq[1]) - 1) * N + (ord(sq[0]) - ord("a"))] = ch
    return "".join(cells)


def python_successors(b, player=0):
    geo = R.Geometry(N)
    out = Counter()
    for _, (kind, x) in R.moves(R.from_str(b), player, K, geo):
        out[f"END {x}" if kind == "end" else R.to_str(x)] += 1
    return out


def c_successors(solver, b, player=0):
    lines = subprocess.run([solver, "dump", b, str(player)], capture_output=True, text=True, check=True).stdout.split()
    out = Counter()
    i = 0
    while i < len(lines):                      # "END w" takes two tokens, a board one
        if lines[i] == "END":
            out[f"END {lines[i + 1]}"] += 1; i += 2
        else:
            out[lines[i]] += 1; i += 1
    return out


R3 = {"b3": "#", "c3": "#", "d3": "#"}      # the initial rocks

CASES = [
    # (description, position, result, must the result be among the successors?)
    ("Fig. 1b: an elephant on c2 facing N pushes the rock c3 to c4 (one rock, force 1)",
     board({**R3, "c2": "N"}), board({"b3": "#", "c3": "N", "d3": "#", "c4": "#"}), True),
    ("Fig. 1c: a rhinoceros on c4 facing S cancels it (force 1-1 = 0)",
     board({**R3, "c2": "N", "c4": "s"}), board({"b3": "#", "c3": "N", "d3": "#", "c4": "#", "c5": "s"}), False),
    ("two rocks need force 2: one elephant alone cannot push c3 and d3",
     board({"c3": "#", "d3": "#", "a1": "#", "b3": "E"}), board({"c3": "E", "d3": "#", "e3": "#", "a1": "#"}), False),
    ("two rocks, force 2: two elephants facing E push them",
     board({"c3": "#", "d3": "#", "a1": "#", "a3": "E", "b3": "E"}),
     board({"b3": "E", "c3": "E", "d3": "#", "e3": "#", "a1": "#"}), True),
    ("an animal facing sideways counts 0: elephant facing N in the line, force 1 < 2 rocks",
     board({"c3": "#", "d3": "#", "a1": "#", "a3": "E", "b3": "N"}),
     board({"b3": "E", "c3": "N", "d3": "#", "e3": "#", "a1": "#"}), False),
    ("an animal pushed off the board leaves it: the elephant on c4 pushes the rhinoceros on c5 (facing sideways) off",
     board({**R3, "c4": "N", "c5": "e"}), board({**R3, "c5": "N"}), True),
    ("the winner need not be the pusher: the rhinoceros facing E is the closest to the rock that falls",
     board({"a3": "E", "b3": "e", "c3": "#", "d3": "N", "e3": "#", "b5": "#"}), "END 1", True),
    ("... and the pusher wins when its own animal is the closest one facing the push",
     board({"a3": "E", "b3": "E", "c3": "#", "d3": "n", "e3": "#", "b5": "#"}), "END 0", True),
    ("an animal facing the pusher cancels a facing animal of the pusher's side (force 1+1-1 = 1 < 2 rocks)",
     board({"a3": "E", "b3": "E", "c3": "#", "d3": "#", "e3": "w", "b5": "#"}),
     board({"b3": "E", "c3": "E", "d3": "#", "e3": "#", "b5": "#"}), False),
    ("corner entry by pushing, from below: enter a1 facing N pushes the rock a1 to a2",
     board({"a1": "#", "c3": "#", "d3": "#"}), board({"a1": "N", "a2": "#", "c3": "#", "d3": "#"}), True),
    ("corner entry by pushing, from the left: enter a1 facing E pushes the rock a1 to b1",
     board({"a1": "#", "c3": "#", "d3": "#"}), board({"a1": "E", "b1": "#", "c3": "#", "d3": "#"}), True),
    ("an entry pushes only inward: no entry on b1 facing W",
     board({"b1": "#", "c3": "#", "d3": "#"}), board({"a1": "#", "b1": "W", "c3": "#", "d3": "#"}), False),
    ("no entry by pushing on an inner square (c2 is not on the border)",
     board({"c2": "#", "c3": "#", "d3": "#", "c1": "."}), board({"c2": "N", "c3": "#", "d3": "#", "c4": "#"}), False),
    ("a rotation must change the orientation: no move leaves the board unchanged",
     board({**R3, "c2": "N", "a1": "E"}), board({**R3, "c2": "N", "a1": "E"}), False),
    ("an exit is allowed from a border square (a1)",
     board({**R3, "c2": "N", "a1": "E"}), board({**R3, "c2": "N"}), True),
    ("no exit from an inner square",
     board({**R3, "c2": "N", "a1": "E"}), board({**R3, "a1": "E"}), False),
]


def main():
    solver = sys.argv[1] if len(sys.argv) > 1 else None
    if solver is None:
        solver = os.path.join(tempfile.mkdtemp(), "siam_test")
        subprocess.run(["gcc", "-O2", "-DN=5", "-DNROCKS=3", f"-DK={K}", os.path.join(ROOT, "src", "siam_solver.c"),
                        "-o", solver], check=True)
    failures = 0
    for desc, pos, result, present in CASES:
        py, c = python_successors(pos), c_successors(solver, pos)
        ok_py, ok_c = (result in py) == present, (result in c) == present
        same = py == c
        status = "ok" if ok_py and ok_c and same else "FAIL"
        failures += status != "ok"
        print(f"{status:4}  {desc}")
        if status != "ok":
            print(f"      python {'ok' if ok_py else 'wrong'}, C {'ok' if ok_c else 'wrong'}, same successors: {same}")
    print(f"{len(CASES) - failures}/{len(CASES)} cases pass in both implementations, with identical successor sets")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
