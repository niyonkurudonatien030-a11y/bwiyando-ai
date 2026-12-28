/* fastpiano.c - device-speed inner loop for the additive voices.
 * Phase is a 32-bit integer: 2^32 = one full cycle, so wrapping is free.
 * The top 12 bits index the 4096-entry sine table.                       */
#include <stdint.h>
#define TAB_BITS 12
extern float sintab[];                  /* 4096 (+1) entries, as in engine.c */

typedef struct {
    uint32_t ph[12], dph[12];           /* dph = f / SR * 2^32               */
    float    amp[12], dec[12];
    int      n;
} partials;

static inline uint32_t phase_step(float f_hz, float sr) {
    return (uint32_t)(f_hz / sr * 4294967296.0f);
}

/* add one block of n samples of this voice into out[] */
void partials_block(partials *p, float *out, int n) {
    for (int k = 0; k < p->n; k++) {
        uint32_t ph = p->ph[k], d = p->dph[k];
        float a = p->amp[k], dc = p->dec[k];
        for (int i = 0; i < n; i++) {
            out[i] += a * sintab[ph >> (32 - TAB_BITS)];   /* look-up, no wrap */
            ph += d;                                        /* overflow wraps  */
            a  *= dc;
        }
        p->ph[k] = ph; p->amp[k] = a;
        if (a < 1e-5f) p->amp[k] = 0.0f;                    /* inaudible: skip later */
    }
}
