/* engine.c - Bwiyando P61 sound engine
 * Six voices: two pianos (additive, inharmonic), electric piano (2-op FM),
 * organ (drawbars), strings (detuned saws + filter), inanga (plucked string).
 * Effects: bass/treble shelving EQ, stereo reverb, soft limiter.            */
#include <math.h>
#include <string.h>
#include "engine.h"

#define TWO_PI 6.28318530718f
#define TAB 4096
static float sintab[TAB + 1];
static voice V[MAX_VOICES];
engine_cfg cfg;

/* ---------- small helpers ---------- */
static inline float fsin(float ph) {            /* ph in cycles, 0..1 */
    float x = ph * TAB; int i = (int)x; float f = x - i;
    i &= TAB - 1;
    return sintab[i] + f * (sintab[i + 1] - sintab[i]);
}
static inline float wrap(float p) { return p - (int)p; }
static inline float rnd(uint32_t *s) {          /* white noise, -1..1 */
    *s = *s * 1664525u + 1013904223u;
    return (int32_t)*s * (1.0f / 2147483648.0f);
}
static inline float decay_for(float tau_s) { return expf(-1.0f / (tau_s * SR)); }
static float polyblep(float t, float dt) {      /* removes saw aliasing */
    if (t < dt)       { t /= dt; return t + t - t * t - 1.0f; }
    if (t > 1.0f - dt){ t = (t - 1.0f) / dt; return t * t + t + t + 1.0f; }
    return 0.0f;
}

/* pure (just) major scale: ratios of each semitone to the tonic */
static const float JUST[12] = {1.0f, 16/15.0f, 9/8.0f, 6/5.0f, 5/4.0f, 4/3.0f,
                               45/32.0f, 3/2.0f, 8/5.0f, 5/3.0f, 9/5.0f, 15/8.0f};
float midi_to_hz(int note) {
    float equal = cfg.a4 * powf(2.0f, (note - 69) / 12.0f);
    if (cfg.temperament == 2 && note >= 0 && note < 128 && cfg.user_hz[note] > 0.0f)
        return cfg.user_hz[note] * cfg.a4 / 440.0f;          /* user scale    */
    if (cfg.temperament == 1) {                              /* pure major    */
        int d = ((note - cfg.key) % 12 + 12) % 12;           /* steps above tonic */
        int tonic = note - d;
        return cfg.a4 * powf(2.0f, (tonic - 69) / 12.0f) * JUST[d];
    }
    return equal;
}

/* key travel time (ms) between first and second contact -> velocity 0..1.
 * 2 ms or less = fortissimo, 60 ms or more = pianissimo, log curve between. */
float velocity_from_dt(float dt_ms) {
    const float tmin = 2.0f, tmax = 60.0f;
    if (dt_ms < tmin) dt_ms = tmin;
    if (dt_ms > tmax) dt_ms = tmax;
    if (cfg.touch_fixed) return 0.7f;
    float v = 1.0f - logf(dt_ms / tmin) / logf(tmax / tmin);
    v = powf(v, cfg.touch_k);                   /* Light, Normal, Heavy */
    return 0.08f + 0.92f * v;                   /* never fully silent  */
}

/* ---------- voice set-up per patch ---------- */
static void start_piano(voice *v, int bright) {
    int   n  = v->note;
    float B  = 3e-4f * powf(2.0f, (n - 60) / 19.0f);      /* inharmonicity  */
    float t2 = 8.0f * powf(2.0f, -(n - 36) / 18.0f);      /* slow decay, s  */
    float t1 = t2 * 0.22f;                                /* fast decay, s  */
    float p  = bright ? 1.05f - 0.45f * v->vel : 1.45f - 0.6f * v->vel;
    v->npart = 0;
    for (int k = 1; k <= MAX_PART; k++) {
        float fk = k * v->f0 * sqrtf(1.0f + B * k * k);
        if (fk > 15000.0f) break;
        float strike = fabsf(sinf(3.14159f * k / 8.0f)) + 0.15f; /* hammer at 1/8 */
        float a = strike / powf((float)k, p);
        float slow = 1.0f + 0.25f * (k - 1);
        int i = v->npart++;
        v->ph[i]   = 0.0f;
        v->dph[i]  = fk / SR;
        v->amp[i]  = 0.7f * a;  v->dec[i]  = decay_for(t1 / slow);
        v->amp2[i] = 0.3f * a;  v->dec2[i] = decay_for(t2 / slow);
    }
    v->relmul = decay_for(0.10f);                         /* damper         */
    v->hammer = 0.25f * v->vel;
}

