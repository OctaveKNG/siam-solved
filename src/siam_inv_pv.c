/* siam_inv_pv.c -- a line of best play in a safety game solved by siam_inv, from the initial
 * position: the attacker breaks the family as fast as possible, the defender delays it as long
 * as possible. Boards are printed row 5 at the top, in absolute colours (E/N/S/W elephants,
 * lowercase rhinoceroses, # rocks).
 * Build: gcc -O3 -march=native -DK=2 siam_inv_pv.c -o siam_inv_pv_k2
 * Usage: siam_inv_pv_k2 FAMILY OUT_PREFIX ROLE   (same FAMILY and OUT_PREFIX as the siam_inv run;
 *        ROLE 0: the first player attacks, 1: the first player defends)                      */
#define NO_MAIN
#include "siam_solver.c"
static int NA = 0; static int ORBS[128]; static uint8_t *AW[2];
static int sqidx(const char *p) { return (p[1] - '1') * N + (p[0] - 'a'); }
static int64_t compact_of(uint64_t idx) {
    if (idx == UINT64_MAX) return -1;
    int o = (int)(idx / A_TOTAL);
    for (int q = 0; q < NA; q++) if (ORBS[q] == o) return (int64_t)q * (int64_t)A_TOTAL + (int64_t)(idx % A_TOTAL);
    return -1;
}
/* stored value (plies until the break + 1, 0 = held) of the position after move m, read in the
 * table of the side that moves next; 1 if the move itself breaks the family */
static int succ(const Move *m, int next_tab) {
    if (m->res) return 1;
    Board nb = m->b; swap_colours(&nb);
    int64_t j = compact_of(canon_index(nb.c));
    if (j < 0) return 1;
    return AW[next_tab][j];
}
static void show(const uint8_t *c) {
    char out[S + 1]; board_str(c, out);
    for (int y = N - 1; y >= 0; y--) { printf("      %d ", y + 1); for (int x = 0; x < N; x++) printf("%c", out[y * N + x]); printf("\n"); }
    printf("        abcde\n");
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
        if (!dup) ORBS[NA++] = o;
    }
    uint64_t NC = (uint64_t)NA * A_TOTAL;
    for (int r = 0; r < 2; r++) {
        char path[4096]; snprintf(path, sizeof path, "%s_role%d.bin", argv[2], r);
        FILE *f = fopen(path, "rb"); AW[r] = malloc(NC);
        if (!f || fread(AW[r], 1, NC, f) != NC) { printf("cannot read %s\n", path); return 1; }
        fclose(f);
    }
    int role = atoi(argv[3]);
    Board b; memset(b.c, 0, S); b.c[2 * N + 1] = b.c[2 * N + 2] = b.c[2 * N + 3] = ROCK;
    printf("%d rock orbits; role %d: the first player %s\n", NA, role, role ? "defends" : "attacks");
    for (int ply = 0; ply < 300; ply++) {
        int attacker = role == 0 ? !(ply & 1) : (ply & 1), tab = attacker ? 0 : 1;
        int v = AW[tab][compact_of(canon_index(b.c))];
        if (v == 0) { printf("the defender holds\n"); return 0; }
        Move mv[MAXMOVES]; int n = gen_moves(&b, 0, mv), pick = -1;
        for (int k = 0; k < n && pick < 0; k++) if (succ(&mv[k], 1 - tab) == v - 1) pick = k;
        if (pick < 0) { printf("no move matches the value %d\n", v); return 1; }
        char lab[64]; move_label(&mv[pick], lab);
        int brk = succ(&mv[pick], 1 - tab) == 1;
        printf("%3d %-9s (%s, break in %d) %s%s\n", ply + 1, (ply & 1) ? "rhinos" : "elephants",
               attacker ? "attacker" : "defender", v - 1, lab, brk ? "  -> FAMILY BROKEN" : "");
        if (brk) {
            printf("    position before the breaking move:\n");
            Board shown = b; if (ply & 1) swap_colours(&shown); show(shown.c);
            if (!mv[pick].res) { printf("    after it:\n"); shown = mv[pick].b; if (ply & 1) swap_colours(&shown); show(shown.c); }
            return 0;
        }
        Board shown = mv[pick].b; if (ply & 1) swap_colours(&shown); show(shown.c);
        b = mv[pick].b; swap_colours(&b);
    }
    return 0;
}
