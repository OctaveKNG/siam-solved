/* siam_solver.c -- exhaustive retrograde analysis of Siam (Didier Dhorbait, Ferti 2005)
 * on an N x N board with NROCKS rocks and at most K animals per side.
 * Rules: see python/siam_rules.py (reference implementation, same conventions).
 *
 * State = board with the side to move always shown as the elephants (colours are swapped after
 * each move), reduced by the 8 symmetries of the square: the rock set is mapped to the least rank
 * of its orbit, then the animals to the least index among the symmetries achieving it.
 * Value table: one uint16 per slot. 0 = draw (unknown while solving), 0xFFFF = unused slot,
 * otherwise (depth << 1) | win: depth = plies until a rock leaves the board under optimal play
 * (winner fastest, loser slowest), win = 1 if the side to move wins.
 *
 *
 * Build: gcc -O3 -march=native -fopenmp -DN=5 -DNROCKS=3 -DK=1 siam_solver.c -o siam_n5k1
 *   -DN, -DNROCKS, -DK   board size, number of rocks (n-2 in Siam(n,k)), animals per side
 *   -DVAL8               one byte per slot instead of two (depths up to 126 plies; exit code 2 beyond)
 *   -DSIMPLE_PUSH        rule ablation: only simple pushes, for both players (see push_is_simple)
 *   -DNO_ENTER_PUSH      rule ablation: no entry onto an occupied border square, for both players
 *   -DNO_MAIN            to #include this file from another program (siam_inv.c, siam_reach.c)
 *
 * Usage: solve TABLE [resume]         solve, saving the table after every pass
 *        verify TABLE                 recompute every value and depth from the successors
 *        query TABLE BOARD            value of BOARD and of each of its moves
 *        pv TABLE BOARD PLIES         an optimal line from BOARD
 *        find TABLE VALUE COUNT       positions of a given value (W31, L30, D)
 *        sample TABLE COUNT SEED      random positions with their values (input of crosscheck.py)
 *        dump BOARD PLAYER            successors of BOARD for PLAYER (0 elephants, 1 rhinos)
 *        selftest COUNT SEED [all]    indexing checks on random boards ([all]: count valid slots)
 *        bench COUNT SEED             cost of evaluating one position
 *        count                        number of slots
 * BOARD = N*N chars, square s = y*N + x (row 1 first, column a first): '.' empty, '#' rock,
 *         N E S W elephant facing north/east/south/west, n e s w rhino. In query and pv the side
 *         to move is shown as the elephants (uppercase).
 */
#include <stdio.h>
#include <stdlib.h>
#include <stdint.h>
#include <string.h>
#include <time.h>
#ifdef _OPENMP
#include <omp.h>
#endif
#ifndef N
#define N 5
#endif
#ifndef NROCKS
#define NROCKS 3
#endif
#ifndef K
#define K 1
#endif
#define S (N*N)
#define F (S-NROCKS)
#define EMPTY 0
#define ROCK 1
#ifdef VAL8
typedef uint8_t val_t;            /* 1 byte per slot: depths up to 126 plies */
#define INVALID 0xFFu
#define MAXDEPTH 126
#else
typedef uint16_t val_t;
#define INVALID 0xFFFFu
#define MAXDEPTH 32766
#endif
#define MAXMOVES 256

static inline int is_animal(int c){ return c >= 2; }
static inline int owner(int c){ return (c - 2) >> 2; }
static inline int orient(int c){ return (c - 2) & 3; }
static inline int animal(int p, int o){ return 2 + 4 * p + o; }

static const int DX[4] = {0, 1, 0, -1}, DY[4] = {1, 0, -1, 0};      /* N E S W */
static int STEP[S][4], BORDER[S], PERM[8][S], OMAP[8][4];
static uint64_t BIN[64][64], POW4[2 * K + 1];
static uint64_t NRS, *RS_CANON; static uint8_t *RS_GMASK; static int32_t *ORB_OF_RANK;
static int NORB; static uint32_t *ORB_MASK; static int (*ORB_FREE)[F];
static uint64_t OFF[K + 1][K + 1], BLK[K + 1][K + 1], A_TOTAL, NST;
static val_t *VAL;
static int DEPTH_OVERFLOW = 0;

typedef struct { uint8_t c[S]; } Board;
typedef struct { int8_t res, type, s, t, o; Board b; } Move;   /* res: 0 board, 1 mover wins, 2 mover loses */
enum { M_ENTER, M_ENTERPUSH, M_MOVE, M_ROTATE, M_EXIT, M_PUSH };

