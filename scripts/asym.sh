#!/usr/bin/env bash
# asym.sh -- asymmetric rule ablations (src/siam_asym.c) and enlarged safety games (src/siam_inv.c) on Siam(5,2).
#
# Usage: scripts/asym.sh check           step 0: everything below must pass before any experiment (~30 min on 8 threads)
#          - Siam(3,1), (3,2), (4,1), (5,1) with no restriction: both halves of the asymmetric table equal the
#            reference table of siam_solver.c (sha256 of results/sha256.txt);
#          - every restriction (M1 M2a M2b M4a M4b) on the same variants: solve, consistency pass with 0 errors, and,
#            for Siam(3,1), (3,2), (4,1), every value and depth equal to the pure-Python analysis (asym_check.py);
#          - the restrictions select the same moves in C and Python (check_filters.py: 5 000 positions of Siam(5,2)
#            and 2 000 of Siam(5,5) per restriction);
#          - D keeps an allowed move in every position of Siam(5,2), under every restriction (nomove).
#        scripts/asym.sh safety           safety games of Siam(5,2): rocks kept within F0 (central 3x3 square, 84 layouts),
#                                         F1 (at most one rock on the border, 660 layouts), F2 (at most two, 1 740 layouts)
#        scripts/asym.sh run MASK         Siam(5,2) with D restricted by MASK (none, M1, M2a, M2b, M4a, M4b): 15.1 GB,
#                                         about 3 h on 28 threads; rerun the same command to resume after an interruption
# Environment: THREADS (default: all CPUs), OUT_ROOT (default: out/), MACHINE (label in the reports, default: local).
# Output in $OUT_ROOT/asym/: check/, safety/, n5k2_MASK/ (table.bin, log.txt, verify.txt, init.txt, RESULT.txt).
set -uo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"; A="${OUT_ROOT:-$ROOT/out}/asym"
THREADS="${THREADS:-$(nproc)}"; export OMP_NUM_THREADS="$THREADS"
MASKS="M1 M2a M2b M4a M4b"
cc() { gcc -O3 -march=native -fopenmp "$@" || gcc -O3 -fopenmp "$@"; }
flags() { [[ "$1" =~ ^n([3-9])k([1-9])$ ]] && echo "-DN=${BASH_REMATCH[1]} -DNROCKS=$((BASH_REMATCH[1] - 2)) -DK=${BASH_REMATCH[2]}"; }
ref() { awk -v j="$1" '$2 == j {print $1}' "$ROOT/results/sha256.txt"; }
half_sha() {   # half_sha TABLE BINARY 0|1: sha256 of one role's half of an asymmetric table
  local bytes=$(( $("$2" none count | awk '{print $NF}') * 2 ))
  if [ "$3" = 0 ]; then head -c "$bytes" "$1" | sha256sum | cut -c1-64; else tail -c "$bytes" "$1" | sha256sum | cut -c1-64; fi
}
FAIL=0; ok() { echo "ok    $*"; }; ko() { echo "FAIL  $*"; FAIL=1; }

