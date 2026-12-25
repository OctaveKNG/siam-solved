#!/usr/bin/env bash
# check_all.sh -- the checks of the rules and of the small tables, in a few minutes on one machine.
#   1. tests/test_rules.py          delicate rules, on the C and the Python implementations
#   2. python/check_moves.py        same moves in C and Python on 5 500 random positions of Siam(5,k), k = 1, 2, 5
#                                   (and 1 000 more each on Siam(3,5) and Siam(4,3))
#   3. python/count_positions.py    Burnside counts of Table 1, against the paper and the solver's valid slots
#   4. python/exact_check.py        exhaustive Python retrograde analysis of Siam(3,1), Siam(3,2), Siam(4,1),
#                                   compared with the C tables position by position (solves them first if needed)
# Usage: scripts/check_all.sh   (environment: OUT_ROOT, as in solve.sh). Exit code 1 if any check fails.
set -uo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"; OUT="${OUT_ROOT:-$ROOT/out}"; B="$OUT/checks"; mkdir -p "$B"
fail=0
run() { echo "\$ $*"; "$@" || { echo "FAILED: $*"; fail=1; }; echo; }
build() { gcc -O2 -fopenmp -DN=$1 -DNROCKS=$(($1 - 2)) -DK=$2 "$ROOT/src/siam_solver.c" -o "$B/siam_n$1k$2"; }
for nk in "5 5" "5 1" "5 2" "3 5" "4 3"; do build $nk || exit 1; done
run python3 -I "$ROOT/tests/test_rules.py" "$B/siam_n5k5"
run python3 -I "$ROOT/python/check_moves.py" "$B/siam_n5k1" 5 1 1500 1
run python3 -I "$ROOT/python/check_moves.py" "$B/siam_n5k2" 5 2 2000 2
run python3 -I "$ROOT/python/check_moves.py" "$B/siam_n5k5" 5 5 2000 5
run python3 -I "$ROOT/python/check_moves.py" "$B/siam_n3k5" 3 5 1000 35
run python3 -I "$ROOT/python/check_moves.py" "$B/siam_n4k3" 4 3 1000 43
run python3 -I "$ROOT/python/count_positions.py" --check
for job in n3k1 n3k2 n4k1; do
  [ -f "$OUT/$job/solved.ok" ] || "$ROOT/scripts/solve.sh" "$job" > /dev/null || { echo "FAILED: solve.sh $job"; fail=1; continue; }
  run python3 -I "$ROOT/python/exact_check.py" "$OUT/$job/siam_v16" "$OUT/$job/table.bin" "${job:1:1}" "${job:3:1}"
done
[ "$fail" -eq 0 ] && echo "ALL CHECKS PASSED" || echo "SOME CHECKS FAILED"
exit $fail
