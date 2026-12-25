#!/usr/bin/env bash
# solve.sh -- solve one variant of Siam on this machine, check it, and write a report.
#
# Usage:   scripts/solve.sh JOB [STOP_AT]
#   JOB      nNkK[-simple|-noep]   Siam(N,K): N x N board, N-2 rocks, K animals per side, e.g.
#              n5k1         a few seconds (also the installation test: compared with the reference table)
#              n3k4, n3k5   a few minutes
#              n5k2         ~3.8e9 slots, 7.6 GB, ~80 min on 28 threads
#              n4k3         ~6.1e9 slots, 12.2 GB, ~85 min on 28 threads
#            -simple   rule ablation: simple pushes only (at most one rock, no animal facing the pusher), both players
#            -noep     rule ablation: no entry onto an occupied border square, both players
#   STOP_AT  optional local time HH:MM at which to stop cleanly. The table is saved after every
#            pass; running the same command again resumes after the last finished pass.
# Environment: THREADS (default: all logical CPUs); OUT_ROOT (default: out/ in the repository;
#              use a local disk such as /tmp/$USER for the large tables); MAX_SECONDS (for tests);
#              MACHINE (label written in the reports instead of the host name, default: local).
#
# Output in $OUT_ROOT/JOB/: table.bin, log.txt, verify.txt, initial_moves.txt, optimal_line.txt,
# sample.txt and RESULT.txt (the summary). The table checksum is compared with results/sha256.txt.
# Exit codes: 0 solved and checked, 3 stopped before the end (rerun to resume), 1 error (see the log).
set -uo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
JOB="${1:-}"; STOP_AT="${2:-}"
usage() { sed -n '2,20p' "$0" | sed 's/^# \{0,1\}//'; exit 1; }
[[ "$JOB" =~ ^n([3-9])k([1-9])(-simple|-noep)?$ ]] || usage
NN=${BASH_REMATCH[1]}; KK=${BASH_REMATCH[2]}; VARIANT=${BASH_REMATCH[3]#-}
NR=$((NN - 2))
INIT=""; for ((s = 0; s < NN * NN; s++)); do   # rocks on the inner squares of row floor(n/2)+1
  x=$((s % NN)); y=$((s / NN))
  if [ "$y" -eq $((NN / 2)) ] && [ "$x" -ge 1 ] && [ "$x" -le $((NN - 2)) ]; then INIT+="#"; else INIT+="."; fi
done

OUT="${OUT_ROOT:-$ROOT/out}/$JOB"; mkdir -p "$OUT"
LOG="$OUT/log.txt"; RES="$OUT/RESULT.txt"; TABLE="$OUT/table.bin"
log() { echo "[$(date '+%F %T')] $*" | tee -a "$LOG"; }
die() { log "ERROR: $*"; { echo "STATUS: ERROR"; echo "$*"; } > "$RES"; exit 1; }
THREADS="${THREADS:-$(nproc)}"; export OMP_NUM_THREADS="$THREADS"

# ---------------------------------------------------------------- time budget
DEADLINE=""
if [ -n "$STOP_AT" ]; then
  t=$(date -d "$STOP_AT" +%s) || die "cannot read STOP_AT=$STOP_AT (expected HH:MM)"
  [ "$t" -le "$(date +%s)" ] && t=$((t + 86400))
  DEADLINE=$t
fi
if [ -n "${MAX_SECONDS:-}" ]; then
  t=$(( $(date +%s) + MAX_SECONDS ))
  if [ -z "$DEADLINE" ] || [ "$t" -lt "$DEADLINE" ]; then DEADLINE=$t; fi
fi
remaining() { if [ -z "$DEADLINE" ]; then echo 0; else echo $(( DEADLINE - $(date +%s) )); fi; }
run_limited() {   # run a command, killed at the deadline; returns 124 if it was stopped
  if [ -z "$DEADLINE" ]; then "$@"; return $?; fi
  local r; r=$(remaining); [ "$r" -le 30 ] && return 124
  timeout --signal=TERM "$r" "$@"; return $?
}

log "=== job $JOB: N=$NN rocks=$NR animals per side=$KK variant=${VARIANT:-full rules}; threads $THREADS; stop at ${STOP_AT:-none}"
log "machine: ${MACHINE:-local}, $(nproc) logical CPUs, $(awk '/MemTotal/ {printf "%.1f GB RAM", $2/1048576}' /proc/meminfo)"
command -v gcc >/dev/null || die "gcc not found"

# ---------------------------------------------------------------- build and size
BIN8="$OUT/siam_v8"; BIN16="$OUT/siam_v16"
FLAGS="-O3 -fopenmp -DN=$NN -DNROCKS=$NR -DK=$KK"
case "$VARIANT" in simple) FLAGS="$FLAGS -DSIMPLE_PUSH" ;; noep) FLAGS="$FLAGS -DNO_ENTER_PUSH" ;; esac
for B in "$BIN8" "$BIN16"; do
  EXTRA=""; [ "$B" = "$BIN8" ] && EXTRA="-DVAL8"
  if ! gcc $FLAGS -march=native $EXTRA "$ROOT/src/siam_solver.c" -o "$B" 2>>"$LOG"; then
    gcc $FLAGS $EXTRA "$ROOT/src/siam_solver.c" -o "$B" 2>>"$LOG" || die "compilation failed (is OpenMP available? see $LOG)"
  fi
