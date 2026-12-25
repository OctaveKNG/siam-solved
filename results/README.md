# Results

The [paper](../paper/siam.pdf) uses ten full-rules jobs, symmetric rule ablations and [one-sided restrictions](n5k2/asym/README.md). Each symmetric job has a folder named as in [solve.sh](../scripts/solve.sh). The ten full-rules folders also contain reachability reports. See [the main README](../README.md) for reproduction commands.

## Files in each folder

| File | Content |
|---|---|
| `RESULT.txt` | summary: value of the initial position, verification, cross-check, every solve pass, value of every first move, table sha256 |
| `log.txt` / `solve.log` | full log of the run |
| `verify.txt` | consistency pass: counts of won / lost / drawn positions, and `errors 0` |
| `initial_moves.txt` | value of every first move (`Wd`, `Ld`, `D`) |
| `optimal_line.txt` | a principal variation from the start. Drawn lines are truncated at the requested ply limit. |
| `sample.txt` | 300 samples. Full-rules checks skip decisive depths above 7 and test draws to depth 5. Symmetric ablations skip the Python search. |
| `reach.txt` | `scripts/extras.sh reach JOB`: number of reachable positions, farthest distance from the start, statistics restricted to them |

[sha256.txt](sha256.txt) lists the 15 symmetric reference tables, each with two bytes per slot. The [asymmetric checksums](n5k2/asym/README.md#machines-and-checksums) are separate. See also the [rule checks](checks/check_all.txt) and [Section 5 checks](checks/check_k1.txt).

## Section 5 · All 64 families in Proposition 2

[checks/families_k1.tsv](checks/families_k1.tsv) records one row per subset of {b2,b4,d2,d4,c2,c4}. The bits of `mask`, from least to most significant, select those squares in that order. The `layouts` column counts the initial wall plus one shifted layout per selected square. With the first player defending, `held` means indefinite confinement and `exit` means the second player can force the layout out of the family. The dash in `exit_plies` denotes indefinite confinement. A `yes` in `minimal` marks a held set with no proper held subset.

The table contains 34 held families, 30 exits in exactly 8 plies and six inclusion-minimal held sets. To regenerate it, run `python3 -I python/check_families.py --tsv` from the repository root. To compare it with a fresh computation, run `python3 -I python/check_families.py --check results/checks/families_k1.tsv`.

## Origin of the runs

The main symmetric runs took place on 19 December 2026, on five machines of the same model, named M1 to M5 here (Intel Core i7-14700K, 28 threads, 62 GiB). Every table has two bytes per slot.

| Folder | Machine | Notes |
|---|---|---|
| `n3k1`–`n3k5`, `n3k3-noep`–`n3k5-noep`, `n4k1`, `n4k2`, `n5k1`, `n5k1-simple` | M1 | symmetric jobs on M1. Reachability is reported for the full-rules jobs only. |
| `n3k4/replication_M3`, `n3k5/replication_M3` | M3 | second run of Siam(3,4) and Siam(3,5), 8 threads. The archived table checksums agree with the M1 runs. |
| `n5k2` | M2 | Siam(5,2), 127 passes; `reach.txt` computed on M3 |
| `n5k2/replication_M3` | M3 | second, independent run: identical table |
| `n5k2/analysis` | — | `depth.dat`: positions by depth, as in Fig. 4b of the paper; `wins.coords` and `losses.coords`: the same data as pgfplots coordinates; `pv_after_a1N.txt`: optimal line after entering a1 facing north; `witness_non_simple_push.txt`: a line after a1 N where the only winning move is a non-simple push (`python/find_witness.py`) |
| `n5k2-simple` | M4 | ablation: simple pushes only |
| `n5k2-safety` | M2 | supplementary safety games, not in the paper: `scripts/extras.sh safety_check` and `safety_simple` |
| `n5k2/asym` | M1–M5 | asymmetric ablations (defender restricted, attacker free) and supplementary safety games (not in the paper) with one or two rocks on the border, 20 December 2026; see its README |
| `n4k3` | M5 | Siam(4,3), 82 passes, with `reach.txt` |
| `n3k4/analysis` | — | `python/analyse_line.py` on the winning line of Siam(3,4), followed by two queries and a three-ply refutation |
| `machines` | — | processor, memory and compiler reports for M2 through M5 |
| `machine-tests` | — | `n5k1` on M1–M5, with a second M1 run. The `n5k1-simple` tests in this folder cover M2–M5. |

## Notes on the first runs

The runs on M2, M3, M4 and M5 used earlier copies of the scripts (`run_night.sh`, `run_extras.sh`).
- In those copies, the jobs `test`, `k2`, `testsimple` and `k2simple` correspond to `n5k1`, `n5k2`, `n5k1-simple` and `n5k2-simple` here.
- Their solver lacked the `-DNO_ENTER_PUSH` option. The public release also changed comments and the random generator used by `selftest` on crowded boards.

The archived full-rules replications agree for Siam(3,4), Siam(3,5) and Siam(5,2). The installation tests also agree across machines for Siam(5,1). A clean rerun of an individual job can be compared with the reference checksum for that job.
