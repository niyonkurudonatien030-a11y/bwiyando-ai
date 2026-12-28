/* engine.h - Bwiyando P61 sound engine (portable C, float) */
#ifndef ENGINE_H
#define ENGINE_H
#include <stdint.h>

#define SR          44100      /* sample rate, Hz                  */
#define BLOCK       128        /* samples per audio block (2.9 ms) */
#define MAX_VOICES  24         /* polyphony                        */
#define MAX_PART    12         /* partials per piano voice         */
#define KS_LEN      2048       /* longest plucked-string delay     */

typedef enum { V_GRAND, V_BRIGHT, V_EPIANO, V_ORGAN, V_STRINGS, V_INANGA, V_COUNT } voice_t;

typedef struct {
    int     active, note, held, patch;   /* held = key still down       */
    float   vel, f0, age;                /* age in samples              */
    float   ph[MAX_PART], dph[MAX_PART]; /* phase and phase step (0..1) */
    float   amp[MAX_PART], dec[MAX_PART];/* partial amplitude, decay    */
    float   amp2[MAX_PART], dec2[MAX_PART];/* slow "aftersound" part   */
    int     npart;
    float   rel, relmul;                 /* release envelope            */
    float   lp, mod, modi, modd;         /* filters / FM state          */
    int     kslen, kspos;                /* plucked string delay line   */
    float   pan;                         /* 0 = left, 1 = right         */
    uint32_t noise;                      /* hammer-noise generator      */
    float   hammer;
    float   ks[KS_LEN];                  /* keep last (not cleared)     */
} voice;

typedef struct {
    voice_t patch;
    float   volume;        /* 0..1 master volume                 */
    int     transpose;     /* semitones, -12..+12                */
    float   a4;            /* tuning reference, Hz (440)         */
    int     sustain;       /* pedal down?                        */
    float   reverb;        /* 0..1 wet                           */
    float   room;          /* comb feedback: .78 Room .84 Hall .90 Church */
    float   bass, treble;  /* EQ gains in dB, -12..+12           */
    int     split, layer;  /* keyboard modes                     */
    voice_t lower;         /* patch below split point            */
    int     split_note;
    float   touch_k;       /* touch curve: 0.7 light, 1 normal, 1.5 heavy */
    int     touch_fixed;   /* 1 = every note at velocity 0.7              */
    int     temperament;   /* 0 equal, 1 pure major, 2 user scale         */
    int     key;           /* tonic for pure major, 0 = C ... 11 = B      */
    float   user_hz[128];  /* user scale: Hz at A4 = 440, 0 = not used    */
} engine_cfg;

extern engine_cfg cfg;
void  engine_init(void);
void  note_on(int note, float vel);       /* vel 0..1            */
void  note_off(int note);
void  set_sustain(int down);
void  engine_render(int16_t *out, int n); /* interleaved stereo  */
int   voices_active(void);
float midi_to_hz(int note);
float velocity_from_dt(float dt_ms);      /* key travel time -> 0..1 */
#endif
