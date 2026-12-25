#!/usr/bin/env bash
# extras.sh -- reachability, safety games and machine description; each job writes $OUT_ROOT/extras/RESULT_<job>_<host>.txt
#
# Usage: scripts/extras.sh hw                            processor, memory, compiler of this machine (instant)
#        scripts/extras.sh reach JOB [TABLE]              positions of variant JOB (as in solve.sh, e.g. n5k2) reachable from
#                                                         the start, farthest distance, statistics of its table restricted to
#                                                         them; TABLE defaults to $OUT_ROOT/JOB/table.bin
#                                                         (n5k2: ~10 min, ~9 GB RAM; n4k3: ~15 min, ~15 GB RAM)
#        scripts/extras.sh safety_check                   safety game of the central 3x3 square, Siam(5,2): attacker wins,
#                                                         in 17 (attacker to move) or 16 plies (defender to move) (~5 min)
#        scripts/extras.sh safety_simple                  the same game, the attacker limited to simple pushes (~5 min)
# The tables are those written by scripts/solve.sh (2 bytes per slot). Environment: THREADS (default: all CPUs);
# OUT_ROOT (default: out/ in the repository); MACHINE (label written in the reports instead of the host name,
# default: local).
set -uo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"; X="${OUT_ROOT:-$ROOT/out}/extras"
JOB="${1:-}"; NAME="$JOB"; [ "$JOB" = reach ] && NAME="reach_${2:-}"; mkdir -p "$X"
HOST="${MACHINE:-local}"; RES="$X/RESULT_${NAME}_${HOST}.txt"; LOG="$X/log_${NAME}_${HOST}.txt"
THREADS="${THREADS:-$(nproc)}"; export OMP_NUM_THREADS="$THREADS"
FAMILY="b2c2d2;b2c2b3;b2c2c3;b2c2d3;b2c2b4;b2c2c4;b2c2d4;b2d2b3;b2d2c3;b2d2d3;b2d2b4;b2d2c4;b2d2d4;b2b3c3;b2b3d3;b2b3b4;b2b3c4;b2b3d4;b2c3d3;b2c3b4;b2c3c4;b2c3d4;b2d3b4;b2d3c4;b2d3d4;b2b4c4;b2b4d4;b2c4d4;c2d2b3;c2d2c3;c2d2d3;c2d2b4;c2d2c4;c2d2d4;c2b3c3;c2b3d3;c2b3b4;c2b3c4;c2b3d4;c2c3d3;c2c3b4;c2c3c4;c2c3d4;c2d3b4;c2d3c4;c2d3d4;c2b4c4;c2b4d4;c2c4d4;d2b3c3;d2b3d3;d2b3b4;d2b3c4;d2b3d4;d2c3d3;d2c3b4;d2c3c4;d2c3d4;d2d3b4;d2d3c4;d2d3d4;d2b4c4;d2b4d4;d2c4d4;b3c3d3;b3c3b4;b3c3c4;b3c3d4;b3d3b4;b3d3c4;b3d3d4;b3b4c4;b3b4d4;b3c4d4;c3d3b4;c3d3c4;c3d3d4;c3b4c4;c3b4d4;c3c4d4;d3b4c4;d3b4d4;d3c4d4;b4c4d4"   # the 84 layouts of three rocks inside the central 3x3 square
die() { { echo "STATUS: ERROR"; echo "$*"; } > "$RES"; echo "ERROR: $*" >&2; exit 1; }
cc() { gcc -O3 -march=native -fopenmp "$@" 2>>"$LOG" || gcc -O3 -fopenmp "$@" 2>>"$LOG"; }
case "$JOB" in
  hw)
    { echo "STATUS: DONE"; echo "machine $HOST"
       lscpu | grep -E "^(Model name|Socket\(s\)|Core\(s\) per socket|Thread\(s\) per core|CPU\(s\)|CPU max MHz)"
       free -g | head -n 2; gcc --version | head -n 1; } > "$RES" ;;
  reach)
    V="${2:-}"; [[ "$V" =~ ^n([3-9])k([1-9])(-simple|-noep)?$ ]] || die "usage: $0 reach JOB [TABLE], JOB as in solve.sh (e.g. n5k2)"
    NN=${BASH_REMATCH[1]}; D="-DN=$NN -DNROCKS=$((NN - 2)) -DK=${BASH_REMATCH[2]}"
    case "${BASH_REMATCH[3]}" in -simple) D="$D -DSIMPLE_PUSH" ;; -noep) D="$D -DNO_ENTER_PUSH" ;; esac
    TABLE="${3:-${OUT_ROOT:-$ROOT/out}/$V/table.bin}"; [ -f "$TABLE" ] || die "table not found: '$TABLE' (solve the variant first with scripts/solve.sh $V)"
    cc $D "$ROOT/src/siam_reach.c" -o "$X/siam_reach_$V" || die "compilation failed (see $LOG)"
    { echo "STATUS: DONE"; echo "job reach $V on $HOST, $THREADS threads; table $(basename "$(dirname "$TABLE")")/$(basename "$TABLE"), sha256 $(sha256sum "$TABLE" | cut -c1-64)"
       "$X/siam_reach_$V" "$TABLE" 5; } > "$RES.tmp" 2>>"$LOG" && mv "$RES.tmp" "$RES" || die "siam_reach failed (see $LOG)" ;;
  safety_check|safety_simple)
    D="-DK=2"; [ "$JOB" = safety_simple ] && D="$D -DATTACKER_SIMPLE"
    cc $D "$ROOT/src/siam_inv.c" -o "$X/siam_inv_$JOB" || die "compilation failed (see $LOG)"
    { echo "STATUS: DONE"; echo "job $JOB on $HOST, $THREADS threads"; "$X/siam_inv_$JOB" "$FAMILY"; } > "$RES.tmp" 2>>"$LOG" && mv "$RES.tmp" "$RES" || die "siam_inv failed (see $LOG)" ;;
  *) echo "usage: $0 hw | reach JOB [TABLE] | safety_check | safety_simple"; exit 1 ;;
esac
echo "done: $RES"
