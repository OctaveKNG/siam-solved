/* siam_inv_query.c -- read the tables written by siam_inv and print the value of the initial position
 * for both roles: plies until the attacker breaks the family, or 'defender holds'.
 * Usage: siam_inv_query FAMILY OUT_PREFIX   (same arguments as the siam_inv run)                      */
#define NO_MAIN
#include "siam_solver.c"
static int NA = 0; static int ORBS[128];
static int sqidx(const char *p) { return (p[1] - '1') * N + (p[0] - 'a'); }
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
        if (!dup) ORBS[NA++] = o;
    }
    uint64_t NC = (uint64_t)NA * A_TOTAL;
    Board b0; memset(b0.c, 0, S); b0.c[2 * N + 1] = b0.c[2 * N + 2] = b0.c[2 * N + 3] = ROCK;
    uint64_t idx = canon_index(b0.c); int o = (int)(idx / A_TOTAL); int64_t c = -1;
    for (int q = 0; q < NA; q++) if (ORBS[q] == o) c = (int64_t)q * A_TOTAL + idx % A_TOTAL;
    for (int role = 0; role < 2; role++) {
        char path[4096]; snprintf(path, sizeof path, "%s_role%d.bin", argv[2], role);
        FILE *f = fopen(path, "rb"); if (!f) { printf("cannot open %s\n", path); return 1; }
        uint8_t v; fseek(f, (long)c, SEEK_SET); if (fread(&v, 1, 1, f) != 1) return 1;
        /* siam_inv stores (plies until the break) + 1, and 0 when the defender holds */
        printf("role%d (%s): %s", role, role == 0 ? "first player attacks, second defends" : "first player defends",
               v ? "attacker breaks the family in " : "defender holds");
        if (v) printf("%d plies", v - 1);
        printf("\n"); fclose(f);
    }
    printf("orbits %d, slots %llu\n", NA, (unsigned long long)NC);
    return 0;
}
