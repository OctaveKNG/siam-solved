# Asymmetric rule ablations and enlarged safety games, Siam(5,2)

Runs of 20 December 2026, with `scripts/asym.sh` (`src/siam_asym.c`, `src/siam_inv.c`).

## Question and method

Siam(5,2) is a draw. In the game G_M, the defender D plays under a restriction M and the attacker A under the full rules. A cannot lose from the initial position, so one table answers two questions:
- **(start, D to move)**: can the first player draw without the moves forbidden by M?
- **(start, A to move)**: can the second player?

If A wins G_M, every drawing strategy of D under the full rules plays a forbidden move against some play of A. If G_M is drawn, D can draw without ever playing one.

| M | Forbidden to D |
|---|---|
| M1 | pushing a rock off the board in its own favour: D has no winning move |
| M2a | a push that moves a rock from a border square to an inner square |
| M2b | a push that moves a rock standing on a border square (inward, along the border or off the board) |
| M4a | a non-simple push: two rocks or more in the line, or an animal facing the pusher (`push_is_simple`) |
| M4b | a non-simple push, when at least one rock stands on the border |

D keeps an allowed move in every position under each restriction (checked over all 3 404 697 751 positions, see `step0.txt`).

## Step 0: validation (`step0.txt`)

All checks passed:
- **No restriction.** For Siam(3,1), (3,2), (4,1), (5,1), and for Siam(5,2) in `runs/none`, both halves of the asymmetric table are identical, byte for byte, to the reference table of `siam_solver.c` (`results/sha256.txt`).
- **Every restriction, small variants.** On Siam(3,1), (3,2) and (4,1), every value and depth equals that of an exhaustive pure-Python analysis (`python/asym_check.py`), which writes the restrictions again from the move labels of `siam_rules.py`. The Python values are invariant under the 8 symmetries.
- **Every restriction, consistency.** On Siam(5,1) the consistency pass finds 0 errors.
- **Filters.** C and Python allow exactly the same moves on 5 000 random positions of Siam(5,2) and 2 000 of Siam(5,5), for each restriction (`python/check_filters.py`).

## Results (`runs/`)

The four archived tables report zero consistency errors. The next table gives outcomes **from the defender’s perspective**, with depths in plies. The raw `init.txt` files use the side to move. Thus L23 for the defender playing second appears as W23 for the attacker in the raw output.

| M | D first player | D second player | D to move: won / lost / drawn positions | Passes |
|---|---|---|---|---|
| none | D | D | 2 296 281 377 / 936 897 082 / 171 519 292 | 127 |
| M1 | **L26** | **L23** (A wins in 23) | 0 / 3 404 697 751 / 0 | 37 |
| M2a | D | D | 2 280 809 066 / 985 718 435 / 138 170 250 | 101 |
| M4a | D | **L37** (A wins in 37) | 2 265 435 548 / 963 745 628 / 175 516 575 | 113 |

### M1: no counter-attack

D loses from **every** position, in at most 36 plies. Every drawing strategy of either player therefore contains moves by which D actually wins, against some play of A: blocking alone never draws. Siam(3,2) behaves the same way (`step0.txt`: under M1, every position with D to move is lost).

### M2a: no recentring

The game stays drawn for both players, and the 24 drawn first moves stay drawn. Either player can draw from the start without moving a rock from a border square to an interior square.

The restriction is applied literally: it also forbids a winning push of D that moves another rock from the border inward.

### M4a: simple pushes only

**D first player.** D draws with simple pushes. 20 of the 24 drawn first moves still draw. Entering b1 or d1 facing south, or b5 or d5 facing north (facing the edge), now loses in 38.

**D second player.** A can force a win with exactly two openings, entering c1 facing north or c5 facing south, towards the rocks (`runs/M4a/init.txt`). Against the other 62 first moves, simple pushes suffice.

Against either of those two entries, every drawing strategy for the second player uses a non-simple push against some continuation. This mirrors the paper's finding that refuting entries in columns a and e needs non-simple pushes.

## Witnesses (`witness/`)

- **`trace_*.txt`**: the optimal line of the restricted game from the start. A wins as fast as possible, D loses as slowly as possible under its restriction. Each ply also gives the value under the full rules, read in the table of Siam(5,2).
- **`pivot_*.txt`**: the same line, except that D picks, among its allowed moves, the best one under the full rules (ties broken by the slowest restricted loss). The line ends at a **pivot**: a position where every allowed move of D loses under the full rules, but a forbidden move does not.

**M4a, second player (`pivot_M4a_A_first.txt`).**