static void init_all(void) {
    for (int s = 0; s < S; s++) {
        int x = s % N, y = s / N;
        BORDER[s] = (x == 0 || y == 0 || x == N - 1 || y == N - 1);
        for (int d = 0; d < 4; d++) {
            int X = x + DX[d], Y = y + DY[d];
            STEP[s][d] = (X >= 0 && X < N && Y >= 0 && Y < N) ? Y * N + X : -1;
        }
    }
    for (int i = 0; i < 64; i++) { BIN[i][0] = 1; for (int j = 1; j <= i; j++) BIN[i][j] = BIN[i-1][j-1] + BIN[i-1][j]; }
    POW4[0] = 1; for (int i = 1; i <= 2 * K; i++) POW4[i] = POW4[i - 1] * 4;
    static const int M[8][4] = {{1,0,0,1},{0,-1,1,0},{-1,0,0,-1},{0,1,-1,0},{-1,0,0,1},{1,0,0,-1},{0,1,1,0},{0,-1,-1,0}};
    for (int g = 0; g < 8; g++) {
        for (int s = 0; s < S; s++) {
            int cx = 2 * (s % N) - (N - 1), cy = 2 * (s / N) - (N - 1);
            int nx = M[g][0] * cx + M[g][1] * cy, ny = M[g][2] * cx + M[g][3] * cy;
            PERM[g][s] = ((ny + N - 1) / 2) * N + (nx + N - 1) / 2;
        }
        for (int o = 0; o < 4; o++) {
            int vx = M[g][0] * DX[o] + M[g][1] * DY[o], vy = M[g][2] * DX[o] + M[g][3] * DY[o];
            for (int o2 = 0; o2 < 4; o2++) if (DX[o2] == vx && DY[o2] == vy) OMAP[g][o] = o2;
        }
    }
}

static inline uint64_t colex_rank(const int *a, int m) { uint64_t r = 0; for (int i = 0; i < m; i++) r += BIN[a[i]][i + 1]; return r; }
static inline void colex_unrank(uint64_t r, int m, int *a) {
    for (int i = m; i >= 1; i--) { int c = i - 1; while (BIN[c + 1][i] <= r) c++; a[i - 1] = c; r -= BIN[c][i]; }
}

static void init_rocks(void) {
    NRS = BIN[S][NROCKS];
    RS_CANON = malloc(NRS * sizeof(uint64_t)); RS_GMASK = malloc(NRS); ORB_OF_RANK = malloc(NRS * sizeof(int32_t));
    for (uint64_t r = 0; r < NRS; r++) {
        int a[NROCKS]; colex_unrank(r, NROCKS, a);
        uint64_t best = UINT64_MAX; uint8_t gm = 0;
        for (int g = 0; g < 8; g++) {
            int b[NROCKS];
            for (int i = 0; i < NROCKS; i++) b[i] = PERM[g][a[i]];
            for (int i = 1; i < NROCKS; i++) { int v = b[i], j = i - 1; while (j >= 0 && b[j] > v) { b[j + 1] = b[j]; j--; } b[j + 1] = v; }
            uint64_t rr = colex_rank(b, NROCKS);
            if (rr < best) { best = rr; gm = (uint8_t)(1u << g); } else if (rr == best) gm |= (uint8_t)(1u << g);
        }
        RS_CANON[r] = best; RS_GMASK[r] = gm;
    }
    NORB = 0;
    for (uint64_t r = 0; r < NRS; r++) ORB_OF_RANK[r] = (RS_CANON[r] == r) ? NORB++ : -1;
    ORB_MASK = malloc(NORB * sizeof(uint32_t)); ORB_FREE = malloc(sizeof(int) * F * NORB);
    for (uint64_t r = 0; r < NRS; r++) if (ORB_OF_RANK[r] >= 0) {
        int id = ORB_OF_RANK[r], a[NROCKS]; colex_unrank(r, NROCKS, a);
        uint32_t m = 0; for (int i = 0; i < NROCKS; i++) m |= 1u << a[i];
        ORB_MASK[id] = m;
        int f = 0; for (int s = 0; s < S; s++) if (!(m >> s & 1u)) ORB_FREE[id][f++] = s;
    }
    uint64_t acc = 0;
    for (int e = 0; e <= K; e++) for (int r = 0; r <= K; r++) {
        BLK[e][r] = BIN[F][e] * BIN[F - e][r] * POW4[e + r]; OFF[e][r] = acc; acc += BLK[e][r];
    }
    A_TOTAL = acc; NST = (uint64_t)NORB * A_TOTAL;
}

