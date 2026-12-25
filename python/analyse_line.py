"""
analyse_line.py -- along an optimal line printed by `siam_solver pv`, show for every ply the value of
the position, the move played, how many moves the side to move had, how many of them were optimal,
and how all its moves are distributed over the values (e.g. W21x1 Dx5 L18x26).

Usage: python3 analyse_line.py SOLVER TABLE PV_FILE [INITIAL_BOARD]
  SOLVER        the solver binary built for the same variant (out/JOB/siam_v16 written by solve.sh)
  TABLE         its table (out/JOB/table.bin)
  PV_FILE       output of `SOLVER pv TABLE INITIAL_BOARD PLIES` (e.g. out/JOB/optimal_line.txt)
  INITIAL_BOARD the starting board of the line (default: Siam(3,k), '....#....')

Example (Siam(3,4)): python3 analyse_line.py out/n3k4/siam_v16 out/n3k4/table.bin out/n3k4/optimal_line.txt
Output used in results/n3k4/analysis/.
"""
import re
import subprocess
import sys


def query(solver, table, board):
    """Value of BOARD (side to move in uppercase) and list of (move, value of the move)."""
    out = subprocess.run([solver, "query", table, board], capture_output=True, text=True).stdout.splitlines()
    value = out[0].split("value ")[1].strip()
    moves = []
    for line in out[1:]:
        parts = line.split()
        if len(parts) >= 2:
            moves.append((" ".join(parts[:-1]), parts[-1]))
    return value, moves


def goodness(v):
    """How good a value is for the side to move: fast wins first, slow losses last."""
    if v == "D":
        return 0
    d = int(v[1:])
    return 1000 - d if v[0] == "W" else -1000 + d


def main():
    if len(sys.argv) < 4:
        print(__doc__)
        return 1
    solver, table, pv_file = sys.argv[1:4]
    board = sys.argv[4] if len(sys.argv) > 4 else "....#...."
    side = 0
    for line in open(pv_file).read().splitlines():
        m = re.match(r"\s*(\d+)\s+(\w+)\s+(\S+)\s+(.+?)\s{2,}(\S+|\(.*)$", line)
        if not m:
            continue
        ply, who, _, move, after = m.groups()
        b = board if side == 0 else board.swapcase()      # the solver shows the side to move in uppercase
        value, moves = query(solver, table, b)
        best = max(goodness(v) for _, v in moves)
        optimal = [mv for mv, v in moves if goodness(v) == best]
        counts = {}
        for _, v in moves:
            counts[v] = counts.get(v, 0) + 1
        dist = " ".join(f"{v}x{counts[v]}" for v in sorted(counts, key=goodness, reverse=True))
        print(f"{ply:>3} {who:9} {value:5} played {move:18} n={len(moves):2} best={len(optimal):2} [{dist}]")
        if len(optimal) <= 4:
            print("      best moves:", "; ".join(optimal))
        if after.startswith("("):
            break
        board = after.strip()
        side ^= 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