done
SLOTS=$("$BIN8" count | sed -n 's/.*slots=\([0-9]*\).*/\1/p')
[ -n "$SLOTS" ] || die "cannot read the number of slots"
MEM_KB=$(awk '/MemAvailable/ {print $2}' /proc/meminfo)
NEED16_KB=$(( SLOTS * 2 / 1024 * 115 / 100 + 1048576 ))
NEED8_KB=$(( SLOTS / 1024 * 115 / 100 + 1048576 ))
if [ -f "$TABLE" ]; then                      # keep the format of an existing table
  SIZE=$(stat -c %s "$TABLE")
  if [ "$SIZE" -eq $(( SLOTS * 2 )) ]; then BYTES=2; elif [ "$SIZE" -eq "$SLOTS" ]; then BYTES=1; else die "$TABLE has an unexpected size; delete $OUT to start again"; fi
elif [ "$MEM_KB" -ge "$NEED16_KB" ]; then BYTES=2
elif [ "$MEM_KB" -ge "$NEED8_KB" ]; then BYTES=1
else die "not enough memory: $((MEM_KB/1048576)) GB available, $((NEED8_KB/1048576)) GB needed"
fi
BIN=$([ "$BYTES" -eq 2 ] && echo "$BIN16" || echo "$BIN8")
DISK_KB=$(df -Pk "$OUT" | awk 'NR==2 {print $4}')
NEED_DISK_KB=$(( SLOTS * BYTES / 1024 * 2 ))
[ -f "$TABLE" ] && NEED_DISK_KB=$(( SLOTS * BYTES / 1024 ))
[ "$DISK_KB" -ge "$NEED_DISK_KB" ] || die "not enough disk: $((DISK_KB/1048576)) GB free in $OUT, $((NEED_DISK_KB/1048576)) GB needed"
log "slots $SLOTS; table $(( SLOTS * BYTES / 1000000 )) MB ($BYTES byte(s) per slot); $((MEM_KB/1048576)) GB RAM available"

# ---------------------------------------------------------------- self-test and speed
ST=$("$BIN" selftest 200000 1); log "$ST"
echo "$ST" | grep -q "out-of-range 0, decode-roundtrip 0, symmetry-invariance 0" || die "self-test failed: $ST"
BENCH=$("$BIN" bench 20000 1); log "$BENCH"
US=$(echo "$BENCH" | sed -n 's/.* \([0-9.]*\) us per position.*/\1/p')
log "rough time of one full pass: $(awk -v s="$SLOTS" -v u="$US" -v t="$THREADS" 'BEGIN {printf "%.1f h", s*u/1e6/t/3600}') with $THREADS threads (a full solve takes several times that)"

