#ifndef UI_H
#define UI_H
#include <stdint.h>
void ui_init(void);
void ui_tick(void);                 /* call every 5 ms from one task only */
void ui_panel(uint32_t bits);       /* physical buttons, active low       */
void ui_select_voice(int v);
void ui_pedal(int down);            /* set flags; drawn on next ui_tick   */
void ui_headphones(int in);
/* provided by other modules */
void leds_show_voice(int v);
void settings_load(void);
void settings_save_later(void);
void metronome_toggle(void);
void recorder_toggle_record(void);
void recorder_toggle_play(void);
void power_standby(void);
#endif
