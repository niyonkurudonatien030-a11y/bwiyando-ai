/* keyscan.c - 61-key, two-contact matrix scanner with velocity
 * Matrix: 8 drive rows x 16 sense lines.  Key k (0..60):
 *   row = k / 8,  contact A (top, closes first) on sense k % 8,
 *                 contact B (bottom)            on sense 8 + k % 8.
 * Velocity = time from A closing to B closing.                        */
#include <stdint.h>
#include "engine.h"
#include "keyscan.h"

#define NKEYS   61
#define LOWEST  36          /* MIDI note of the lowest key: C2 */
#define RELEASE_SCANS 3     /* A must read open 3 passes in a row (0.6 ms) */

typedef enum { K_IDLE, K_TRAVEL, K_DOWN } kstate;
static kstate  st[NKEYS];
static uint32_t tA[NKEYS];          /* time A closed, in microseconds */
static uint8_t  openCount[NKEYS];

/* one full pass over the matrix; called every 200 us by the scan task */
void keyscan_pass(uint32_t now_us) {
    for (int row = 0; row < 8; row++) {
        hw_drive_row(row);                    /* pull this row low      */
        hw_settle();                          /* ~2 us for the lines    */
        uint16_t s = ~hw_read_senses();       /* closed contact reads 0 */
        for (int i = 0; i < 8; i++) {
            int k = row * 8 + i;
            if (k >= NKEYS) break;
            int a = (s >> i) & 1, b = (s >> (8 + i)) & 1;
            switch (st[k]) {
            case K_IDLE:
                if (a) { st[k] = K_TRAVEL; tA[k] = now_us; }
                break;
            case K_TRAVEL:
                if (b) {
                    float dt_ms = (now_us - tA[k]) / 1000.0f;
                    keyevent_on(LOWEST + k, velocity_from_dt(dt_ms));
                    st[k] = K_DOWN; openCount[k] = 0;
                } else if (!a) st[k] = K_IDLE;            /* half press  */
                break;
            case K_DOWN:
                if (!a) {
                    if (++openCount[k] >= RELEASE_SCANS) {
                        keyevent_off(LOWEST + k);
                        st[k] = K_IDLE;
                    }
                } else openCount[k] = 0;
                break;
            }
        }
    }
    hw_drive_row(-1);                         /* all rows released      */
}