/* index of the animal configuration of `cell` relative to the rock mask `rm` */
static inline uint64_t encode_animals(const uint8_t *cell, uint32_t rm) {
    int ef[K + 1], eo[K + 1], rf[K + 1], ro[K + 1], ne = 0, nr = 0;
    for (int s = 0; s < S; s++) {
        int c = cell[s]; if (c < 2) continue;
        int fi = s - __builtin_popcount(rm & ((1u << s) - 1u));
        if (owner(c) == 0) { if (ne >= K) return UINT64_MAX; ef[ne] = fi; eo[ne] = orient(c); ne++; }
        else { if (nr >= K) return UINT64_MAX; rf[nr] = fi; ro[nr] = orient(c); nr++; }
    }
    uint64_t rankE = colex_rank(ef, ne), rankR = 0;
    for (int j = 0; j < nr; j++) { int red = rf[j]; for (int i = 0; i < ne; i++) if (ef[i] < rf[j]) red--; rankR += BIN[red][j + 1]; }
    uint64_t oc = 0;
    for (int i = 0; i < ne; i++) oc = oc * 4 + (uint64_t)eo[i];
    for (int j = 0; j < nr; j++) oc = oc * 4 + (uint64_t)ro[j];
    return OFF[ne][nr] + (rankE * BIN[F - ne][nr] + rankR) * POW4[ne + nr] + oc;
}

static void decode_state(uint64_t idx, uint8_t *cell) {
    uint64_t id = idx / A_TOTAL, a = idx % A_TOTAL;
    uint32_t rm = ORB_MASK[id];
    for (int s = 0; s < S; s++) cell[s] = (rm >> s & 1u) ? ROCK : EMPTY;
    int ne = 0, nr = 0;
    for (int e = 0; e <= K; e++) for (int r = 0; r <= K; r++) if (a >= OFF[e][r] && a < OFF[e][r] + BLK[e][r]) { ne = e; nr = r; }
    uint64_t w = a - OFF[ne][nr], oc = w % POW4[ne + nr]; w /= POW4[ne + nr];
    uint64_t cR = BIN[F - ne][nr], rankR = w % cR, rankE = w / cR;
    int ef[K + 1], red[K + 1], rf[K + 1], eo[K + 1], ro[K + 1];
    colex_unrank(rankE, ne, ef); colex_unrank(rankR, nr, red);
    for (int j = 0; j < nr; j++) {
        int cnt = -1;
        for (int fi = 0; fi < F; fi++) {
            int used = 0; for (int i = 0; i < ne; i++) if (ef[i] == fi) used = 1;
            if (used) continue;
            if (++cnt == red[j]) { rf[j] = fi; break; }
        }
    }
    for (int j = nr - 1; j >= 0; j--) { ro[j] = (int)(oc % 4); oc /= 4; }
    for (int i = ne - 1; i >= 0; i--) { eo[i] = (int)(oc % 4); oc /= 4; }
    for (int i = 0; i < ne; i++) cell[ORB_FREE[id][ef[i]]] = (uint8_t)animal(0, eo[i]);
    for (int j = 0; j < nr; j++) cell[ORB_FREE[id][rf[j]]] = (uint8_t)animal(1, ro[j]);
}

static inline uint64_t canon_index(const uint8_t *cell) {
    int rs[NROCKS], nrk = 0;
    for (int s = 0; s < S; s++) if (cell[s] == ROCK) { if (nrk >= NROCKS) return UINT64_MAX; rs[nrk++] = s; }
    if (nrk != NROCKS) return UINT64_MAX;
    uint64_t r = colex_rank(rs, NROCKS);
    int id = ORB_OF_RANK[RS_CANON[r]]; uint32_t cm = ORB_MASK[id]; uint8_t gm = RS_GMASK[r];
    uint64_t best = UINT64_MAX;
    for (int g = 0; g < 8; g++) if (gm >> g & 1u) {
        uint8_t t[S]; memset(t, 0, S);
        for (int s = 0; s < S; s++) { int c = cell[s]; if (c >= 2) t[PERM[g][s]] = (uint8_t)animal(owner(c), OMAP[g][orient(c)]); }
        uint64_t a = encode_animals(t, cm);
        if (a < best) best = a;
    }
    if (best == UINT64_MAX) return UINT64_MAX;
    return (uint64_t)id * A_TOTAL + best;
}

