/* siam_safety2.c -- the safety game of siam_safety.c with restrictions on the defender's moves.
 * Usage: siam_safety2 MASK [OUT_PREFIX]
 * MASK bits: 1 the defender's animal never stands on an inner square (only border or reserve)
 *            2 the defender never pushes (no push, no entering by pushing)
 *            4 the defender never moves a rock
 *            8 on the border, the defender's animal faces inward (perpendicular to its edge;
 *              corners: either inward direction)
 *           16 the defender never exits
 *           32 the defender never rotates in place */
#define NO_MAIN
#include "siam_solver.c"

static uint8_t *AW[2], *VALID, *EDGE;
static int MASK, FREEZE;   /* FREEZE 1: any rock leaving b3 c3 d3 loses; 2: the central rock leaving c3 loses */

static int rock_on_edge(const uint8_t *c) {
    for (int s = 0; s < S; s++) if (c[s] == ROCK && BORDER[s]) return 1;
    if (FREEZE == 1) { int w = 2 * N; if (c[w + 1] != ROCK || c[w + 2] != ROCK || c[w + 3] != ROCK) return 1; }
    if (FREEZE == 2 && c[2 * N + 2] != ROCK) return 1;
    if (FREEZE >= 3) {          /* allowed: the row b3 c3 d3, or one end rock moved one square up or down (3),
                                    or also the L shapes c3 + two orthogonal neighbours of c3 (4) */
        uint32_t m = 0; for (int s = 0; s < S; s++) if (c[s] == ROCK) m |= 1u << s;
        static const int sets[][3] = {{11,12,13},{6,12,13},{16,12,13},{11,12,8},{11,12,18},
                                      {7,11,12},{7,12,13},{17,11,12},{17,12,13}};
        int nsets = FREEZE == 3 ? 5 : 9, okk = 0;
        for (int q = 0; q < nsets; q++) { uint32_t mm = (1u << sets[q][0]) | (1u << sets[q][1]) | (1u << sets[q][2]); if (mm == m) okk = 1; }
        if (!okk) return 1;
    }
    return 0;
}

/* the defender is the side to move, shown as elephants; mv->b is the board after its move */
static int allowed(const Board *before, const Move *m) {
    if ((MASK & 2) && (m->type == M_PUSH || m->type == M_ENTERPUSH)) return 0;
    if ((MASK & 16) && m->type == M_EXIT) return 0;
    if ((MASK & 32) && m->type == M_ROTATE) return 0;
    if (MASK & 4) {
        for (int s = 0; s < S; s++) if ((before->c[s] == ROCK) != (m->b.c[s] == ROCK)) return 0;
    }
    int ds = -1, dor = 0;
    for (int s = 0; s < S; s++) if (is_animal(m->b.c[s]) && owner(m->b.c[s]) == 0) { ds = s; dor = orient(m->b.c[s]); }
    if (ds >= 0 && (MASK & 1) && !BORDER[ds]) return 0;
    if (ds >= 0 && (MASK & 8) && BORDER[ds]) {
        int back = STEP[ds][(dor + 2) & 3];   /* square behind the animal */
        if (back >= 0) return 0;              /* faces inward iff the square behind it is off the board */
    }
    return 1;
}

int main(int argc, char **argv) {
    MASK = atoi(argv[1]); FREEZE = getenv("FREEZE") ? atoi(getenv("FREEZE")) : 0;
    init_all(); init_rocks();
    VALID = calloc(NST, 1); EDGE = calloc(NST, 1); AW[0] = calloc(NST, 1); AW[1] = calloc(NST, 1);
    for (uint64_t i = 0; i < NST; i++) {
        Board b; decode_state(i, b.c);
        if (canon_index(b.c) != i) continue;
        VALID[i] = 1;
        if (rock_on_edge(b.c)) { EDGE[i] = 1; AW[0][i] = AW[1][i] = 1; }
    }
    int t;
    for (t = 2; t < 255; t++) {
        uint64_t ch = 0;
        #pragma omp parallel for schedule(dynamic, 1024) reduction(+:ch)
        for (uint64_t i = 0; i < NST; i++) {
            if (!VALID[i] || EDGE[i]) continue;
            if (AW[0][i] && AW[1][i]) continue;
            Board b; decode_state(i, b.c);
            Move mv[MAXMOVES]; int n = gen_moves(&b, 0, mv);
            int best = 1 << 30, worst = 0, all = 1;
            for (int k = 0; k < n; k++) {
                if (mv[k].res) continue;
                int ok = allowed(&b, &mv[k]);
                Board nb = mv[k].b; swap_colours(&nb);
                uint64_t j = canon_index(nb.c);
                int va = AW[1][j], vd = AW[0][j];
                if (va && va < t) { if (va + 1 < best) best = va + 1; }
                if (ok) { if (vd && vd < t) { if (vd + 1 > worst) worst = vd + 1; } else all = 0; }
            }
            if (!AW[0][i] && best < (1 << 30)) { AW[0][i] = (uint8_t)best; ch++; }
            if (!AW[1][i] && all) { AW[1][i] = (uint8_t)(worst ? worst : 2); ch++; }
        }
        if (!ch) break;
    }
    uint64_t safeA = 0, safeD = 0;
    for (uint64_t i = 0; i < NST; i++) if (VALID[i] && !EDGE[i]) { safeA += !AW[0][i]; safeD += !AW[1][i]; }
    Board b0; memset(b0.c, 0, S); b0.c[2 * N + 1] = b0.c[2 * N + 2] = b0.c[2 * N + 3] = ROCK;
    uint64_t i0 = canon_index(b0.c);
    printf("mask %2d: safe (attacker to move) %6llu, safe (defender to move) %6llu | from the start: elephants attack -> %s, elephants defend -> %s | passes %d\n",
           MASK, (unsigned long long)safeA, (unsigned long long)safeD, AW[0][i0] ? "LOST" : "held", AW[1][i0] ? "LOST" : "held", t);
    if (argc > 2) {
        char path[4096];
        snprintf(path, sizeof path, "%s_role0.bin", argv[2]); FILE *f = fopen(path, "wb"); fwrite(AW[0], 1, NST, f); fclose(f);
        snprintf(path, sizeof path, "%s_role1.bin", argv[2]); f = fopen(path, "wb"); fwrite(AW[1], 1, NST, f); fclose(f);
    }
    return 0;
}