The line is 1. c1 N, c5 S; 2. c1–c2 N, c5–c4 S; 3. c5 N, a4 N; 4. c2 N (push), a4–b4 E; 5. d1 N, b4 E (push); 6. d1–d2 N, c4 W; 7. d2–c2 N, c4 S; 8. c3 W.

The move at ply 13 by the Elephants, d2–c2 N, loses under the full rules (the Rhinoceroses win in 17), but wins against simple pushes. After 8. c3 W, the Rhinoceroses are to move here:

```
5 ..s..
4 ..s#.
3 .#W#.
2 ..N..
1 .....
  abcde
```

The only move that does not lose is the non-simple push c5 S: two rhinoceroses facing south, the elephant on c3 facing west (0) and the elephant on c2 facing north (−1), so force 2 − 1 = 1, with no rock in the line. The Rhinoceroses win in 15 plies, including that push. Of the 19 moves allowed under M4a, only c4–b4 S delays defeat to 8 plies. The other 18 lose in 4 plies. Both depths include the defender’s move. These depths use full rules after the candidate move.

**M1 (`pivot_M1_D_first.txt`, `pivot_M1_A_first.txt`).** The pivots are immediate wins that D may not play: c4 N pushing c5 off for the Elephants, and d4 E pushing e4 off for the Rhinoceroses. Every other move loses in 2. More telling are the attacker's moves on the way, which lose under the full rules but win once D cannot win:
- After 1. c1 S, the Rhinoceroses' b1 N loses under the full rules: the Elephants win in 17.
- In `trace_M1_A_first.txt`, the Elephants' rotation c3 W at ply 17 would lose in 4.

## Safety games (`safety/`)

The defender keeps the rocks within a family F; the attacker wins as soon as they leave it, a rock pushed off the board included.

| Family | Layouts | Rock orbits | Positions per role | Defender holds | First player attacks | First player defends |
|---|---|---|---|---|---|---|
| F0: no rock on the border | 84 | 16 | 124 356 138 | nowhere | broken in 17 | broken in 16 |
| F1: at most one rock on the border | 660 | 94 | 977 005 020 | nowhere | broken in 21 | broken in 22 |
| F2: at most two rocks on the border | 1 740 | 242 | 2 575 728 442 | nowhere | broken in 23 | broken in 26 |

F0 reproduces the unrestricted [central-square result](../../n5k2-safety/RESULT_safety_check_M2.txt). The [archived comparison](safety/regression_F0.txt) records equality with an earlier implementation labelled 443891e. The current [solver](../../../src/siam_inv.c) handles up to 512 rock orbits, looks up orbits in constant time and reports an error for depths beyond 253 plies.

## Reproducing the runs

From the repository root, choose an output directory with room for both the current table and a temporary copy. Complete the validation first.

```bash
export THREADS=8
export OUT_ROOT="$PWD/out-large"
scripts/asym.sh check
scripts/asym.sh run M4a
```

Other published masks are `none`, `M1` and `M2a`. For M4a, inspect `$OUT_ROOT/asym/n5k2_M4a/verify.txt`, `init.txt` and `RESULT.txt`. To reproduce the witness, use the same output root and a two-byte full-rules table.

```bash
scripts/solve.sh n5k2
dir="$OUT_ROOT/asym/n5k2_M4a"
"$dir/siam_asym_n5k2" M4a pivot "$dir/table.bin" "$OUT_ROOT/n5k2/table.bin" 1
```

This last command reads both tables into memory (about 22.7 GB of table data). Role 1 starts with the attacker. The [pivot file](witness/pivot_M4a_A_first.txt) stops before the defender chooses a move in the illustrated position.

## Machines and checksums

M1 ran step 0 and F2, M2 ran M4a, F0 and F1, M3 ran `none`, M4 ran M1, and M5 ran M2a. All runs used 20 threads, except M4a (18) and step 0 (8). The `none` run was stopped once during pass 1 to raise the thread count, then resumed (`runs/none/log.txt`). Tables, 2 × 7.6 GB each, sha256:

```
6d6f1b45e9b30829af11f959cfe1ce1b295eec2ab114c62f7992cff7ca4aa9bb  n5k2 asym none
6c14e64085ecc6b9771935a500eb8b1bda574f9045c90a0fd3256bee7b9732ec  n5k2 asym M1
6cc15e0acc62c9acc78de9eff0bc5a50948ec8ff000a5dc3ba9a15b9c6243637  n5k2 asym M2a
9272b81f27c3fc3365dbc4ee9117c223991b0cafb03cf137ad88529ecbc9ab69  n5k2 asym M4a
```

M2b and M4b are included in [the validation log](step0.txt). This snapshot contains no full Siam(5,2) solve reports for those two masks.
