/* pins.h - ESP32-S3-WROOM-1-N16R8 pin map for the Bwiyando P61 main board */
#ifndef PINS_H
#define PINS_H
/* analogue inputs (ADC1) */
#define ADC_CH_VOLUME   ADC_CHANNEL_0   /* GPIO1  volume potentiometer      */
#define ADC_CH_PEDAL    ADC_CHANNEL_1   /* GPIO2  sustain pedal jack        */
/* key matrix */
#define PIN_ROW_A       4               /* 74HC138 A                         */
#define PIN_ROW_B       5               /* 74HC138 B                         */
#define PIN_ROW_C       6               /* 74HC138 C                         */
#define PIN_ROW_EN      7               /* 74HC138 /E1 (high = no row)       */
#define PIN_SR_CLK      12              /* 74HC165 chain CP (SPI2 SCK)       */
#define PIN_SR_DATA     13              /* 74HC165 chain Q7 (SPI2 MISO)      */
#define PIN_SR_LOAD     14              /* 74HC165 chain /PL                 */
/* audio */
#define PIN_I2S_DOUT    8               /* PCM5102A DIN                      */
#define PIN_I2S_BCK     17              /* PCM5102A BCK                      */
#define PIN_I2S_LRCK    18              /* PCM5102A LRCK                     */
#define PIN_HP_DETECT   15              /* headphone jack switch, low = in   */
#define PIN_AMP_SDZ     16              /* TPA3116D2 /SDZ, high = amp on     */
/* display and touch */
#define PIN_TOUCH_SDA   9
#define PIN_TOUCH_SCL   10
#define PIN_TOUCH_INT   11
#define PIN_LCD_RST     21
#define PIN_LCD_SCK     39
#define PIN_LCD_MOSI    40
#define PIN_LCD_CS      41
#define PIN_LCD_DC      42
#define PIN_LCD_BL      47              /* backlight PWM                     */
/* panel */
#define PIN_ENC_A       38
#define PIN_ENC_B       48
#define PIN_LED_DATA    3               /* SK6812 button LEDs                */
#define PIN_MIDI_TX     45              /* UART1 TX; strap pin: keep low at reset */
/* fixed: GPIO0 BOOT button, GPIO19/20 USB D-/D+, GPIO43/44 UART0 debug  */
#endif
