#ifndef KEYSCAN_H
#define KEYSCAN_H
#include <stdint.h>
/* supplied by the board layer (ESP32-S3 GPIO + 74HC165, or the simulator) */
void     hw_drive_row(int row);        /* -1 = no row driven */
void     hw_settle(void);
uint16_t hw_read_senses(void);         /* bit = 0 when contact closed */
/* supplied by the application (queue to the audio task) */
void keyevent_on(int note, float vel);
void keyevent_off(int note);
void keyscan_pass(uint32_t now_us);
#endif
