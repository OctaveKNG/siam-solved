# Solving and Explaining Small Variants of Siam

Code, results and paper for *Solving and Explaining Small Variants of Siam* [submitted to ACG 2027]

[Paper (PDF)](paper/siam.pdf) · [LaTeX source](paper/siam.tex) · [Run reports](results/README.md) · [Rules in Python](python/siam_rules.py) · [Verification logs](results/checks/)

Eight of the ten variants we solved are draws. The first player wins **Siam(3,4) in 23 plies** and **Siam(3,5) in 11**. On the 5×5 board, both Siam(5,1) and Siam(5,2) are draws, but the reason changes. With one animal per side, either player can keep the rocks away from the border. With two, either player must be prepared to win against some opposing play to guarantee at least a draw.

We strongly solve the ten variants listed below. **Standard Siam(5,5) remains outside the scope of these computations.**

## Rules and notation

Siam is a two-player pushing game by Didier Dhorbait (Ferti, 2005). We use the [2005 French rules](https://www.jeuxavolonte.asso.fr/regles/siam.pdf) without either optional restriction on page 3. In particular, players may enter on c1 and c5 from the first turn and may voluntarily withdraw animals any number of times. We count infinite play as a draw.

In Siam(n,k), the board has n×n squares, n−2 rocks and k animals per player. The rocks initially fill the inner squares of row ⌊n/2⌋ + 1. All animals start in reserve. Elephants move first. A **ply** is one move by one player. Animals may return to reserve and re-enter, so their number on the board does not order the positions into layers. The C/OpenMP solver applies retrograde analysis to the cyclic game graph.

## Quick start

Run these commands from the repository root on Linux with Bash, GNU core utilities, GCC with OpenMP and Python 3 (standard library only). Start with a fresh output directory when changing the code or rules.

```bash
export THREADS=4
scripts/solve.sh n5k1
head -n 10 out/n5k1/RESULT.txt
tail -n 2 out/n5k1/RESULT.txt
```

For the default two-byte table, expect **D**, **2,176,959 valid classes**, **261,170 draws**, **errors 0** and **MATCH**. The first run builds both solver binaries. Set `THREADS` to suit the machine. A message such as `valid slots 0 of ...` in the preliminary `selftest` means that the optional full count was skipped. The solve and verification passes report the actual count.

```bash
scripts/check_all.sh             # rules, counts and three small full tables
scripts/check_k1.sh              # Section 5, one animal per side
scripts/extras.sh reach n5k1     # requires the two-byte n5k1 table
```

The [Section 5 script](scripts/check_k1.sh) checks the expected results and exits with an error on a discrepancy. A successful run ends with `ALL SECTION 5 CHECKS PASSED`. See the [reference log](results/checks/check_k1.txt). Run times vary.

## Full rules · Sections 3 and 4

Values are for the player to move. `D` means draw, `Wd` a win in d plies and `Ld` a loss in d plies, with the winner playing as fast as possible and the loser delaying as long as possible. Opening depths include the opening move.

| Variant | Start | Classes | Drawn classes | Longest win (plies) | Farthest (plies) |
|---|---|---:|---:|---:|---:|
| [Siam(3,1)](results/n3k1/) | D | 1,095 | 521 | 5 | 8 |
| [Siam(3,2)](results/n3k2/) | D | 147,613 | 30,194 | 21 | 9 |
| [Siam(3,3)](results/n3k3/) | D | 4,189,045 | 504,920 | 85 | 10 |
| [Siam(3,4)](results/n3k4/) | **W23** | 24,232,753 | 202,479 | 93 | 11 |
| [Siam(3,5)](results/n3k5/) | **W11** | 40,365,073 | 48,961 | 63 | 12 |
| [Siam(4,1)](results/n4k1/) | D | 45,381 | 8,382 | 21 | 15 |
| [Siam(4,2)](results/n4k2/) | D | 25,252,257 | 4,016,799 | 41 | 15 |
| [Siam(4,3)](results/n4k3/) | D | 4,361,802,657 | 393,553,004 | 81 | 16 |
| [Siam(5,1)](results/n5k1/) | D | 2,176,959 | 261,170 | 31 | 26 |
| [Siam(5,2)](results/n5k2/) | D | 3,404,697,751 | 171,519,292 | 125 | 24 |

We normalise the player to move and identify boards under the eight symmetries of the square. In each of these ten games, the breadth-first search reaches every valid nonterminal class. “Farthest” is the maximum shortest-path distance from the start. “Longest win” ranges over all winning classes and can differ from the longest loss. For example, the [Siam(5,2) histogram](results/n5k2/verify.txt) ends at W125 and L126.

## What changes when moves are forbidden?

### Both players restricted

A **simple push** has at most one rock in its line and no animal facing the pusher. Either side’s animals can contribute to the force. A push from reserve enters an occupied border square.

| Rule change | Games | Result |
|---|---|---|
| No pushes from reserve (`-noep`) | [3,3](results/n3k3-noep/) · [3,4](results/n3k4-noep/) · [3,5](results/n3k5-noep/) | All 32 openings draw in each game. |
| Simple pushes only (`-simple`) | [5,1](results/n5k1-simple/) · [5,2](results/n5k2-simple/) | All 64 openings draw in each game. |

If a winning position becomes drawn, every winning strategy under the full rules must use a forbidden move **against some defence**. A particular optimal line may never use one. After a1 N in Siam(5,2), the [21 remaining plies](results/n5k2/analysis/pv_after_a1N.txt) contain only simple pushes. A [different continuation](results/n5k2/analysis/witness_non_simple_push.txt) illustrates why the distinction matters.

### Only the defender restricted · Siam(5,2), Section 6

The attacker retains all moves. The table gives outcomes **for the defender**, whether playing first or second. In the [raw output](results/n5k2/asym/runs/), role 0 means the defender is to move and role 1 means the attacker is to move. For example, role 1 reporting W23 means the defender loses in 23 plies.

| Mask | Forbidden to the defender | Defender first | Defender second |
|---|---|---|---|
| [M1](results/n5k2/asym/runs/M1/) | Ejecting a rock to win | Loses in 26 | Loses in 23 |
| [M2a](results/n5k2/asym/runs/M2a/) | Moving a rock from a border square to an interior square | Draw | Draw |
| [M4a](results/n5k2/asym/runs/M4a/) | Non-simple pushes | Draw, with 20 drawing openings | Loses in 37 against c1 N or c5 S |

Under M1 the defender loses from every nonterminal class, in at most 36 plies. Under M2a the same 24 openings draw for both role assignments. Under M4a with the defender playing second, the other 62 openings draw. See [the asymmetric experiments](results/n5k2/asym/README.md) and [witness lines](results/n5k2/asym/witness/).

## One animal per side · Section 5

The initial position of **Siam(n,1) is drawn for every n ≥ 3**. The tables settle n = 3 and 4. For n ≥ 5, the paper gives a strategy for either player that keeps every rock off the border.

| Claim | What the scripts check |
|---|---|
| Theorem 1 · odd n ≥ 5 | The second player can freeze the rocks. Strategy G visits 183, 355 and 591 boards for n = 5, 7 and 9. The checks for Lemmas 1–2 cover 309, 637, 1,093 and 1,677 boards for n = 5, 7, 9 and 11. |
| Proposition 1 · 5×5 | When the second player tries to force the first rock move and the first player tries to delay it, the optimal time is 8 plies for the eight openings on c1 or c5 and 6 for the other 56. This includes the opening ply. |
| Theorem 2 · all n ≥ 5 | The shadow strategy lets either player keep at most **one rock off its initial square at a time**, displaced by one square vertically. The [check of Lemma 3](python/verify_general_k1.py) covers 85,807 boards for n = 5 through 11. The proof in the paper covers every n ≥ 5. |

### Proposition 2 · All 64 families on 5×5

Write W = {b3,c3,d3}, E = {b2,b4,d2,d4} and C = {c2,c4}. For each subset S of E ∪ C, the family F_S contains W and one layout for each square in S. That layout moves the rock in the same column to the selected square and leaves the other two in place.

The first player can keep the layout in F_S forever **if and only if S contains at least one** of these six inclusion-minimal sets.

| Size of S | Minimal sets |
|---|---|
| 2 | `{b2,d2}`, `{b4,d4}` |
| 3 | `{b2,b4,c2}`, `{b2,b4,c4}`, `{d2,d4,c2}`, `{d2,d4,c4}` |

Of the 64 families, **34 can be maintained**. In the remaining 30, the second player can force an exit by ply 8, and the first player can prevent an earlier exit. An exit means leaving the allowed family, including by ejecting a rock. It need not end the game of Siam.

Run the [safety search](python/check_families.py) from the repository root and compare the results with the [64-row table](results/checks/families_k1.tsv).

```bash
python3 -I python/check_families.py --check results/checks/families_k1.tsv
```

The program generates the graph reachable in the union of the seven layouts. It tracks all families in parallel. In each round it tests whether some move by the attacker or every move by the defender leaves the family or reaches a previously marked state. The first marking round gives the exit time. The program derives the minimal sets from the resulting values, then checks the criterion for all 64 subsets.

### A separate three-layout strategy on 5×5

For S = {b2,d2}, only the four entries on c5 work. Reflection gives the four entries on c1 for S = {b4,d4}. The [strategy opening on c5 facing north](python/verify_theorem2.py) allows at most **two rock moves over the entire play**. The filename refers to an earlier version of the paper. Tracking the number of rock moves gives 858 board–counter pairs on 675 distinct boards with the second player to move.

The two original JSON files encode different strategies. The [three-layout certificate](certificates/certificate_first_player_k1_3layouts.json) visits 689 positions and permits repeated rock moves. The [five-layout certificate](certificates/certificate_first_player_k1.json) visits 1,048 positions. The [referee](python/siam_lab.py) verifies their legal replies and layout confinement.

## Source guide

- [Main solver](src/siam_solver.c), [reachability](src/siam_reach.c), [asymmetric solver](src/siam_asym.c) and [safety games](src/siam_inv.c).
- [Strategy referee](python/siam_lab.py), [shadow strategy checks](python/verify_general_k1.py), [three-layout strategy](python/verify_theorem2.py), [opening and freezing checks](python/searches_k1.py) and [all 64 safety games](python/check_families.py).
- [Asymmetric Python comparison](python/asym_check.py), [restriction tests](python/check_filters.py), [line analysis](python/analyse_line.py) and [witness search](python/find_witness.py).

## How to verify the computations

- **Consistency.** For a fixed graph, `verify` checks all valid slots. An immediate win has depth 1. Otherwise a winning position has a losing successor and uses the shortest such depth plus one. In a losing position every move loses, and the maximum time to defeat determines the depth. A draw has a drawn successor and offers neither an immediate win nor a losing successor. This check depends on the move generator, indexing and verification code.
- **Rules.** [The tests](tests/test_rules.py) cover 16 cases. [Move comparisons](python/check_moves.py) use 5,500 random 5×5 boards, 1,000 boards of Siam(3,5) and 1,000 of Siam(4,3), testing both sides on each board. Both implementations share the same interpretation of the rules.
- **Exhaustive comparison.** [The Python solver](python/exact_check.py) computes all positions without symmetry reduction for Siam(3,1), Siam(3,2) and Siam(4,1). It compares values and depths with the C representatives and tests symmetry invariance. [Burnside counts](python/count_positions.py) are checked against the paper’s counts and the archived solve logs.
- **Sampling.** Each full-rules job samples 300 positions. [The bounded search](python/crosscheck.py) skips decisive results deeper than 7 plies and tests draws to 5 plies. Across the ten archived full-rules reports, 2,535 samples agreed, 465 were skipped and none disagreed. This search is omitted for `-simple` and `-noep`. Inspect the cross-check summary in `RESULT.txt` even when the script exits successfully.
- **Replication.** The archived two-byte tables for Siam(3,4), Siam(3,5), Siam(5,1) and Siam(5,2) have matching checksums across machines. The [reference list](results/sha256.txt) covers ten full-rules jobs and five symmetric ablations. The asymmetric checksums are [listed separately](results/n5k2/asym/README.md#machines-and-checksums).

## Running more experiments

[solve.sh](scripts/solve.sh) accepts a job such as `n3k4`, `n3k4-noep` or `n5k2-simple`. It writes the table, log, report, verification, opening values, sample and principal variation to `out/JOB/` or `$OUT_ROOT/JOB/`. A second argument `HH:MM` sets a local stop time. Rerun the same job with the same output root to resume from the last saved pass. A completed directory is reused.

```bash
scripts/solve.sh n3k4           # W23
scripts/solve.sh n3k4-noep      # D
scripts/solve.sh n3k5           # W11
```

The tables are regenerated locally. The sizes below are for **one table**, in decimal GB. A checkpoint temporarily requires space for both the old and new copies. The time estimates cover solving on the [reference hardware](results/machines/), before verification.

| Job | Table | Approx. free disk for two copies | Solve time |
|---|---:|---:|---|
| n5k2 | 7.56 GB | 15.2 GB | 77–85 min, 28 threads |
| n4k3 | 12.21 GB | 24.5 GB | 85 min, 28 threads |
| n5k2 asymmetric, M1 | 15.11 GB | 30.3 GB | 117 min, 20 threads |

For a fresh symmetric job, `solve.sh` looks for available RAM of about 1.15 times the table size plus 1 GiB. If necessary it may use one byte per slot. The reference checksums and `extras.sh reach` require two-byte tables. Allow additional space when retaining multiple jobs. The asymmetric tables use two bytes per slot for **each** role.

```bash
export OUT_ROOT="$PWD/out-large"    # choose a filesystem with enough free space
scripts/solve.sh n5k2
scripts/extras.sh reach n5k2
scripts/solve.sh n5k2-simple
scripts/solve.sh n4k3
scripts/asym.sh check               # validation, including the no-move scans
scripts/asym.sh run M1             # repeat with none, M2a or M4a as needed
```

For asymmetric runs, check `verify: errors 0` in `$OUT_ROOT/asym/n5k2_MASK/verify.txt` and compare the reported checksum with the archive. For `none` also check that both halves match the reference table.

### Supplementary safety games

These experiments ask how soon the attacker can force a rock layout outside a prescribed family. Times are in plies from the initial position, with the attacker moving first / second.

| Family | Layouts | Time | Command |
|---|---:|---|---|
| All rocks in the central 3×3 | 84 | 17 / 16 | `scripts/extras.sh safety_check` |
| Same family, attacker limited to simple pushes | 84 | 23 / 20 | `scripts/extras.sh safety_simple` |
| At most one rock on the border | 660 | 21 / 22 | `scripts/asym.sh safety` |
| At most two rocks on the border | 1,740 | 23 / 26 | `scripts/asym.sh safety` |

The last command runs all three unrestricted families in sequence. See the [safety logs](results/n5k2/asym/safety/) and the [attacker restriction](results/n5k2-safety/).

### Using the solver directly

```bash
gcc -O3 -march=native -fopenmp -DN=3 -DNROCKS=1 -DK=4 src/siam_solver.c -o siam
export OMP_NUM_THREADS=4
./siam solve t.bin && ./siam verify t.bin
./siam query t.bin "....#...."
./siam pv t.bin "....#...." 40
```

A board string lists rows from 1 upwards and columns from a to the right. Square index = (row − 1) × n + column, with a = 0. Use `.` for an empty square, `#` for a rock and `N E S W` or `n e s w` for oriented animals. In `query` and `pv` input, uppercase denotes the player to move. In `pv` output the starting side stays uppercase throughout the line. In the example starting after a1 N, the label `elephants` therefore refers to the original Rhinoceroses.

## Paper and license

With the Springer `llncs` class and the packages listed in [siam.tex](paper/siam.tex) installed, run `cd paper && pdflatex siam && pdflatex siam`. The [archived PDF](paper/siam.pdf) has 12 pages, including references.

[MIT license](LICENSE)
