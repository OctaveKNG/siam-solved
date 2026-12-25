"""
crosscheck.py -- independent check of a solved Siam table on a sample of positions.

Reads lines "BOARD VALUE" (output of `siam_solver sample TABLE COUNT SEED`), and checks each value with
the bounded AND/OR search of siam_rules.py (Python reference implementation, written independently
of the C solver):
  W d (d <= MAXD): the side to move wins within d plies, and not within d-2;
  L d (d <= MAXD): the side to move loses within d plies, and not within d-2;
  D            : no forced win and no forced loss within HORIZON plies.
Positions with a longer distance are skipped (counted). Prints one summary line.

Usage: python3 crosscheck.py SAMPLE_FILE N K [MAXD] [HORIZON]
"""
import os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))   # siam_rules.py sits next to this file
import siam_rules as R

def main():
    path, n, k = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
    maxd = int(sys.argv[4]) if len(sys.argv) > 4 else 5
    horizon = int(sys.argv[5]) if len(sys.argv) > 5 else 3
    geo = R.Geometry(n)
    ok = bad = skipped = 0
    t0 = time.time()
    for line in open(path):
        parts = line.split()
        if len(parts) != 2:
            continue
        board, value = R.from_str(parts[0]), parts[1]
        memo = {}
        if value == "D":
            good = (not R.win_within(board, horizon, k, geo, memo)
                    and not R.loss_within(board, horizon, k, geo, memo))
        else:
            d = int(value[1:])
            if d > maxd:
                skipped += 1
                continue
            within = R.win_within if value[0] == "W" else R.loss_within
            good = within(board, d, k, geo, memo) and not within(board, d - 2, k, geo, memo)
        if good:
            ok += 1
        else:
            bad += 1
            print("MISMATCH", parts[0], value, flush=True)
    print(f"crosscheck: {ok} agree, {bad} disagree, {skipped} skipped (distance > {maxd}); "
          f"draws checked to {horizon} plies; {time.time() - t0:.0f} s")
    return 1 if bad else 0

if __name__ == "__main__":
    sys.exit(main())
