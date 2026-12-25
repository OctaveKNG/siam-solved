/* siam_asym.c -- asymmetric rule ablation: the defender D plays under a restriction M, the attacker A
 * under the full rules. Rules, indexing and passes are those of siam_solver.c, with one more bit: the role
 * of the side to move (role 0: D to move, role 1: A to move). The side to move is still shown as the
 * elephants (colours swapped after each move), so slot r*NST + i holds the value, for the side to move, of
 * position i with role r, and a move from role r leads to role 1-r.
 *
 * If A wins in such a game, every drawing strategy of D under the full rules uses a move forbidden by M
 * against some play of A; if it stays drawn, D draws without ever using such a move.
 *
 * Restrictions on D (MASK; several can be combined with '+'):
 *   none  no restriction: both halves of the table equal the table of siam_solver.c byte for byte
 *   M1    D never pushes a rock off the board in its own favour (D has no winning move)
 *   M2a   D never moves a rock from a border square to an inner square (rocks of a push line shift one square)
 *   M2b   D never moves a rock that stands on a border square (inward, along the border or off the board)
 *   M4a   D makes only simple pushes (push_is_simple: at most one rock, no animal facing the pusher)
 *   M4b   as M4a, but only in positions where at least one rock stands on the border
 * A position where D would have no allowed move would have to count as a loss for D; it never happens
 * with these restrictions (D can always rotate, or enter on an empty border square). `nomove` checks it
 * over every position, and solve and verify stop (exit code 3) if it ever fails.
 *
 * Build: gcc -O3 -march=native -fopenmp -DN=5 -DNROCKS=3 -DK=2 siam_asym.c -o siam_asym_n5k2
 * Usage: siam_asym MASK solve TABLE [resume]     solve, saving the table (2*NST values) after every pass
 *        siam_asym MASK verify TABLE             recompute every value and depth from the allowed successors
 *        siam_asym MASK init TABLE               the initial position and every first move, for both roles
 *        siam_asym MASK query TABLE ROLE BOARD   value of BOARD (side to move uppercase) and of each move
 *        siam_asym MASK pv TABLE ROLE BOARD PLIES  an optimal line
 *        siam_asym MASK trace TABLE FULL ROLE [PLIES]  the optimal line of the restricted game from the initial
 *                                        position (ROLE 0: D moves first), compared at every ply with FULL, the
 *                                        table of siam_solver.c (full rules); at each move of D, the moves forbidden
 *                                        by MASK that are better under the full rules; PIVOT marks a position where
 *                                        every allowed move of D loses under the full rules but a forbidden one does not
 *        siam_asym MASK pivot TABLE FULL ROLE    the same, but D picks among its allowed moves the best one under the full rules
 *                                        (then the slowest loss of the restricted game); A plays as above. Since A cannot
 *                                        worsen D's full-rules value, the line must reach a PIVOT; it stops there
 *        siam_asym MASK list TABLE               every valid slot: role, board, value (small variants)
 *        siam_asym MASK dump BOARD               successors allowed to D (player 0), as `dump` in siam_solver.c
 *        siam_asym MASK nomove                   number of positions where D has no allowed move (must be 0)
 *        siam_asym MASK count                    slots per role                                             */
#define NO_MAIN
#include "siam_solver.c"

enum { R_M1 = 1, R_M2A = 2, R_M2B = 4, R_M4A = 8, R_M4B = 16 };
static int MASK = 0;
static volatile int NOMOVE = 0;

static int parse_mask(const char *s) {
    static const char *names[] = {"M1", "M2a", "M2b", "M4a", "M4b"};
    if (!strcmp(s, "none")) return 0;
    int m = 0; char buf[256]; snprintf(buf, sizeof buf, "%s", s);
    for (char *tok = strtok(buf, "+"); tok; tok = strtok(NULL, "+")) {
        int ok = 0;
        for (int q = 0; q < 5; q++) if (!strcmp(tok, names[q])) { m |= 1 << q; ok = 1; }
        if (!ok) return -1;
    }
    return m;
}

static int rock_on_border(const Board *b) { for (int s = 0; s < S; s++) if (b->c[s] == ROCK && BORDER[s]) return 1; return 0; }