static inline void swap_colours(Board *b) { for (int s = 0; s < S; s++) { int c = b->c[s]; if (c >= 2) b->c[s] = (uint8_t)(c < 6 ? c + 4 : c - 4); } }

/* pusher (an animal facing d) arrives on start; returns -1 illegal, 0 done, 1 mover wins, 2 mover loses */
static int do_push(Board *b, int start, int d, int pusher, int from, int mover) {
    int line[S], len = 0, sq = start;
    while (sq >= 0 && b->c[sq] != EMPTY) { line[len++] = sq; sq = STEP[sq][d]; }
    int od = (d + 2) & 3, fw = 1, bw = 0, rocks = 0;
    for (int i = 0; i < len; i++) {
        int c = b->c[line[i]];
        if (c == ROCK) rocks++; else if (orient(c) == d) fw++; else if (orient(c) == od) bw++;
    }
    int net = fw - bw;
    if (net < 1 || net < rocks) return -1;
    if (sq < 0) {
        if (b->c[line[len - 1]] == ROCK) {
            int w = owner(pusher);
            for (int i = len - 2; i >= 0; i--) { int c = b->c[line[i]]; if (c != ROCK && orient(c) == d) { w = owner(c); break; } }
            return w == mover ? 1 : 2;
        }
    } else b->c[sq] = b->c[line[len - 1]];
    for (int i = len - 1; i >= 1; i--) b->c[line[i]] = b->c[line[i - 1]];
    b->c[start] = (uint8_t)pusher;
    if (from >= 0) b->c[from] = EMPTY;
    return 0;
}

/* A push is "simple" if its line holds at most one rock and no animal facing the pusher: the pusher
 * alone, with force 1, could make it. With -DSIMPLE_PUSH, only simple pushes are generated, for both
 * players (the variant used to test whether a second animal ever serves to push against resistance). */
static int push_is_simple(const Board *b, const Move *m) {
    if (m->type != M_PUSH && m->type != M_ENTERPUSH) return 1;
    int d = m->o, opp = (d + 2) & 3, rocks = 0;
    int s = m->type == M_PUSH ? m->t : m->s;          /* first square of the line in front of the pusher */
    while (s >= 0 && b->c[s] != EMPTY) {
        int c = b->c[s];
        if (c == ROCK) rocks++; else if (orient(c) == opp) return 0;
        s = STEP[s][d];
    }
    return rocks <= 1;
}
/* -DNO_ENTER_PUSH: no player may enter onto an occupied border square (entries onto empty squares stay legal). */
#ifdef NO_ENTER_PUSH
#define KEEP_ENTERPUSH 0
#else
#define KEEP_ENTERPUSH 1
#endif
#ifdef SIMPLE_PUSH
#define KEEP_PUSH(b, m) push_is_simple(b, m)
#else
#define KEEP_PUSH(b, m) 1
#endif

static int gen_moves(const Board *b, int p, Move *mv) {
    int n = 0, mine = 0;
    for (int s = 0; s < S; s++) if (is_animal(b->c[s]) && owner(b->c[s]) == p) mine++;
    if (mine < K) for (int s = 0; s < S; s++) {
        if (!BORDER[s]) continue;
        if (b->c[s] == EMPTY) {
            for (int o = 0; o < 4; o++) { Move *m = &mv[n++]; m->res = 0; m->type = M_ENTER; m->s = s; m->t = s; m->o = o; m->b = *b; m->b.c[s] = (uint8_t)animal(p, o); }
        } else for (int d = 0; d < 4; d++) {
            if (STEP[s][(d + 2) & 3] >= 0) continue;
            Move *m = &mv[n]; m->b = *b;
            int r = do_push(&m->b, s, d, animal(p, d), -1, p);
            if (r < 0) continue;
            m->res = r; m->type = M_ENTERPUSH; m->s = s; m->t = s; m->o = d; if (KEEP_ENTERPUSH && KEEP_PUSH(b, m)) n++;
        }
    }
    for (int s = 0; s < S; s++) {
        int c = b->c[s];
        if (!is_animal(c) || owner(c) != p) continue;
        int o = orient(c);
        for (int u = 0; u < 4; u++) {
            int t = STEP[s][u];
            if (t < 0 || b->c[t] != EMPTY) continue;
            for (int o2 = 0; o2 < 4; o2++) { Move *m = &mv[n++]; m->res = 0; m->type = M_MOVE; m->s = s; m->t = t; m->o = o2; m->b = *b; m->b.c[s] = EMPTY; m->b.c[t] = (uint8_t)animal(p, o2); }
        }
        for (int o2 = 0; o2 < 4; o2++) if (o2 != o) { Move *m = &mv[n++]; m->res = 0; m->type = M_ROTATE; m->s = s; m->t = s; m->o = o2; m->b = *b; m->b.c[s] = (uint8_t)animal(p, o2); }
        if (BORDER[s]) { Move *m = &mv[n++]; m->res = 0; m->type = M_EXIT; m->s = s; m->t = s; m->o = o; m->b = *b; m->b.c[s] = EMPTY; }
        int t = STEP[s][o];
        if (t >= 0 && b->c[t] != EMPTY) {
            Move *m = &mv[n]; m->b = *b;
            int r = do_push(&m->b, t, o, c, s, p);
            if (r >= 0) { m->res = r; m->type = M_PUSH; m->s = s; m->t = t; m->o = o; if (KEEP_PUSH(b, m)) n++; }
        }
    }
    return n;
}

