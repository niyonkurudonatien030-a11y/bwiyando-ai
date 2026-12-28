/* features.c - metronome and recorder, run inside the audio task */
#include <stdint.h>
#include <string.h>
#include "engine.h"

/* ---------- metronome: counts samples, so it never drifts ---------- */
typedef struct { int on, bpm, beats, beat; uint32_t count, period; float click; } metronome;
metronome met = { .bpm = 96, .beats = 4 };

void metronome_start(void) {
    met.on = 1; met.beat = 0; met.count = 0;
    met.period = (uint32_t)(SR * 60.0f / met.bpm + 0.5f);   /* samples per beat */
}
/* add the click into one mono block; call after engine_render */
void metronome_block(float *mono, int n) {
    if (!met.on) return;
    for (int i = 0; i < n; i++) {
        if (met.count == 0) met.click = (met.beat == 0) ? 1.0f : 0.6f;  /* accent */
        if (met.click > 0.001f) {                          /* 2 kHz or 1 kHz blip */
            float f = (met.beat == 0) ? 2000.0f : 1000.0f;
            mono[i] += 0.3f * met.click * (((met.count * (uint32_t)f * 2 / SR) & 1) ? 1.0f : -1.0f);
            met.click *= 0.9990f;                          /* about 25 ms long  */
        }
        if (++met.count >= met.period) { met.count = 0; met.beat = (met.beat + 1) % met.beats; }
    }
}

/* ---------- recorder: a list of timed events in PSRAM ---------- */
typedef struct { uint32_t t; uint8_t type, note, vel, voice; } rec_event;  /* 8 bytes */
#define REC_MAX 8000
typedef struct { rec_event ev[REC_MAX]; int n; uint32_t length; } song;
static song songs[5];                 /* EXT_RAM_BSS_ATTR on the device: PSRAM */
static int  rec_song = -1, play_song = -1, play_pos;
static uint32_t now;                  /* samples since start of recording */

void recorder_start(int s) { rec_song = s; songs[s].n = 0; now = 0; play_song = -1; }
void recorder_stop(void)   { if (rec_song >= 0) songs[rec_song].length = now; rec_song = -1; play_song = -1; }
void recorder_play(int s)  { play_song = s; play_pos = 0; now = 0; rec_song = -1; }

/* called by the audio task for every key event it applies */
void recorder_event(int type, int note, float vel) {
    if (rec_song < 0) return;
    song *g = &songs[rec_song];
    if (g->n < REC_MAX)
        g->ev[g->n++] = (rec_event){ now, (uint8_t)type, (uint8_t)note, (uint8_t)(vel * 127), (uint8_t)cfg.patch };
}
/* called once per block: advance time, play due events */
void recorder_block(int n) {
    uint32_t end = now + n;
    if (play_song >= 0) {
        song *g = &songs[play_song];
        while (play_pos < g->n && g->ev[play_pos].t < end) {
            rec_event *e = &g->ev[play_pos++];
            if (e->type) note_on(e->note, e->vel / 127.0f); else note_off(e->note);
        }
        if (play_pos >= g->n && end >= g->length) play_song = -1;    /* finished */
    }
    now = end;
}
int recorder_events(int s) { return songs[s].n; }