/* 1 if D (player 0, shown as the elephants) may play m from b */
static int allowed(const Board *b, const Move *m) {
    if ((MASK & R_M1) && m->res == 1) return 0;
    if (m->type == M_PUSH || m->type == M_ENTERPUSH) {
        int d = m->o, s = m->type == M_PUSH ? m->t : m->s, inward = 0, border_rock = 0;
        while (s >= 0 && b->c[s] != EMPTY) {           /* the line in front of the pusher: every piece shifts by one */
            if (b->c[s] == ROCK && BORDER[s]) { border_rock = 1; int nx = STEP[s][d]; if (nx >= 0 && !BORDER[nx]) inward = 1; }
            s = STEP[s][d];
        }
        if ((MASK & R_M2A) && inward) return 0;
        if ((MASK & R_M2B) && border_rock) return 0;
        if ((MASK & R_M4A) && !push_is_simple(b, m)) return 0;
        if ((MASK & R_M4B) && !push_is_simple(b, m) && rock_on_border(b)) return 0;
    }
    return 1;
}

static int gen_role(const Board *b, int role, Move *mv) {
    int n = gen_moves(b, 0, mv);
    if (role == 0 && MASK) {
        int m = 0;
        for (int k = 0; k < n; k++) if (allowed(b, &mv[k])) { if (m != k) mv[m] = mv[k]; m++; }
        n = m;
    }
    return n;
}

static inline uint64_t succ_slot(Move *m, int role) { swap_colours(&m->b); return (uint64_t)(1 - role) * NST + canon_index(m->b.c); }

static void save2(const char *path) {
    char tmp[4096]; snprintf(tmp, sizeof tmp, "%s.tmp", path);
    FILE *f = fopen(tmp, "wb");
    if (!f || fwrite(VAL, sizeof(val_t), 2 * NST, f) != 2 * NST) { fprintf(stderr, "cannot write %s\n", tmp); exit(1); }
    fclose(f); rename(tmp, path);
}

static void solve2(const char *path, int resume) {
    double t0 = now(); int tstart = 1;
    if (!resume) {
        uint64_t valid = 0;
        #pragma omp parallel for schedule(static) reduction(+:valid)
        for (uint64_t i = 0; i < NST; i++) {
            Board b; decode_state(i, b.c);
            if (canon_index(b.c) != i) VAL[i] = VAL[NST + i] = INVALID; else { VAL[i] = VAL[NST + i] = 0; valid++; }
        }
        printf("mask %d: slots %llu per role, valid classes %llu per role (%.1f s)\n", MASK, (unsigned long long)NST, (unsigned long long)valid, now() - t0); fflush(stdout);
        save2(path);
    } else {
        int md = 0;
        for (uint64_t u = 0; u < 2 * NST; u++) if (VAL[u] != 0 && VAL[u] != INVALID && vdepth(VAL[u]) > md) md = vdepth(VAL[u]);
        tstart = md + 1;
        printf("resuming at pass %d\n", tstart); fflush(stdout);
    }
    for (int t = tstart; ; t++) {
        uint64_t nw = 0, nl = 0, bad = 0; double t1 = now();
        #pragma omp parallel for schedule(dynamic, 1024) reduction(+:nw,nl,bad)
        for (uint64_t u = 0; u < 2 * NST; u++) {
            if (VAL[u] != 0) continue;
            int role = u >= NST; uint64_t i = u - (uint64_t)role * NST;
            Board b; decode_state(i, b.c);
            Move mv[MAXMOVES]; int n = gen_role(&b, role, mv);
            if (n == 0) { NOMOVE = 1; continue; }
            int win = 0, allbad = 1, maxbad = 0, bestw = 1 << 30;
            for (int k = 0; k < n; k++) {
                if (mv[k].res == 1) { win = 1; bestw = 1; break; }
                if (mv[k].res == 2) { if (maxbad < 1) maxbad = 1; continue; }
                val_t v = VAL[succ_slot(&mv[k], role)];
                if (v == 0 || vdepth(v) >= t) { allbad = 0; continue; }
                if (!vwin(v)) { win = 1; if (vdepth(v) + 1 < bestw) bestw = vdepth(v) + 1; }
                else if (vdepth(v) + 1 > maxbad) maxbad = vdepth(v) + 1;
            }
            if (win) { VAL[u] = venc(1, bestw); nw++; if (bestw != t) bad++; }
            else if (allbad) { VAL[u] = venc(0, maxbad); nl++; if (maxbad != t) bad++; }
        }
        printf("pass %d: +%llu wins, +%llu losses, anomalies %llu (%.1f s)\n", t, (unsigned long long)nw, (unsigned long long)nl, (unsigned long long)bad, now() - t1); fflush(stdout);
        if (NOMOVE) { fprintf(stderr, "a position leaves D without an allowed move: restriction not supported\n"); exit(3); }
        if (DEPTH_OVERFLOW) { fprintf(stderr, "depth exceeds %d plies\n", MAXDEPTH); exit(2); }
        if (nw + nl == 0) break;
        save2(path);
    }
    printf("solve time %.1f s\n", now() - t0);
}

