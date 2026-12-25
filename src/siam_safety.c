/* siam_safety.c -- auxiliary game for the draw proof with one animal per side.
 * The attacker wins as soon as a rock stands on a border square (whoever pushed it there);
 * the defender wins if this never happens. Roles alternate; the side to move is always shown as
 * the elephants (colour swap), and the role of the side to move is a separate bit.
 * AW[r][i] = 0 if the defender can keep every rock off the border forever from position i with
 * role r to move (r = 0 attacker, r = 1 defender); otherwise 1 + plies needed by the attacker.
 * Build: gcc -O3 -fopenmp -DK=1 siam_safety.c -o siam_safety      Usage: siam_safety OUT_PREFIX */
#define NO_MAIN
#include "siam_solver.c"

static uint8_t *AW[2], *VALID, *EDGE;

static int rock_on_edge(const uint8_t *c) { for (int s = 0; s < S; s++) if (c[s] == ROCK && BORDER[s]) return 1; return 0; }

int main(int argc, char **argv) {
    init_all(); init_rocks();
    VALID = calloc(NST, 1); EDGE = calloc(NST, 1); AW[0] = calloc(NST, 1); AW[1] = calloc(NST, 1);
    uint64_t nvalid = 0, nedge = 0;
    for (uint64_t i = 0; i < NST; i++) {
        Board b; decode_state(i, b.c);
        if (canon_index(b.c) != i) continue;
        VALID[i] = 1; nvalid++;
        if (rock_on_edge(b.c)) { EDGE[i] = 1; nedge++; AW[0][i] = AW[1][i] = 1; }
    }
    printf("valid %llu, with a rock on the border %llu\n", (unsigned long long)nvalid, (unsigned long long)nedge);
    for (int t = 2; t < 255; t++) {
        uint64_t ch = 0;
        #pragma omp parallel for schedule(dynamic, 1024) reduction(+:ch)
        for (uint64_t i = 0; i < NST; i++) {
            if (!VALID[i] || EDGE[i]) continue;
            if (AW[0][i] && AW[1][i]) continue;
            Board b; decode_state(i, b.c);
            Move mv[MAXMOVES]; int n = gen_moves(&b, 0, mv);
            int best = 1 << 30, worst = 0, all = 1;
            for (int k = 0; k < n; k++) {
                if (mv[k].res) { continue; }          /* cannot happen: no rock on the border */
                swap_colours(&mv[k].b);
                uint64_t j = canon_index(mv[k].b.c);
                /* successor seen with the other role */
                int va = AW[1][j], vd = AW[0][j];   /* after an attacker move the defender moves, and conversely */
                if (va && va < t) { if (va + 1 < best) best = va + 1; }
                if (vd && vd < t) { if (vd + 1 > worst) worst = vd + 1; } else all = 0;
            }
            if (!AW[0][i] && best < (1 << 30)) { AW[0][i] = (uint8_t)best; ch++; }
            if (!AW[1][i] && all) { AW[1][i] = (uint8_t)worst; ch++; }
        }
        printf("pass %d: +%llu\n", t, (unsigned long long)ch); fflush(stdout);
        if (!ch) break;
    }
    uint64_t safeA = 0, safeD = 0, inner = 0;
    for (uint64_t i = 0; i < NST; i++) if (VALID[i] && !EDGE[i]) { inner++; safeA += !AW[0][i]; safeD += !AW[1][i]; }
    printf("positions without border rock: %llu ; defender holds with attacker to move: %llu ; with defender to move: %llu\n",
           (unsigned long long)inner, (unsigned long long)safeA, (unsigned long long)safeD);
    Board b0; memset(b0.c, 0, S); b0.c[2 * N + 1] = b0.c[2 * N + 2] = b0.c[2 * N + 3] = ROCK;
    uint64_t i0 = canon_index(b0.c);
    printf("initial position: elephants attack -> %s (AW=%d) ; elephants defend -> %s (AW=%d)\n",
           AW[0][i0] ? "attacker forces a rock onto the border" : "defender keeps all rocks inside", AW[0][i0],
           AW[1][i0] ? "attacker forces a rock onto the border" : "defender keeps all rocks inside", AW[1][i0]);
    char path[4096];
    snprintf(path, sizeof path, "%s_role0.bin", argv[1]); FILE *f = fopen(path, "wb"); fwrite(AW[0], 1, NST, f); fclose(f);
    snprintf(path, sizeof path, "%s_role1.bin", argv[1]); f = fopen(path, "wb"); fwrite(AW[1], 1, NST, f); fclose(f);
    return 0;
}
