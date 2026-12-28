/* host_test.c - runs the real engine and scanner on a PC.
 * gcc -O2 host_test.c engine.c keyscan.c -lm -o host_test             */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <math.h>
#include <time.h>
#include "engine.h"
#include "keyscan.h"

/* ---------- simulated keyboard hardware ---------- */
static int cur_row = -1;
static uint32_t sim_t;                         /* microseconds         */
typedef struct { int key; uint32_t tdown; float travel_ms; uint32_t tup; } press;
static press P[4]; static int nP;
void hw_drive_row(int r) { cur_row = r; }
void hw_settle(void) {}
uint16_t hw_read_senses(void) {
    uint16_t v = 0xFFFF;
    for (int i = 0; i < nP; i++) {
        int k = P[i].key; if (k / 8 != cur_row) continue;
        uint32_t t = sim_t;
        int a = t >= P[i].tdown && t < P[i].tup;
        int b = t >= P[i].tdown + (uint32_t)(P[i].travel_ms * 1000) && t < P[i].tup - 3000;
        if (a) v &= ~(1u << (k % 8));
        if (b) v &= ~(1u << (8 + k % 8));
    }
    return v;
}
static float got_vel; static int got_note = -1, got_off = -1;
void keyevent_on(int note, float vel) { got_note = note; got_vel = vel; }
void keyevent_off(int note) { got_off = note; }

/* ---------- wav writer ---------- */
static void wav(const char *fn, int16_t *d, int frames) {
    FILE *f = fopen(fn, "wb"); int bytes = frames * 4, x;
    fwrite("RIFF", 1, 4, f); x = 36 + bytes; fwrite(&x, 4, 1, f);
    fwrite("WAVEfmt ", 1, 8, f); x = 16; fwrite(&x, 4, 1, f);
    short s = 1; fwrite(&s, 2, 1, f); s = 2; fwrite(&s, 2, 1, f);
    x = SR; fwrite(&x, 4, 1, f); x = SR * 4; fwrite(&x, 4, 1, f);
    s = 4; fwrite(&s, 2, 1, f); s = 16; fwrite(&s, 2, 1, f);
    fwrite("data", 1, 4, f); fwrite(&bytes, 4, 1, f);
    fwrite(d, 4, frames, f); fclose(f);
}

int main(void) {
    engine_init();

    /* 1. scanner + velocity check */
    printf("== scanner\n");
    float tests[] = {1.5f, 5, 10, 20, 40, 80};
    for (int j = 0; j < 6; j++) {
        nP = 1; P[0] = (press){24, 1000, tests[j], 400000};  /* key 24 = C4 */
        got_note = got_off = -1;
        for (sim_t = 0; sim_t < 500000; sim_t += 200) keyscan_pass(sim_t);
        printf("travel %5.1f ms -> note %d vel %.3f (formula %.3f) off %d\n",
               tests[j], got_note, got_vel, velocity_from_dt(tests[j]), got_off);
    }
    FILE *vc = fopen("../data/velcurve.dat", "w");
    for (float t = 1; t <= 70; t += 0.5f) fprintf(vc, "%.1f %.4f\n", t, velocity_from_dt(t));
    fclose(vc);

    /* 2. one grand-piano C4 for waveform, envelope and spectrum */
    int N = SR * 4; int16_t *buf = malloc(N * 4);
    cfg.reverb = 0; note_on(60, 0.75f);
    engine_render(buf, N); note_off(60);
    FILE *w = fopen("../data/c4_wave.dat", "w");
    for (int i = (int)(0.25 * SR); i < (int)(0.25 * SR) + 600; i++) fprintf(w, "%.3f %d\n", (i - 0.25 * SR) * 1000.0 / SR, buf[2 * i]);
    fclose(w);
    FILE *e = fopen("../data/c4_env.dat", "w");
    for (int b = 0; b < N / 441; b++) { double pk = 0; for (int i = b * 441; i < (b + 1) * 441; i++) pk = fmax(pk, fabs(buf[2 * i])); fprintf(e, "%.2f %.1f\n", b * 0.01, 20 * log10(pk / 32767 + 1e-9)); }
    fclose(e);
    wav("../data/c4_grand.wav", buf, N);
    /* raw mono for python FFT */
    FILE *r = fopen("../data/c4_grand.raw", "wb"); for (int i = 0; i < N; i++) fwrite(&buf[2 * i], 2, 1, r); fclose(r);

    /* 3. every voice: same phrase, written to one demo file */
    engine_init(); cfg.reverb = 0.3f;
    const int phrase[] = {60, 62, 64, 65, 67, 72};      /* Do Re Mi Fa Sol Do */
    int seg = SR * 3, tot = seg * V_COUNT; int16_t *demo = calloc(tot, 4);
    for (int p = 0; p < V_COUNT; p++) {
        cfg.patch = p;
        for (int k = 0; k < 6; k++) {
            note_on(phrase[k], 0.55f + 0.07f * k);
            engine_render(demo + 2 * (p * seg + k * SR / 4), SR / 4);
            note_off(phrase[k]);
        }
        note_on(60, 0.7f); note_on(64, 0.7f); note_on(67, 0.7f);
        engine_render(demo + 2 * (p * seg + 6 * SR / 4), seg - 6 * SR / 4 - SR / 2);
        note_off(60); note_off(64); note_off(67);
        engine_render(demo + 2 * (p * seg + seg - SR / 2), SR / 2);
        char fn[64]; sprintf(fn, "../data/voice%d.raw", p);
        FILE *vf = fopen(fn, "wb"); for (int i = 0; i < seg; i++) fwrite(&demo[2 * (p * seg + i)], 2, 1, vf); fclose(vf);
    }
    wav("../data/demo_all_voices.wav", demo, tot);

    /* 4. cost: time per 128-sample block versus number of piano voices */
    printf("== cost on this PC (relative)\n");
    FILE *c = fopen("../data/cost.dat", "w");
    for (int nv = 0; nv <= MAX_VOICES; nv += 4) {
        engine_init(); cfg.patch = V_GRAND;
        for (int k = 0; k < nv; k++) note_on(36 + k * 2, 0.7f);
        int16_t blk[BLOCK * 2]; clock_t t0 = clock();
        for (int it = 0; it < 2000; it++) engine_render(blk, BLOCK);
        double us = (double)(clock() - t0) / CLOCKS_PER_SEC * 1e6 / 2000;
        printf("%2d voices: %.1f us per block (%d active)\n", nv, us, voices_active());
        fprintf(c, "%d %.2f\n", nv, us);
    }
    fclose(c);
    return 0;
}