static inline int vdepth(val_t v) { return v >> 1; }
static inline int vwin(val_t v) { return v & 1; }
static inline val_t venc(int win, int d) { if (d > MAXDEPTH) { DEPTH_OVERFLOW = 1; d = MAXDEPTH; } return (val_t)((d << 1) | win); }

static const char ECH[4] = {'N','E','S','W'}, RCH[4] = {'n','e','s','w'};
static void board_str(const uint8_t *c, char *out) {
    for (int s = 0; s < S; s++) { int v = c[s]; out[s] = v == EMPTY ? '.' : v == ROCK ? '#' : owner(v) == 0 ? ECH[orient(v)] : RCH[orient(v)]; }
    out[S] = 0;
}
static int parse_board(const char *str, uint8_t *c) {
    if ((int)strlen(str) != S) return -1;
    for (int s = 0; s < S; s++) {
        char ch = str[s]; const char *p;
        if (ch == '.') c[s] = EMPTY; else if (ch == '#') c[s] = ROCK;
        else if ((p = memchr(ECH, ch, 4))) c[s] = (uint8_t)animal(0, (int)(p - ECH));
        else if ((p = memchr(RCH, ch, 4))) c[s] = (uint8_t)animal(1, (int)(p - RCH));
        else return -1;
    }
    return 0;
}
static void move_label(const Move *m, char *out) {
    const char *D = "NESW"; char a[3] = {(char)('a' + m->s % N), (char)('1' + m->s / N), 0}, c[3] = {(char)('a' + m->t % N), (char)('1' + m->t / N), 0};
    switch (m->type) {
        case M_ENTER: sprintf(out, "enter %s %c", a, D[(int)m->o]); break;
        case M_ENTERPUSH: sprintf(out, "enter-push %s %c", a, D[(int)m->o]); break;
        case M_MOVE: sprintf(out, "move %s-%s %c", a, c, D[(int)m->o]); break;
        case M_ROTATE: sprintf(out, "rotate %s %c", a, D[(int)m->o]); break;
        case M_EXIT: sprintf(out, "exit %s", a); break;
        default: sprintf(out, "push %s %c", a, D[(int)m->o]); break;
    }
}
static void val_str(val_t v, char *o) { if (v == 0) strcpy(o, "D"); else if (v == INVALID) strcpy(o, "X"); else sprintf(o, "%c%d", vwin(v) ? 'W' : 'L', vdepth(v)); }
/* value of a move for the mover, as a table code */
static val_t move_value(Move *m) {
    if (m->res == 1) return venc(1, 1);
    if (m->res == 2) return venc(0, 1);
    Board nb = m->b; swap_colours(&nb);
    val_t v = VAL[canon_index(nb.c)];
    if (v == 0) return 0;
    return venc(!vwin(v), vdepth(v) + 1);
}

static double now(void) { struct timespec ts; clock_gettime(CLOCK_MONOTONIC, &ts); return ts.tv_sec + ts.tv_nsec * 1e-9; }

static void save_table(const char *path) {
    char tmp[4096]; snprintf(tmp, sizeof tmp, "%s.tmp", path);
    FILE *f = fopen(tmp, "wb");
    if (!f || fwrite(VAL, sizeof(val_t), NST, f) != NST) { fprintf(stderr, "cannot write %s\n", tmp); exit(1); }
    fclose(f); rename(tmp, path);
}