static void start_epiano(voice *v) {
    v->npart = 2;
    v->ph[0] = v->ph[1] = 0.0f;
    v->dph[0] = v->f0 / SR;            /* carrier   */
    v->dph[1] = v->f0 / SR;            /* modulator (ratio 1:1 = tine bell) */
    v->amp[0] = 1.0f;  v->dec[0] = decay_for(2.6f * powf(2.0f, -(v->note - 60) / 24.0f));
    v->modi = 0.6f + 3.0f * v->vel;    /* FM index, bright when hard */
    v->modd = decay_for(0.35f);
    v->relmul = decay_for(0.08f);
}

static const float drawbar_ratio[8] = {0.5f, 1, 1.5f, 2, 3, 4, 5, 8};
static const float drawbar_amp[8]   = {0.55f, 1, 0.45f, 0.6f, 0.3f, 0.35f, 0.15f, 0.2f};
static void start_organ(voice *v) {
    v->npart = 0;
    for (int k = 0; k < 8; k++) {
        float fk = drawbar_ratio[k] * v->f0;
        if (fk > 15000.0f) break;
        int i = v->npart++;
        v->ph[i] = 0.0f; v->dph[i] = fk / SR;
        v->amp[i] = drawbar_amp[k] * 0.35f; v->dec[i] = 1.0f;   /* no decay */
        v->amp2[i] = 0; v->dec2[i] = 1;
    }
    v->hammer = 0.08f;                 /* key click */
    v->relmul = decay_for(0.03f);
}

static void start_strings(voice *v) {
    v->npart = 2;
    v->ph[0] = 0.0f; v->ph[1] = 0.37f;
    v->dph[0] = v->f0 * 1.004f / SR;
    v->dph[1] = v->f0 * 0.996f / SR;
    v->amp[0] = 0.0f;                  /* rises during attack */
    v->lp = 0.0f;
    v->relmul = decay_for(0.45f);
}

static void start_inanga(voice *v) {
    /* loop delay = N samples - 0.5 (the average looks one sample ahead)
     *              + allpass fraction, and must equal SR / f0             */
    float period = SR / v->f0;
    int   len = (int)(period + 0.5f);
    float frac = period + 0.5f - len;            /* 0..1 sample            */
    if (frac < 0.1f) { len--; frac += 1.0f; }    /* keep allpass stable     */
    if (len > KS_LEN) len = KS_LEN;
    v->kslen = len; v->kspos = 0;
    v->modi = (1.0f - frac) / (1.0f + frac);     /* allpass coefficient     */
    v->mod = 0.0f; v->modd = 0.0f;               /* allpass state x1, y1    */
    float lp = 0.0f, bright = 0.25f + 0.7f * v->vel;     /* pluck hardness */
    for (int i = 0; i < len; i++) {
        lp += bright * (rnd(&v->noise) - lp);
        v->ks[i] = lp;
    }
    v->amp[0] = 0.9995f - 0.002f * (v->note - 36) / 60.0f; /* string loss  */
    v->relmul = decay_for(0.25f);
}

/* ---------- allocation ---------- */
static voice *grab_voice(int note) {
    voice *best = &V[0]; float score = 1e9f;
    for (int i = 0; i < MAX_VOICES; i++) {
        voice *v = &V[i];
        if (!v->active) return v;                       /* free voice     */
        if (v->note == note && !v->held) return v;      /* same key again */
        float s = (v->held ? 1e6f : 0.0f) + v->rel * 1e3f - v->age * 1e-3f;
        if (s < score) { score = s; best = v; }         /* quietest/oldest */
    }
    return best;                                        /* steal it       */
}

static void start_voice(int note, float vel, int patch) {
    voice *v = grab_voice(note);
    uint32_t seed = v->noise ? v->noise : 22222u + note;
    memset(v, 0, sizeof(*v) - sizeof(v->ks));
    v->noise = seed;
    v->active = 1; v->held = 1; v->note = note; v->vel = vel; v->patch = patch;
    v->f0 = midi_to_hz(note + cfg.transpose);
    v->rel = 1.0f;
    v->pan = 0.3f + 0.4f * (note - 36) / 60.0f;
    switch (patch) {
        case V_GRAND:   start_piano(v, 0); break;
        case V_BRIGHT:  start_piano(v, 1); break;
        case V_EPIANO:  start_epiano(v);   break;
        case V_ORGAN:   start_organ(v);    break;
        case V_STRINGS: start_strings(v);  break;
        case V_INANGA:  start_inanga(v);   break;
    }
}