static void verify2(void) {
    uint64_t errall = 0;
    for (int role = 0; role < 2; role++) {
        uint64_t err = 0, cw = 0, cl = 0, cd = 0, tot = 0, nv = 0; int maxmv = 0, mdw = 0, mdl = 0;
        #pragma omp parallel for schedule(dynamic, 1024) reduction(+:err,cw,cl,cd,tot,nv) reduction(max:maxmv,mdw,mdl)
        for (uint64_t i = 0; i < NST; i++) {
            val_t v0 = VAL[(uint64_t)role * NST + i]; if (v0 == INVALID) continue;
            nv++;
            Board b; decode_state(i, b.c);
            Move mv[MAXMOVES]; int n = gen_role(&b, role, mv);
            tot += n; if (n > maxmv) maxmv = n;
            int immwin = 0, bestl = 1 << 30, hasdraw = 0, maxbad = 0;
            for (int k = 0; k < n; k++) {
                if (mv[k].res == 1) { immwin = 1; continue; }
                if (mv[k].res == 2) { if (maxbad < 1) maxbad = 1; continue; }
                uint64_t j = succ_slot(&mv[k], role);
                if (VAL[j] == INVALID) { err++; continue; }
                val_t v = VAL[j];
                if (v == 0) hasdraw = 1;
                else if (!vwin(v)) { if (vdepth(v) + 1 < bestl) bestl = vdepth(v) + 1; }
                else if (vdepth(v) + 1 > maxbad) maxbad = vdepth(v) + 1;
            }
            if (n == 0) err++;
            if (v0 == 0) { cd++; if (immwin || bestl < (1 << 30) || !hasdraw) err++; }
            else if (vwin(v0)) { cw++; int d = vdepth(v0); if (d > mdw) mdw = d; if (immwin ? d != 1 : d != bestl) err++; }
            else { cl++; int d = vdepth(v0); if (d > mdl) mdl = d; if (immwin || bestl < (1 << 30) || hasdraw || d != maxbad) err++; }
        }
        printf("verify role %d (%s to move): valid %llu  win %llu  loss %llu  draw %llu  errors %llu ; moves mean %.3f max %d ; longest win %d, longest loss %d\n",
               role, role ? "A" : "D", (unsigned long long)nv, (unsigned long long)cw, (unsigned long long)cl, (unsigned long long)cd, (unsigned long long)err,
               (double)tot / nv, maxmv, mdw, mdl);
        errall += err;
    }
    printf("verify: errors %llu\n", (unsigned long long)errall);
}

static val_t move_value2(Move *m, int role) {
    if (m->res == 1) return venc(1, 1);
    if (m->res == 2) return venc(0, 1);
    Move c = *m; val_t v = VAL[succ_slot(&c, role)];
    if (v == 0) return 0;
    return venc(!vwin(v), vdepth(v) + 1);
}

static void query2(int role, const Board *b) {
    char vs[16], out[S + 1]; board_str(b->c, out); val_str(VAL[(uint64_t)role * NST + canon_index(b->c)], vs);
    printf("role %d (%s to move) position %s value %s\n", role, role ? "A" : "D", out, vs);
    Move mv[MAXMOVES]; int n = gen_role(b, role, mv);
    for (int k = 0; k < n; k++) { char lab[64]; move_label(&mv[k], lab); val_str(move_value2(&mv[k], role), vs); printf("  %-22s %s\n", lab, vs); }
}

static void pv2(int role, Board b, int plies) {
    for (int ply = 0; ply < plies; ply++) {
        val_t v = VAL[(uint64_t)role * NST + canon_index(b.c)];
        Move mv[MAXMOVES]; int n = gen_role(&b, role, mv), pick = -1;
        for (int k = 0; k < n && pick < 0; k++) if (move_value2(&mv[k], role) == v) pick = k;
        if (pick < 0) { printf("no move matches the value\n"); return; }
        char lab[64], vs[16], out[S + 1]; move_label(&mv[pick], lab); val_str(v, vs);
        Board shown = mv[pick].b; if (ply & 1) swap_colours(&shown);
        board_str(shown.c, out);
        printf("%3d %s %-6s %-22s %s\n", ply + 1, role ? "A" : "D", vs, lab, mv[pick].res ? (mv[pick].res == 1 ? "(rock out, mover wins)" : "(rock out, mover loses)") : out);
        if (mv[pick].res) return;
        b = mv[pick].b; swap_colours(&b); role = 1 - role;
    }
}