/* Jacobi passes: pass t settles exactly the positions whose value is reached in t plies.
   With `resume`, VAL already holds the table saved after some pass; solving restarts after it. */
static void solve(const char *path, int resume) {
    double t0 = now(); int tstart = 1;
    if (!resume) {
        uint64_t valid = 0;
        #pragma omp parallel for schedule(static) reduction(+:valid)
        for (uint64_t i = 0; i < NST; i++) {
            Board b; decode_state(i, b.c);
            if (canon_index(b.c) != i) VAL[i] = INVALID; else { VAL[i] = 0; valid++; }
        }
        printf("slots %llu, valid classes %llu (%.1f s)\n", (unsigned long long)NST, (unsigned long long)valid, now() - t0); fflush(stdout);
        save_table(path);
    } else {
        int md = 0;
        for (uint64_t i = 0; i < NST; i++) if (VAL[i] != 0 && VAL[i] != INVALID && vdepth(VAL[i]) > md) md = vdepth(VAL[i]);
        tstart = md + 1;
        printf("resuming at pass %d\n", tstart); fflush(stdout);
    }
    for (int t = tstart; ; t++) {
        uint64_t nw = 0, nl = 0, bad = 0; double t1 = now();
        #pragma omp parallel for schedule(dynamic, 1024) reduction(+:nw,nl,bad)
        for (uint64_t i = 0; i < NST; i++) {
            if (VAL[i] != 0) continue;
            Board b; decode_state(i, b.c);
            Move mv[MAXMOVES]; int n = gen_moves(&b, 0, mv);
            int win = 0, allbad = 1, maxbad = 0, bestw = 1 << 30;
            for (int k = 0; k < n; k++) {
                if (mv[k].res == 1) { win = 1; bestw = 1; break; }
                if (mv[k].res == 2) { if (maxbad < 1) maxbad = 1; continue; }
                swap_colours(&mv[k].b);
                val_t v = VAL[canon_index(mv[k].b.c)];
                if (v == 0 || vdepth(v) >= t) { allbad = 0; continue; }
                if (!vwin(v)) { win = 1; if (vdepth(v) + 1 < bestw) bestw = vdepth(v) + 1; }
                else if (vdepth(v) + 1 > maxbad) maxbad = vdepth(v) + 1;
            }
            if (n == 0) bad++;
            if (win) { VAL[i] = venc(1, bestw); nw++; if (bestw != t) bad++; }
            else if (allbad) { VAL[i] = venc(0, maxbad); nl++; if (maxbad != t) bad++; }
        }
        printf("pass %d: +%llu wins, +%llu losses, anomalies %llu (%.1f s)\n", t, (unsigned long long)nw, (unsigned long long)nl, (unsigned long long)bad, now() - t1); fflush(stdout);
        if (DEPTH_OVERFLOW) { fprintf(stderr, "depth exceeds %d plies: rebuild without -DVAL8\n", MAXDEPTH); exit(2); }
        if (nw + nl == 0) break;
        save_table(path);
    }
    printf("solve time %.1f s\n", now() - t0);
}

