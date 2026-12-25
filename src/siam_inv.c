/* siam_inv.c -- safety games restricted to a family of rock layouts.
 * The attacker wins as soon as the rocks leave the family (whoever moved them); the defender wins
 * if they never do. The family is given by rock sets and closed under the 8 symmetries.
 * Build: gcc -O3 -fopenmp -DK=2 siam_inv.c -o siam_inv_k2
 *        add -DATTACKER_SIMPLE to let the attacker make only simple pushes (see push_is_simple)
 * Usage: siam_inv_k2 "b3c3d3;b2c3d3" [OUT_PREFIX]
 * Prints the status of the initial position for both roles and saves AW tables
 * (OUT_PREFIX_role0.bin: attacker to move, _role1.bin: defender to move), compact index
 * q*A_TOTAL + a where q is the rank of the rock orbit in the family.
 * Values are stored on one byte (plies + 1): the program stops with exit code 2 rather than
 * truncate a depth beyond 253 plies.                                                         */
#define NO_MAIN
#include "siam_solver.c"

#define MAXORB 512
static int NA = 0; static int ORBS[MAXORB]; static int *QOF;   /* QOF[orbit] = rank in the family, or -1 */
static volatile int OVERFLOW8 = 0;
static uint8_t *AW[2], *VALIDC;
static uint64_t NC;

static int sqidx(const char *p) { return (p[1] - '1') * N + (p[0] - 'a'); }
static inline int64_t compact_of(uint64_t idx) {
    if (idx == UINT64_MAX) return -1;
    int q = QOF[idx / A_TOTAL];
    return q < 0 ? -1 : (int64_t)q * (int64_t)A_TOTAL + (int64_t)(idx % A_TOTAL);
}

int main(int argc, char **argv) {
    init_all(); init_rocks();
    const char *p = argv[1];
    while (*p) {
        int sqs[NROCKS], m = 0;
        while (*p && *p != ';' && m < NROCKS) { sqs[m++] = sqidx(p); p += 2; }
        if (*p == ';') p++;
        for (int i = 1; i < m; i++) { int v = sqs[i], j = i - 1; while (j >= 0 && sqs[j] > v) { sqs[j + 1] = sqs[j]; j--; } sqs[j + 1] = v; }
        int o = ORB_OF_RANK[RS_CANON[colex_rank(sqs, NROCKS)]];
        int dup = 0; for (int q = 0; q < NA; q++) if (ORBS[q] == o) dup = 1;
        if (!dup) { if (NA == MAXORB) { fprintf(stderr, "more than %d rock orbits\n", MAXORB); return 1; } ORBS[NA++] = o; }
    }
    QOF = malloc(NORB * sizeof(int)); for (int q = 0; q < NORB; q++) QOF[q] = -1; for (int q = 0; q < NA; q++) QOF[ORBS[q]] = q;
    NC = (uint64_t)NA * A_TOTAL;
    AW[0] = calloc(NC, 1); AW[1] = calloc(NC, 1); VALIDC = calloc(NC, 1);
    uint64_t nvalid = 0;
    #pragma omp parallel for schedule(static) reduction(+:nvalid)
    for (uint64_t c = 0; c < NC; c++) {
        uint64_t idx = (uint64_t)ORBS[c / A_TOTAL] * A_TOTAL + c % A_TOTAL;
        Board b; decode_state(idx, b.c);
        if (canon_index(b.c) == idx) { VALIDC[c] = 1; nvalid++; }
    }
    printf("K=%d, %d rock orbit(s), %llu classes per role\n", K, NA, (unsigned long long)nvalid); fflush(stdout);
    int t; double t0 = now();
    for (t = 1; t < 255; t++) {
        uint64_t ch = 0;
        #pragma omp parallel for schedule(dynamic, 4096) reduction(+:ch)
        for (uint64_t c = 0; c < NC; c++) {
            if (!VALIDC[c] || (AW[0][c] && AW[1][c])) continue;
            uint64_t idx = (uint64_t)ORBS[c / A_TOTAL] * A_TOTAL + c % A_TOTAL;
            Board b; decode_state(idx, b.c);
            Move mv[MAXMOVES]; int n = gen_moves(&b, 0, mv);
            int best = 1 << 30, worst = 0, all = 1;
            for (int k = 0; k < n; k++) {
                int va, vd;
                if (mv[k].res) { va = vd = 1; }                 /* a rock left the board: family broken */
                else {
                    Board nb = mv[k].b; swap_colours(&nb);
                    int64_t j = compact_of(canon_index(nb.c));
                    if (j < 0) { va = vd = 1; }                 /* rocks left the family */
                    else { va = AW[1][j]; vd = AW[0][j]; if (va >= t + 1) va = 0; if (vd >= t + 1) vd = 0; }
                }
#ifdef ATTACKER_SIMPLE
                if (va && !push_is_simple(&b, &mv[k])) va = 0;  /* the attacker may only make simple pushes */
#endif
                if (va) { if (va + 1 < best) best = va + 1; }
                if (vd) { if (vd + 1 > worst) worst = vd + 1; } else all = 0;
            }
            if (!AW[0][c] && best < (1 << 30) && best <= t + 1) { if (best > 254) OVERFLOW8 = 1; AW[0][c] = (uint8_t)(best > 254 ? 254 : best); ch++; }
            if (!AW[1][c] && all) { if (worst > 254) OVERFLOW8 = 1; AW[1][c] = (uint8_t)(worst > 254 ? 254 : worst); ch++; }
        }
        printf("pass %d: +%llu (%.0f s)\n", t, (unsigned long long)ch, now() - t0); fflush(stdout);
        if (OVERFLOW8) { fprintf(stderr, "a depth exceeds 253 plies: one byte per value is not enough\n"); return 2; }
        if (!ch) break;
    }
    if (t == 255) { fprintf(stderr, "still changing after 254 passes: one byte per value is not enough\n"); return 2; }
    uint64_t sa = 0, sd = 0;
    for (uint64_t c = 0; c < NC; c++) if (VALIDC[c]) { sa += !AW[0][c]; sd += !AW[1][c]; }
    Board b0; memset(b0.c, 0, S); b0.c[2 * N + 1] = b0.c[2 * N + 2] = b0.c[2 * N + 3] = ROCK;
    int64_t i0 = compact_of(canon_index(b0.c));
    printf("RESULT K=%d family=%s : held positions attacker-to-move %llu, defender-to-move %llu ; first player attacks -> %s",
           K, argv[1], (unsigned long long)sa, (unsigned long long)sd, AW[0][i0] ? "attacker breaks it" : "defender holds");
    if (AW[0][i0]) printf(" in %d plies", AW[0][i0] - 1);
    printf(" ; first player defends -> %s", AW[1][i0] ? "attacker breaks it" : "defender holds");
    if (AW[1][i0]) printf(" in %d plies", AW[1][i0] - 1);
    printf("\n");
    if (argc > 2) {
        char path[4096]; FILE *f;
        snprintf(path, sizeof path, "%s_role0.bin", argv[2]); f = fopen(path, "wb"); fwrite(AW[0], 1, NC, f); fclose(f);
        snprintf(path, sizeof path, "%s_role1.bin", argv[2]); f = fopen(path, "wb"); fwrite(AW[1], 1, NC, f); fclose(f);
    }
    return 0;
}
