/* pitch_test.c - measures the tuning of the inanga voice */
#include <stdio.h>
#include <stdlib.h>
#include "engine.h"
int main(void) {
    int16_t *b = malloc(SR * 2 * 4);
    for (int n = 36; n <= 96; n += 6) {
        engine_init(); cfg.reverb = 0; cfg.patch = V_INANGA;
        note_on(n, 0.7f); engine_render(b, SR * 2);
        char fn[64]; sprintf(fn, "../data/ks_%d.raw", n);
        FILE *f = fopen(fn, "wb"); for (int i = 0; i < SR * 2; i++) fwrite(&b[2 * i], 2, 1, f); fclose(f);
    }
    return 0;
}
