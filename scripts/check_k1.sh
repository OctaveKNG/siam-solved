#!/usr/bin/env bash
# Section 5 of the paper. All commands are relative to the repository root.
# Fail on the first discrepancy. No binary tables or external modules are needed.
set -euo pipefail
cd "$(dirname "$0")/.."
run() { echo "\$ $*"; "$@"; echo; }
run python3 -I - <<'PY'
import os, sys
sys.path.insert(0, os.path.abspath("python"))
import siam_lab as L
for n, expected in ((5, 183), (7, 355), (9, 591)):
    r = (L.check(L.freeze_strategy, False, "freeze", symmetric=False)
         if n == 5 else L.check_freeze_odd_n(n))
    print(f"Theorem 1, n = {n}:", r[:2])
    if r[:2] != (True, expected):
        sys.exit("Strategy G failed")
for file, inv, count in (("certificate_first_player_k1_3layouts.json", "layouts3", 689),
                         ("certificate_first_player_k1.json", "layouts5", 1048)):
    policy = L.certificate_strategy(os.path.join("certificates", file))
    r = L.check(policy, True, inv, symmetric=False)
    print(f"Alternative layout certificate {file} ({inv}):", r[:2])
    if r[:2] != (True, count):
        sys.exit("Layout certificate failed")
PY
run python3 -I python/check_families.py --check results/checks/families_k1.tsv
run python3 -I python/searches_k1.py
run python3 -I python/verify_theorem2.py
run python3 -I python/verify_general_k1.py
echo "ALL SECTION 5 CHECKS PASSED"