void note_on(int note, float vel) {
    if (cfg.layer) { start_voice(note, vel, cfg.patch); start_voice(note, vel * 0.8f, cfg.lower); return; }
    if (cfg.split && note < cfg.split_note) { start_voice(note, vel, cfg.lower); return; }
    start_voice(note, vel, cfg.patch);
}
void note_off(int note) {
    for (int i = 0; i < MAX_VOICES; i++)
        if (V[i].active && V[i].note == note) V[i].held = 0;
}
void set_sustain(int down) { cfg.sustain = down; }
int voices_active(void) { int c = 0; for (int i = 0; i < MAX_VOICES; i++) c += V[i].active; return c; }

/* ---------- one sample of one voice ---------- */
static float voice_tick(voice *v) {
    float s = 0.0f;
    switch (v->patch) {
    case V_GRAND: case V_BRIGHT: case V_ORGAN: {
        float level = 0.0f;
        for (int i = 0; i < v->npart; i++) {
            float a = v->amp[i] + v->amp2[i];
            s += a * fsin(v->ph[i]);
            v->ph[i] = wrap(v->ph[i] + v->dph[i]);
            v->amp[i] *= v->dec[i]; v->amp2[i] *= v->dec2[i];
            level += a;
        }
        if (v->hammer > 1e-4f) {                    /* felt-hammer thump */
            v->lp += 0.2f * (rnd(&v->noise) - v->lp);
            s += v->hammer * v->lp;
            v->hammer *= 0.9985f;
        }
        if (level < 1e-4f && v->patch != V_ORGAN) v->active = 0;
        s *= (v->patch == V_ORGAN) ? 0.6f : 0.55f * (0.25f + v->vel * v->vel);
        break; }
    case V_EPIANO: {
        float m = v->modi * fsin(v->ph[1]);
        s = v->amp[0] * fsin(wrap(v->ph[0] + m * 0.159f));
        v->ph[0] = wrap(v->ph[0] + v->dph[0]);
        v->ph[1] = wrap(v->ph[1] + v->dph[1]);
        v->amp[0] *= v->dec[0];
        v->modi = 0.25f + (v->modi - 0.25f) * v->modd;
        if (v->amp[0] < 1e-4f) v->active = 0;
        s *= 0.35f * (0.3f + v->vel);
        break; }
    case V_STRINGS: {
        float raw = 0.0f;
        for (int i = 0; i < 2; i++) {
            float t = v->ph[i];
            raw += (2.0f * t - 1.0f) - polyblep(t, v->dph[i]);
            v->ph[i] = wrap(t + v->dph[i]);
        }
        float fc = 0.06f + 0.10f * v->vel;          /* one-pole low-pass */
        v->lp += fc * (raw - v->lp);
        v->amp[0] += (1.0f - v->amp[0]) * 0.00012f; /* slow bow attack  */
        s = 0.28f * v->amp[0] * v->lp;
        break; }
    case V_INANGA: {
        int p = v->kspos, q = (p + 1) % v->kslen;
        float out = v->ks[p];
        float avg = v->amp[0] * 0.5f * (v->ks[p] + v->ks[q]);  /* Karplus-Strong */
        float y = v->modi * (avg - v->modd) + v->mod;          /* fine-tune allpass */
        v->mod = avg; v->modd = y;
        v->ks[p] = y;
        v->kspos = q;
        s = 0.9f * out;
        if (v->age > SR * 12) v->active = 0;
        break; }
    }
    /* release: dampers fall when key is up and pedal is up */
    if (!v->held && !cfg.sustain) {
        v->rel *= v->relmul;
        if (v->rel < 1e-4f) v->active = 0;
    }
    v->age += 1.0f;
    return s * v->rel;
}

/* ---------- effects ---------- */
typedef struct { float b0, b1, b2, a1, a2, z1, z2; } biquad;
static biquad lowL, lowR, highL, highR;
static void shelf(biquad *q, float f0, float dB, int high) {   /* RBJ cookbook, S = 1 */
    float A = powf(10.0f, dB / 40.0f), w = TWO_PI * f0 / SR;
    float c = cosf(w), sn = sinf(w), al = sn / 2.0f * sqrtf(2.0f);
    float sA = 2.0f * sqrtf(A) * al, b0, b1, b2, a0, a1, a2;
    if (!high) {
        b0 = A*((A+1)-(A-1)*c+sA); b1 = 2*A*((A-1)-(A+1)*c); b2 = A*((A+1)-(A-1)*c-sA);
        a0 = (A+1)+(A-1)*c+sA;     a1 = -2*((A-1)+(A+1)*c);   a2 = (A+1)+(A-1)*c-sA;
    } else {
        b0 = A*((A+1)+(A-1)*c+sA); b1 = -2*A*((A-1)+(A+1)*c); b2 = A*((A+1)+(A-1)*c-sA);
        a0 = (A+1)-(A-1)*c+sA;     a1 = 2*((A-1)-(A+1)*c);    a2 = (A+1)-(A-1)*c-sA;
    }
    q->b0 = b0/a0; q->b1 = b1/a0; q->b2 = b2/a0; q->a1 = a1/a0; q->a2 = a2/a0;
}
static inline float bq(biquad *q, float x) {                    /* transposed DF-II */
    float y = q->b0 * x + q->z1;
    q->z1 = q->b1 * x - q->a1 * y + q->z2;
    q->z2 = q->b2 * x - q->a2 * y;
    return y;
}