case "${1:-}" in
check)
  B="$A/check"; mkdir -p "$B"; cd "$B" || exit 1
  echo "step 0 on ${MACHINE:-local}, $THREADS threads, $(date '+%F %T')"
  for v in n3k1 n3k2 n4k1 n5k1; do
    cc $(flags $v) "$ROOT/src/siam_solver.c" -o "sym_$v" && cc $(flags $v) "$ROOT/src/siam_asym.c" -o "asym_$v" || { ko "build $v"; continue; }
    ./"sym_$v" solve "sym_$v.bin" > "sym_$v.log" 2>&1
    s=$(sha256sum "sym_$v.bin" | cut -c1-64); [ "$s" = "$(ref $v)" ] && ok "$v symmetric table = reference" || ko "$v symmetric table $s"
    for m in none $MASKS; do
      t="asym_${v}_$m.bin"
      ./"asym_$v" "$m" solve "$t" > "asym_${v}_$m.log" 2>&1 || { ko "$v $m solve (exit $?)"; continue; }
      e=$(./"asym_$v" "$m" verify "$t" | tee "asym_${v}_$m.verify" | awk '/^verify: errors/ {print $3}')
      [ "$e" = 0 ] && ok "$v $m consistency pass: 0 errors" || ko "$v $m consistency pass: errors ${e:-?}"
      if [ "$m" = none ]; then
        for r in 0 1; do h=$(half_sha "$t" "./asym_$v" $r); [ "$h" = "$s" ] && ok "$v none: half $r = symmetric table" || ko "$v none: half $r differs"; done
      fi
      if [ "$v" != n5k1 ]; then
        out=$(python3 -I "$ROOT/python/asym_check.py" "./asym_$v" "$t" "${v:1:1}" "${v:3:1}" "$m"); rc=$?
        echo "      $out"; [ $rc = 0 ] && ok "$v $m equal to the Python analysis" || ko "$v $m differs from the Python analysis"
      fi
    done
  done
  for v in n5k2 n5k5; do cc $(flags $v) "$ROOT/src/siam_asym.c" -o "asym_$v" || ko "build $v"; done
  for m in $MASKS; do
    for spec in "n5k2 2 5000" "n5k5 5 2000"; do set -- $spec
      out=$(python3 -I "$ROOT/python/check_filters.py" "./asym_$1" 5 "$2" "$3" "$m" 7); rc=$?
      echo "      $out"; [ $rc = 0 ] && ok "$1 $m filters identical in C and Python" || ko "$1 $m filters differ"
    done
  done
  for m in $MASKS; do
    out=$(./asym_n5k2 "$m" nomove); rc=$?; echo "      $out"
    [ $rc = 0 ] && ok "n5k2 $m: D always has an allowed move" || ko "n5k2 $m: positions without an allowed move"
  done
  [ $FAIL = 0 ] && echo "STEP 0: ALL CHECKS PASSED" || echo "STEP 0: SOME CHECKS FAILED"
  exit $FAIL ;;
safety)
  B="$A/safety"; mkdir -p "$B"; cd "$B" || exit 1
  cc -DK=2 "$ROOT/src/siam_inv.c" -o siam_inv_k2 || exit 1
  fam() { python3 -I - "$1" <<'EOF'
import itertools, sys
lim = int(sys.argv[1]); n = 5
border = lambda s: s % n in (0, n - 1) or s // n in (0, n - 1)
name = lambda s: "abcde"[s % n] + str(s // n + 1)
print(";".join("".join(map(name, L)) for L in itertools.combinations(range(n * n), 3) if sum(map(border, L)) <= lim))
EOF
  }
  for f in 0 1 2; do
    F=$(fam $f); echo "family F$f: $(echo "$F" | tr ';' '\n' | wc -l) layouts, $(date '+%F %T')"
    ./siam_inv_k2 "$F" "F$f" > "F$f.log" 2>&1; rc=$?
    grep -E "orbit|RESULT" "F$f.log" | sed "s/family=[^ ]* /family=F$f /"
    [ $rc = 0 ] || { echo "F$f: siam_inv failed (exit $rc), see F$f.log"; FAIL=1; }
  done
  exit $FAIL ;;
run)
  M="${2:-}"; [[ " none $MASKS " == *" $M "* ]] || { sed -n '2,20p' "$0"; exit 1; }
  O="$A/n5k2_$M"; mkdir -p "$O"; cd "$O" || exit 1
  LOG=log.txt; X=./siam_asym_n5k2
  [ -x "$X" ] || cc $(flags n5k2) "$ROOT/src/siam_asym.c" -o "$X" || exit 1
  echo "[$(date '+%F %T')] run $M on ${MACHINE:-local}, $THREADS threads" >> $LOG
  if [ -f table.bin ]; then "$X" "$M" solve table.bin resume >> $LOG 2>&1; else "$X" "$M" solve table.bin >> $LOG 2>&1; fi
  rc=$?; [ $rc = 0 ] || { echo "[$(date '+%F %T')] solve stopped (exit $rc); rerun to resume" >> $LOG; exit 1; }
  "$X" "$M" verify table.bin > verify.txt
  "$X" "$M" init table.bin > init.txt
  { echo "Siam(5,2), defender restricted by $M, attacker under the full rules; machine ${MACHINE:-local}, $THREADS threads"
    grep -E "^mask|solve time" $LOG | tail -n 2
    grep -E "^verify" verify.txt
    grep -E "^role" init.txt
    if [ "$M" = none ]; then
      s=$(ref n5k2); for r in 0 1; do h=$(half_sha table.bin "$X" $r); [ "$h" = "$s" ] && echo "half $r = reference table of Siam(5,2)" || echo "half $r DIFFERS from the reference table"; done
    fi
    echo "sha256 $(sha256sum table.bin | cut -c1-64)"; } > RESULT.txt
  cat RESULT.txt ;;
*) sed -n '2,20p' "$0"; exit 1 ;;
esac
