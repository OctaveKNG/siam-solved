"""find_witness.py -- from the position after a1 N in Siam(5,2), follow simple winning moves of the attacker
(full-rules table) and replies of the defender that do not lose in the simple-push game, until a position
where every winning move of the attacker is a non-simple push. Usage: python3 -I find_witness.py DIR
DIR holds full_v16 and full.bin (scripts/solve.sh n5k2: siam_v16, table.bin) and simple_v16 and
simple.bin (the same for n5k2-simple). Output: results/n5k2/analysis/witness_non_simple_push.txt"""
import subprocess, sys
D = sys.argv[1]
FULL = (D + "/full_v16", D + "/full.bin")
SIMP = (D + "/simple_v16", D + "/simple.bin")

def query(tb, board):
    out = subprocess.run([tb[0], "query", tb[1], board], capture_output=True, text=True).stdout.splitlines()
    val = out[0].split("value ")[1].strip()
    mv = []
    for l in out[1:]:
        p = l.split()
        if len(p) >= 2: mv.append((" ".join(p[:-1]), p[-1]))
    return val, mv

def succ(board):
    return subprocess.run([FULL[0], "dump", board, "0"], capture_output=True, text=True).stdout.splitlines()

def key(v):
    if v == "D": return 0
    d = int(v[1:]); return 1000 - d if v[0] == "W" else -1000 + d

X = "n..........###..........."        # after 1. a1 N; Rhinoceroses (attacker) to move, shown uppercase
path = ["a1 N (Elephants)"]
for step in range(40):
    vf, mf = query(FULL, X); vs, ms = query(SIMP, X)
    simple_labels = {m for m, _ in ms}; svals = dict(ms)
    print(f"\n[attacker to move] {X}  full {vf}  simple {vs}", flush=True)
    wins = [(m, v) for m, v in mf if v[0] == "W"]
    swins = sorted([(m, v) for m, v in wins if m in simple_labels], key=lambda t: -key(t[1]))
    print("  winning moves (full):", "; ".join(f"{m} {v}{'' if m in simple_labels else ' [non-simple]'}" for m, v in sorted(wins, key=lambda t: -key(t[1]))))
    if not swins:
        print("WITNESS: every winning move of the attacker is a non-simple push")
        print("  values of the attacker's simple moves in the simple game:", "; ".join(f"{m} {v}" for m, v in sorted(ms, key=lambda t: -key(t[1]))[:8]), "...")
        print("PATH:", " | ".join(path)); break
    m, v = swins[0]
    boards = succ(X); idx = [x for x, _ in mf].index(m); Y = boards[idx].swapcase()
    path.append(f"{m} {v} (Rh)")
    vfy, mfy = query(FULL, Y); vsy, msy = query(SIMP, Y)
    print(f"  attacker plays {m} ({v}, simple)  ->  defender to move {Y}  full {vfy}  simple {vsy}")
    holds = sorted([(mm, vv) for mm, vv in msy if vv[0] != "L"], key=lambda t: -key(t[1]))
    if not holds:
        print("UNEXPECTED: defender has no non-losing simple reply"); break
    fy = dict(mfy)
    print("  defender replies that hold in the simple game:", "; ".join(f"{mm} simple {vv} / full {fy[mm]}" for mm, vv in holds))
    mm, vv = holds[0]
    boards = succ(Y); idx = [x for x, _ in mfy].index(mm); X = boards[idx].swapcase()
    path.append(f"{mm} full {fy[mm]}, simple {vv} (El)")