static val_t *FULL;   /* table of siam_solver.c: value under the full rules, side to move shown as the elephants */
static val_t full_move_value(const Move *m) {
    if (m->res == 1) return venc(1, 1);
    if (m->res == 2) return venc(0, 1);
    Board nb = m->b; swap_colours(&nb); val_t v = FULL[canon_index(nb.c)];
    return v == 0 ? 0 : venc(!vwin(v), vdepth(v) + 1);
}
static int vrank(val_t v) { return v == 0 ? 0 : vwin(v) ? 100000 - vdepth(v) : -100000 + vdepth(v); }   /* larger is better for the mover */
static void show_abs(const Board *b, int ply) {   /* rows 5 to 1, elephants uppercase, as on the board */
    Board a = *b; if (ply & 1) swap_colours(&a);
    char out[S + 1]; board_str(a.c, out);
    for (int y = N - 1; y >= 0; y--) { printf("        %d ", y + 1); for (int x = 0; x < N; x++) putchar(out[y * N + x]); printf("\n"); }
    printf("          "); for (int x = 0; x < N; x++) putchar('a' + x); printf("    (%s to move; string %s)\n", (ply & 1) ? "rhinoceroses" : "elephants", out);
}
static void trace(int role, int plies, int guided) {
    Board b; memset(b.c, 0, S); for (int x = 1; x < N - 1; x++) b.c[(N / 2) * N + x] = ROCK;
    printf("restricted game %s, %s moves first (elephants = first player); values for the side to move: restricted | full rules\n",
           role ? "A" : "D", role ? "A" : "D");
    for (int ply = 0; ply < plies; ply++) {
        val_t v = VAL[(uint64_t)role * NST + canon_index(b.c)], fv = FULL[canon_index(b.c)];
        Move all[MAXMOVES], mv[MAXMOVES]; int na = gen_moves(&b, 0, all), n = gen_role(&b, role, mv), pick = -1;
        if (guided && role == 0) {
            int bk = 0, br = 0;   /* best full-rules value first, then the slowest loss of the restricted game */
            for (int k = 0; k < n; k++) {
                int fk = vrank(full_move_value(&mv[k])), rk = vrank(move_value2(&mv[k], role));
                if (pick < 0 || fk > bk || (fk == bk && rk > br)) { pick = k; bk = fk; br = rk; }
            }
        } else for (int k = 0; k < n && pick < 0; k++) if (move_value2(&mv[k], role) == v) pick = k;
        if (pick < 0) { printf("no move matches the value\n"); return; }
        char lab[64], vs[16], fs[16], ms[16]; move_label(&mv[pick], lab); val_str(v, vs); val_str(fv, fs); val_str(full_move_value(&mv[pick]), ms);
        printf("%3d %-12s %s  %-5s | %-5s  %-22s (full rules: %s)%s\n", ply + 1, (ply & 1) ? "rhinoceroses" : "elephants", role ? "A" : "D", vs, fs, lab, ms,
               mv[pick].res ? (mv[pick].res == 1 ? "  rock out, mover wins" : "  rock out, mover loses") : "");
        if (role == 0 && MASK) {
            int ba = -1 << 30, bf = -1 << 30;
            for (int k = 0; k < na; k++) { int r = vrank(full_move_value(&all[k])); if (allowed(&b, &all[k])) { if (r > ba) ba = r; } else if (r > bf) bf = r; }
            if (bf > ba) {
                printf("      forbidden moves better under the full rules:");
                for (int k = 0; k < na; k++) if (!allowed(&b, &all[k]) && vrank(full_move_value(&all[k])) > ba) { move_label(&all[k], lab); val_str(full_move_value(&all[k]), ms); printf(" %s (%s)", lab, ms); }
                printf("\n");
                if (ba < 0 && bf >= 0) { printf("      PIVOT: under the full rules every allowed move of D loses, a forbidden move does not\n"); show_abs(&b, ply); if (guided) return; }
            }
        }
        if (mv[pick].res) return;
        b = mv[pick].b; swap_colours(&b); role = 1 - role;
    }
}

