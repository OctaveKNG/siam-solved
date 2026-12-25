/* siam_reach.c -- which positions of Siam(n,k) can arise from the initial position, and the
 * statistics of a value table restricted to them. Level-synchronous breadth-first search on
 * bitmaps (OpenMP): three bitmaps of NST bits, plus the table.
 * Build: gcc -O3 -march=native -fopenmp -DN=5 -DNROCKS=3 -DK=1 siam_reach.c -o siam_reach_n5_k1
 *        (add -DVAL8 for a table written with one byte per slot)
 * Usage: siam_reach_n5_k1 TABLE [EXAMPLES]                                                     */
#define NO_MAIN
#include "siam_solver.c"

static uint64_t *VIS, *FRO, *NXT, NW;
static inline int bit(const uint64_t *b, uint64_t i) { return (int)(b[i >> 6] >> (i & 63) & 1u); }

int main(int argc, char **argv) {
    if (argc < 2) { fprintf(stderr, "usage: siam_reach TABLE [EXAMPLES]\n"); return 1; }
    init_all(); init_rocks();
    NW = (NST + 63) / 64;
    VIS = calloc(NW, 8); FRO = calloc(NW, 8); NXT = calloc(NW, 8);
    if (!VIS || !FRO || !NXT) { fprintf(stderr, "out of memory\n"); return 1; }
    Board b0; memset(b0.c, 0, S);
    for (int x = 1; x <= N - 2; x++) b0.c[(N / 2) * N + x] = ROCK;      /* rocks on the inner squares of the middle row */
    uint64_t i0 = canon_index(b0.c);
    VIS[i0 >> 6] |= 1ULL << (i0 & 63); FRO[i0 >> 6] |= 1ULL << (i0 & 63);
    uint64_t total = 1; int depth = 0; double t0 = now();
    for (;;) {
        #pragma omp parallel for schedule(dynamic, 256)
        for (uint64_t w = 0; w < NW; w++) {
            uint64_t bits = FRO[w];
            while (bits) {
                uint64_t i = (w << 6) | (uint64_t)__builtin_ctzll(bits); bits &= bits - 1;
                Board b; decode_state(i, b.c);
                Move mv[MAXMOVES]; int n = gen_moves(&b, 0, mv);
                for (int m = 0; m < n; m++) {
                    if (mv[m].res) continue;                     /* a rock left the board: the game is over */
                    Board nb = mv[m].b; swap_colours(&nb);
                    uint64_t j = canon_index(nb.c);
                    if (!bit(VIS, j)) __atomic_fetch_or(&NXT[j >> 6], 1ULL << (j & 63), __ATOMIC_RELAXED);
                }
            }
        }
        uint64_t added = 0;
        #pragma omp parallel for schedule(static) reduction(+:added)
        for (uint64_t w = 0; w < NW; w++) {
            uint64_t nw = NXT[w] & ~VIS[w];
            VIS[w] |= nw; FRO[w] = nw; NXT[w] = 0; added += (uint64_t)__builtin_popcountll(nw);
        }
        if (!added) break;
        depth++; total += added;
    }
    printf("N=%d K=%d: %llu positions reachable from the initial position (up to symmetry), the farthest %d plies away; search %.1f s\n",
           N, K, (unsigned long long)total, depth, now() - t0);
    FILE *f = fopen(argv[1], "rb");
    if (!f) { fprintf(stderr, "cannot open %s\n", argv[1]); return 1; }
    fseek(f, 0, SEEK_END); long long sz = ftell(f); fseek(f, 0, SEEK_SET);
    if (sz != (long long)(NST * sizeof(val_t))) { fprintf(stderr, "table size %lld, expected %llu\n", sz, (unsigned long long)(NST * sizeof(val_t))); return 1; }
    VAL = malloc(NST * sizeof(val_t));
    if (!VAL || fread(VAL, sizeof(val_t), NST, f) != NST) { fprintf(stderr, "cannot read %s\n", argv[1]); return 1; }
    fclose(f);
    uint64_t cnt[2][3] = {{0}}, bad = 0; int dmax[2][2] = {{0}};     /* [all, reachable][W, L, D] */
    for (uint64_t i = 0; i < NST; i++) {
        val_t v = VAL[i]; int r = bit(VIS, i);
        if (v == INVALID) { bad += (uint64_t)r; continue; }
        int cls = v == 0 ? 2 : vwin(v) ? 0 : 1;
        for (int a = 0; a <= r; a++) { cnt[a][cls]++; if (cls < 2 && vdepth(v) > dmax[a][cls]) dmax[a][cls] = vdepth(v); }
    }
    for (int a = 0; a < 2; a++) {
        uint64_t t = cnt[a][0] + cnt[a][1] + cnt[a][2];
        printf("  %-9s %llu positions: W %.2f%%, L %.2f%%, D %llu (%.2f%%); longest win %d, longest loss %d\n",
               a ? "reachable" : "all", (unsigned long long)t, 100.0 * cnt[a][0] / t, 100.0 * cnt[a][1] / t,
               (unsigned long long)cnt[a][2], 100.0 * cnt[a][2] / t, dmax[a][0], dmax[a][1]);
    }
    if (bad) printf("  ERROR: %llu reachable slots are marked invalid in the table\n", (unsigned long long)bad);
    long ex = argc > 2 ? atol(argv[2]) : 3;
    for (uint64_t i = 0; i < NST && ex > 0; i++) if (VAL[i] != INVALID && !bit(VIS, i)) {
        Board b; decode_state(i, b.c); char out[S + 1], vs[16]; board_str(b.c, out); val_str(VAL[i], vs);
        printf("  unreachable example: %s %s\n", out, vs); ex--;
    }
    return 0;
}