static void verify(void) {
    uint64_t err = 0, cw = 0, cl = 0, cd = 0, tot = 0, nv = 0; int maxmv = 0, mdw = 0, mdl = 0;
    #pragma omp parallel for schedule(dynamic, 1024) reduction(+:err,cw,cl,cd,tot,nv) reduction(max:maxmv,mdw,mdl)
    for (uint64_t i = 0; i < NST; i++) {
        val_t v0 = VAL[i]; if (v0 == INVALID) continue;
        nv++;
        Board b; decode_state(i, b.c);
        Move mv[MAXMOVES]; int n = gen_moves(&b, 0, mv);
        tot += n; if (n > maxmv) maxmv = n;
        int immwin = 0, bestl = 1 << 30, hasdraw = 0, maxbad = 0;
        for (int k = 0; k < n; k++) {
            if (mv[k].res == 1) { immwin = 1; continue; }
            if (mv[k].res == 2) { if (maxbad < 1) maxbad = 1; continue; }
            swap_colours(&mv[k].b);
            uint64_t j = canon_index(mv[k].b.c);
            if (j >= NST || VAL[j] == INVALID) { err++; continue; }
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
    printf("verify: valid %llu  win %llu  loss %llu  draw %llu  errors %llu\n", (unsigned long long)nv, (unsigned long long)cw, (unsigned long long)cl, (unsigned long long)cd, (unsigned long long)err);
    printf("moves per position: mean %.3f max %d ; longest win %d plies, longest loss %d plies\n", (double)tot / nv, maxmv, mdw, mdl);
    uint64_t hw[1024] = {0}, hl[1024] = {0};
    for (uint64_t i = 0; i < NST; i++) { val_t v = VAL[i]; if (v == 0 || v == INVALID) continue; int d = vdepth(v); if (d < 1024) { if (vwin(v)) hw[d]++; else hl[d]++; } }
    printf("depth histogram (depth: wins losses)\n");
    for (int d = 1; d < 1024; d++) if (hw[d] || hl[d]) printf("%d: %llu %llu\n", d, (unsigned long long)hw[d], (unsigned long long)hl[d]);
}

static void query(const char *bs) {
    Board b; if (parse_board(bs, b.c)) { printf("bad board\n"); return; }
    uint64_t i = canon_index(b.c); char vs[16]; val_str(VAL[i], vs);
    printf("position %s  index %llu  value %s\n", bs, (unsigned long long)i, vs);
    Move mv[MAXMOVES]; int n = gen_moves(&b, 0, mv);
    for (int k = 0; k < n; k++) { char lab[64]; move_label(&mv[k], lab); val_str(move_value(&mv[k]), vs); printf("  %-22s %s\n", lab, vs); }
}

static void pv(const char *bs, int plies) {
    Board b; if (parse_board(bs, b.c)) { printf("bad board\n"); return; }
    for (int ply = 0; ply < plies; ply++) {
        val_t v = VAL[canon_index(b.c)];
        Move mv[MAXMOVES]; int n = gen_moves(&b, 0, mv), pick = -1;
        for (int k = 0; k < n && pick < 0; k++) if (move_value(&mv[k]) == v) pick = k;
        if (pick < 0) { printf("no move matches the value\n"); return; }
        char lab[64], vs[16], out[S + 1]; move_label(&mv[pick], lab); val_str(v, vs);
        Board shown = mv[pick].b; if (ply & 1) swap_colours(&shown);
        board_str(shown.c, out);
        printf("%3d %-8s %-6s %-22s %s\n", ply + 1, (ply & 1) ? "rhinos" : "elephants", vs, lab, mv[pick].res ? (mv[pick].res == 1 ? "(rock out, mover wins)" : "(rock out, mover loses)") : out);
        if (mv[pick].res) return;
        b = mv[pick].b; swap_colours(&b);
    }
}

static uint64_t rng_state;
static inline uint64_t rnd(void) { rng_state ^= rng_state >> 12; rng_state ^= rng_state << 25; rng_state ^= rng_state >> 27; return rng_state * 2685821657736338717ULL; }

static void random_board(Board *b) {
    memset(b->c, 0, S);
    int placed = 0; while (placed < NROCKS) { int s = (int)(rnd() % S); if (b->c[s] == EMPTY) { b->c[s] = ROCK; placed++; } }
    int free_sq = F;   /* on crowded boards (2K > F, e.g. Siam(3,5)) never ask for more animals than free squares */
    for (int p = 0; p < 2; p++) { int cnt = (int)(rnd() % (K + 1)); if (cnt > free_sq) cnt = free_sq; free_sq -= cnt; while (cnt > 0) { int s = (int)(rnd() % S); if (b->c[s] == EMPTY) { b->c[s] = (uint8_t)animal(p, (int)(rnd() % 4)); cnt--; } } }
}

#ifndef NO_MAIN
int main(int argc, char **argv) {
    init_all(); init_rocks();
    if (argc < 2) { fprintf(stderr, "usage, see header\n"); return 1; }
    const char *cmd = argv[1];
    if (!strcmp(cmd, "count")) {
        printf("N=%d NROCKS=%d K=%d rock-orbits=%d A_TOTAL=%llu slots=%llu\n", N, NROCKS, K, NORB, (unsigned long long)A_TOTAL, (unsigned long long)NST);
        return 0;
    }
    if (!strcmp(cmd, "dump")) {
        Board b; if (parse_board(argv[2], b.c)) { printf("bad board\n"); return 1; }
        Move mv[MAXMOVES]; int n = gen_moves(&b, atoi(argv[3]), mv);
        for (int k = 0; k < n; k++) { char out[S + 1]; if (mv[k].res) printf("END %d\n", mv[k].res == 1 ? atoi(argv[3]) : 1 - atoi(argv[3])); else { board_str(mv[k].b.c, out); printf("%s\n", out); } }
        return 0;
    }
    if (!strcmp(cmd, "selftest")) {
        long cnt = atol(argv[2]); rng_state = (uint64_t)atoll(argv[3]) * 0x9E3779B97F4A7C15ULL + 1;
        long e1 = 0, e2 = 0, e3 = 0;
        for (long it = 0; it < cnt; it++) {
            Board b; random_board(&b);
            uint64_t c = canon_index(b.c);
            if (c >= NST) { e1++; continue; }
            Board d; decode_state(c, d.c);
            if (canon_index(d.c) != c) e2++;
            int g = (int)(rnd() % 8); Board t; memset(t.c, 0, S);
            for (int s = 0; s < S; s++) { int v = b.c[s]; t.c[PERM[g][s]] = (uint8_t)(v < 2 ? v : animal(owner(v), OMAP[g][orient(v)])); }
            if (canon_index(t.c) != c) e3++;
        }
        uint64_t valid = 0;
        if (argc > 4) {
        #pragma omp parallel for schedule(static) reduction(+:valid)
        for (uint64_t i = 0; i < NST; i++) { Board b; decode_state(i, b.c); if (canon_index(b.c) == i) valid++; }
        }
        printf("selftest: out-of-range %ld, decode-roundtrip %ld, symmetry-invariance %ld ; valid slots %llu of %llu\n", e1, e2, e3, (unsigned long long)valid, (unsigned long long)NST);
        return 0;
    }
    if (!strcmp(cmd, "bench")) {   /* bench COUNT SEED: cost of evaluating one position */
        long cnt = atol(argv[2]); rng_state = (uint64_t)atoll(argv[3]) * 0x9E3779B97F4A7C15ULL + 1;
        double t0 = now(); long nv = 0, nm = 0; uint64_t sink = 0;
        while (nv < cnt) {
            uint64_t i = rnd() % NST; Board b; decode_state(i, b.c);
            if (canon_index(b.c) != i) continue;
            Move mv[MAXMOVES]; int n = gen_moves(&b, 0, mv); nm += n; nv++;
            for (int k = 0; k < n; k++) if (!mv[k].res) { swap_colours(&mv[k].b); sink += canon_index(mv[k].b.c); }
        }
        double dt = now() - t0;
        printf("bench: %ld positions, %.2f moves each, %.3f us per position (1 thread), checksum %llu\n", nv, (double)nm / nv, dt / nv * 1e6, (unsigned long long)(sink & 0xFFFF));
        return 0;
    }
    if (argc < 3) { fprintf(stderr, "missing table\n"); return 1; }
    VAL = malloc(NST * sizeof(val_t));
    if (!VAL) { fprintf(stderr, "out of memory\n"); return 1; }
    if (!strcmp(cmd, "solve") && !(argc > 3 && !strcmp(argv[3], "resume"))) {
        solve(argv[2], 0);
        save_table(argv[2]);
        return 0;
    }
    FILE *f = fopen(argv[2], "rb"); if (!f || fread(VAL, sizeof(val_t), NST, f) != NST) { fprintf(stderr, "cannot read table\n"); return 1; } fclose(f);
    if (!strcmp(cmd, "solve")) { solve(argv[2], 1); save_table(argv[2]); return 0; }
    if (!strcmp(cmd, "verify")) verify();
    else if (!strcmp(cmd, "query")) query(argv[3]);
    else if (!strcmp(cmd, "pv")) pv(argv[3], argc > 4 ? atoi(argv[4]) : 200);
    else if (!strcmp(cmd, "find")) {   /* find TABLE VALUE COUNT, VALUE like W31, L30 or D */
        const char *vs = argv[3]; long cnt = atol(argv[4]);
        val_t target = vs[0] == 'D' ? 0 : venc(vs[0] == 'W', atoi(vs + 1));
        for (uint64_t i = 0; i < NST && cnt > 0; i++) if (VAL[i] == target) { Board b; decode_state(i, b.c); char out[S + 1]; board_str(b.c, out); printf("%s %s\n", out, vs); cnt--; }
    }
    else if (!strcmp(cmd, "sample")) {
        long cnt = atol(argv[3]); rng_state = (uint64_t)atoll(argv[4]) * 0x9E3779B97F4A7C15ULL + 1;
        while (cnt > 0) { uint64_t i = rnd() % NST; if (VAL[i] == INVALID) continue; Board b; decode_state(i, b.c); char out[S + 1], vs[16]; board_str(b.c, out); val_str(VAL[i], vs); printf("%s %s\n", out, vs); cnt--; }
    }
    return 0;
}
#endif