/* Schroeder/Freeverb-style reverb: 4 combs + 2 all-passes per side */
static const int comb_len[4] = {1557, 1617, 1491, 1422}, ap_len[2] = {556, 225};
#define SPREAD 23
static float combL[4][1640], combR[4][1640], apL[2][580], apR[2][580];
static int   ci[2][4], ai[2][2];
static float cstore[2][4];
static float comb(float *buf, int len, int *idx, float *st, float x) {
    float y = buf[*idx];
    *st = y * 0.8f + *st * 0.2f;                  /* damping (high-cut) */
    buf[*idx] = x + *st * cfg.room;               /* room size          */
    if (++*idx >= len) *idx = 0;
    return y;
}
static float allp(float *buf, int len, int *idx, float x) {
    float b = buf[*idx], y = -x + b;
    buf[*idx] = x + b * 0.5f;
    if (++*idx >= len) *idx = 0;
    return y;
}
static void reverb(float in, float *l, float *r) {
    float x = in * 0.015f, yl = 0.0f, yr = 0.0f;
    for (int k = 0; k < 4; k++) {
        yl += comb(combL[k], comb_len[k], &ci[0][k], &cstore[0][k], x);
        yr += comb(combR[k], comb_len[k] + SPREAD, &ci[1][k], &cstore[1][k], x);
    }
    for (int k = 0; k < 2; k++) {
        yl = allp(apL[k], ap_len[k], &ai[0][k], yl);
        yr = allp(apR[k], ap_len[k] + SPREAD, &ai[1][k], yr);
    }
    *l = yl; *r = yr;
}
static inline float soft_limit(float x) {        /* smooth above 0.7 */
    if (x >  0.7f) return  0.7f + 0.3f * tanhf((x - 0.7f) / 0.3f);
    if (x < -0.7f) return -0.7f + 0.3f * tanhf((x + 0.7f) / 0.3f);
    return x;
}

void engine_init(void) {
    memset(V, 0, sizeof V);
    cfg = (engine_cfg){ .patch = V_GRAND, .volume = 0.8f, .a4 = 440.0f,
                        .reverb = 0.25f, .room = 0.84f, .lower = V_STRINGS, .split_note = 54,
                        .touch_k = 1.0f };
    for (int i = 0; i <= TAB; i++) sintab[i] = sinf(TWO_PI * i / TAB);
    shelf(&lowL, 200.0f, 0, 0); lowR = lowL;
    shelf(&highL, 4000.0f, 0, 1); highR = highL;
}
static float last_bass = 0, last_treble = 0;

/* fill n stereo frames of 16-bit PCM for the I2S DAC */
void engine_render(int16_t *out, int n) {
    if (cfg.bass != last_bass)     { shelf(&lowL, 200.0f, cfg.bass, 0); lowR = lowL; last_bass = cfg.bass; }
    if (cfg.treble != last_treble) { shelf(&highL, 4000.0f, cfg.treble, 1); highR = highL; last_treble = cfg.treble; }
    for (int i = 0; i < n; i++) {
        float L = 0.0f, R = 0.0f;
        for (int k = 0; k < MAX_VOICES; k++) {
            voice *v = &V[k];
            if (!v->active) continue;
            float s = voice_tick(v);
            L += s * (1.0f - v->pan);
            R += s * v->pan;
        }
        float rl, rr;
        reverb(L + R, &rl, &rr);
        L = L + cfg.reverb * rl;  R = R + cfg.reverb * rr;
        L = bq(&highL, bq(&lowL, L));  R = bq(&highR, bq(&lowR, R));
        L = soft_limit(L * cfg.volume); R = soft_limit(R * cfg.volume);
        out[2 * i]     = (int16_t)(L * 32767.0f);
        out[2 * i + 1] = (int16_t)(R * 32767.0f);
    }
}