int main(int argc, char **argv) {
    init_all(); init_rocks();
    if (argc < 3 || (MASK = parse_mask(argv[1])) < 0) { fprintf(stderr, "usage: see the header of siam_asym.c\n"); return 1; }
    const char *cmd = argv[2];
    if (!strcmp(cmd, "count")) { printf("N=%d NROCKS=%d K=%d slots per role %llu\n", N, NROCKS, K, (unsigned long long)NST); return 0; }
    if (!strcmp(cmd, "dump")) {
        Board b; if (argc < 4 || parse_board(argv[3], b.c)) { printf("bad board\n"); return 1; }
        Move mv[MAXMOVES]; int n = gen_role(&b, 0, mv);
        for (int k = 0; k < n; k++) { char out[S + 1]; if (mv[k].res) printf("END %d\n", mv[k].res == 1 ? 0 : 1); else { board_str(mv[k].b.c, out); printf("%s\n", out); } }
        return 0;
    }
    if (!strcmp(cmd, "nomove")) {
        uint64_t none = 0, valid = 0;
        #pragma omp parallel for schedule(dynamic, 4096) reduction(+:none,valid)
        for (uint64_t i = 0; i < NST; i++) {
            Board b; decode_state(i, b.c);
            if (canon_index(b.c) != i) continue;
            valid++; Move mv[MAXMOVES]; if (gen_role(&b, 0, mv) == 0) none++;
        }
        printf("nomove mask %s: %llu positions with D to move, %llu without an allowed move\n", argv[1], (unsigned long long)valid, (unsigned long long)none);
        return none ? 1 : 0;
    }
    if (argc < 4) { fprintf(stderr, "missing table\n"); return 1; }
    VAL = malloc(2 * NST * sizeof(val_t));
    if (!VAL) { fprintf(stderr, "out of memory\n"); return 1; }
    if (!strcmp(cmd, "solve") && !(argc > 4 && !strcmp(argv[4], "resume"))) { solve2(argv[3], 0); save2(argv[3]); return 0; }
    FILE *f = fopen(argv[3], "rb"); if (!f || fread(VAL, sizeof(val_t), 2 * NST, f) != 2 * NST) { fprintf(stderr, "cannot read table\n"); return 1; } fclose(f);
    if (!strcmp(cmd, "solve")) { solve2(argv[3], 1); save2(argv[3]); return 0; }
    if (!strcmp(cmd, "verify")) { verify2(); return NOMOVE; }
    if (!strcmp(cmd, "init")) {
        Board b0; memset(b0.c, 0, S); for (int x = 1; x < N - 1; x++) b0.c[(N / 2) * N + x] = ROCK;
        for (int role = 0; role < 2; role++) query2(role, &b0);
        return 0;
    }
    if (!strcmp(cmd, "query") && argc > 5) { Board b; if (parse_board(argv[5], b.c)) { printf("bad board\n"); return 1; } query2(atoi(argv[4]), &b); return 0; }
    if (!strcmp(cmd, "pv") && argc > 5) { Board b; if (parse_board(argv[5], b.c)) { printf("bad board\n"); return 1; } pv2(atoi(argv[4]), b, argc > 6 ? atoi(argv[6]) : 200); return 0; }
    if ((!strcmp(cmd, "trace") || !strcmp(cmd, "pivot")) && argc > 5) {
        FULL = malloc(NST * sizeof(val_t)); FILE *g = fopen(argv[4], "rb");
        if (!FULL || !g || fread(FULL, sizeof(val_t), NST, g) != NST) { fprintf(stderr, "cannot read the full-rules table\n"); return 1; } fclose(g);
        trace(atoi(argv[5]), argc > 6 ? atoi(argv[6]) : 300, !strcmp(cmd, "pivot")); return 0;
    }
    if (!strcmp(cmd, "list")) {
        for (uint64_t u = 0; u < 2 * NST; u++) {
            if (VAL[u] == INVALID) continue;
            Board b; decode_state(u % NST, b.c); char out[S + 1], vs[16]; board_str(b.c, out); val_str(VAL[u], vs);
            printf("%d %s %s\n", (int)(u / NST), out, vs);
        }
        return 0;
    }
    fprintf(stderr, "unknown command %s\n", cmd); return 1;
}