# ---------------------------------------------------------------- solve (resumable)
if [ ! -f "$OUT/solved.ok" ]; then
  if [ -f "$TABLE" ]; then MODE="resume"; log "table found: resuming"; else MODE=""; log "solving from scratch"; fi
  run_limited "$BIN" solve "$TABLE" $MODE >> "$LOG" 2>&1; RC=$?
  if [ "$RC" -eq 2 ] && [ "$BYTES" -eq 1 ]; then
    log "a distance exceeds 126 plies: the one-byte table is too small"
    if [ "$MEM_KB" -ge "$NEED16_KB" ]; then
      log "restarting from scratch with two bytes per slot"; rm -f "$TABLE" "$TABLE.tmp"; BIN="$BIN16"; BYTES=2
      run_limited "$BIN" solve "$TABLE" >> "$LOG" 2>&1; RC=$?
    else die "a distance exceeds 126 plies and two bytes per slot need $((NEED16_KB/1048576)) GB of RAM"; fi
  fi
  if [ "$RC" -eq 124 ]; then
    log "stopped at the deadline; the table holds the last finished pass. Rerun the same command to resume."
    { echo "STATUS: STOPPED (rerun 'scripts/solve.sh $JOB' to resume)"; tail -n 3 "$LOG"; } > "$RES"; exit 3
  fi
  [ "$RC" -eq 0 ] || die "solver exited with code $RC (see $LOG)"
  grep -q "anomalies [1-9]" "$LOG" && die "the solver reported anomalies (see $LOG)"
  touch "$OUT/solved.ok"; log "solved"
fi

# ---------------------------------------------------------------- checks and report
run_limited "$BIN" verify "$TABLE" > "$OUT/verify.txt" 2>&1; RC=$?
[ "$RC" -eq 124 ] && { log "stopped during verification; rerun to finish"; echo "STATUS: STOPPED during verification (rerun to finish)" > "$RES"; exit 3; }
[ "$RC" -eq 0 ] || die "verify failed (code $RC)"
grep -q "errors 0" "$OUT/verify.txt" || die "verification found errors (see $OUT/verify.txt)"
"$BIN" query "$TABLE" "$INIT" > "$OUT/initial_moves.txt"
"$BIN" pv "$TABLE" "$INIT" 150 > "$OUT/optimal_line.txt" 2>&1 || true
"$BIN" sample "$TABLE" 300 2027 > "$OUT/sample.txt"
CROSS="not run (python3 missing)"
if [ -n "$VARIANT" ]; then
  CROSS="not applicable: the Python reference rules implement the full rules only"
elif command -v python3 >/dev/null; then
  CROSS=$(timeout 3600 python3 -I "$ROOT/python/crosscheck.py" "$OUT/sample.txt" "$NN" "$KK" 7 5 2>&1 | tail -n 5) || true
fi
SHA=$(sha256sum "$TABLE" | cut -c1-64)
REF=$(awk -v j="$JOB" '$2 == j {print $1}' "$ROOT/results/sha256.txt" 2>/dev/null)
if [ "$BYTES" -ne 2 ]; then CHECK="not compared (reference checksums are for 2-byte tables)"
elif [ -z "$REF" ]; then CHECK="no reference checksum for $JOB"
elif [ "$SHA" = "$REF" ]; then CHECK="MATCH: identical to the reference table"
else CHECK="DIFFERS from the reference table ($REF): report it"; fi
VALUE=$(head -n 1 "$OUT/initial_moves.txt" | sed 's/.*value //')
{
  echo "STATUS: DONE"
  echo "job $JOB: N=$NN, rocks=$NR, animals per side=$KK; machine ${MACHINE:-local}, $THREADS threads; $BYTES byte(s) per slot"
  case "$VARIANT" in
    simple) echo "VARIANT: SIMPLE PUSHES ONLY (at most one rock in the line, no animal facing the pusher), for both players" ;;
    noep)   echo "VARIANT: NO ENTRY PUSH (no entry onto an occupied border square), for both players" ;;
  esac
  echo "VALUE OF THE INITIAL POSITION: $VALUE   (D = draw, Wd = first player wins in d plies, Ld = loses)"
  echo; echo "--- verification"; head -n 2 "$OUT/verify.txt"
  echo; echo "--- independent cross-check (Python reference rules, 300 random positions)"; echo "$CROSS"
  echo; echo "--- solve passes"; grep -E "^(slots|resuming|pass|solve time)" "$LOG" | tail -n 400
  echo; echo "--- value of every first move"; cat "$OUT/initial_moves.txt"
  echo; echo "--- table sha256: $SHA"
  echo "--- reference: $CHECK"
} > "$RES"
log "done: value of the initial position $VALUE; table $CHECK; report in $JOB/RESULT.txt"
case "$CHECK" in DIFFERS*) exit 1 ;; esac
exit 0
