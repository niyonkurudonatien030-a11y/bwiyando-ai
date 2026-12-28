/* main.c - Bwiyando P61 board layer and tasks (ESP-IDF 5.x, ESP32-S3)
 * Core 1: audio task (engine_render -> I2S).  Core 0: key scan, panel, UI.  */
#include <string.h>
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "freertos/queue.h"
#include "driver/gpio.h"
#include "driver/i2s_std.h"
#include "driver/spi_master.h"
#include "driver/gptimer.h"
#include "esp_adc/adc_oneshot.h"
#include "esp_rom_sys.h"
#include "esp_timer.h"
#include <stdlib.h>
#include "engine.h"
#include "keyscan.h"
#include "pins.h"
#include "ui.h"

/* ---------- events from the keyboard to the audio task ---------- */
typedef struct { uint8_t type, note; float vel; } kev_t;   /* type 1 on, 0 off */
static QueueHandle_t kq;
void keyevent_on(int note, float vel) { kev_t e = {1, note, vel}; xQueueSend(kq, &e, 0); }
void keyevent_off(int note)           { kev_t e = {0, note, 0};   xQueueSend(kq, &e, 0); }

/* ---------- key matrix hardware: 74HC138 rows, 4 x 74HC165 senses ---------- */
static spi_device_handle_t sr;                 /* shift-register chain on SPI2 */
static uint32_t panel_bits = 0xFFFFFFFF;       /* last panel button state      */

void hw_drive_row(int row) {
    if (row < 0) { gpio_set_level(PIN_ROW_EN, 1); return; }   /* /E high: no row */
    gpio_set_level(PIN_ROW_A, row & 1);
    gpio_set_level(PIN_ROW_B, (row >> 1) & 1);
    gpio_set_level(PIN_ROW_C, (row >> 2) & 1);
    gpio_set_level(PIN_ROW_EN, 0);
}
void hw_settle(void) { esp_rom_delay_us(2); }
uint16_t hw_read_senses(void) {
    gpio_set_level(PIN_SR_LOAD, 0);            /* parallel load all 32 inputs */
    gpio_set_level(PIN_SR_LOAD, 1);
    uint8_t rx[4];
    spi_transaction_t t = { .length = 32, .rx_buffer = rx };
    spi_device_polling_transmit(sr, &t);
    panel_bits = (rx[2] << 8 | rx[3]) | 0xFFFF0000u;   /* bytes 3-4: panel  */
    return (uint16_t)(rx[0] << 8 | rx[1]);             /* bytes 1-2: keys   */
}

/* a hardware timer wakes the scan task every 200 us (5000 passes per second).
 * One pass takes about 50 us, so scanning uses about a quarter of core 0.   */
static TaskHandle_t scan_handle;
static bool IRAM_ATTR scan_alarm(gptimer_handle_t t, const gptimer_alarm_event_data_t *e, void *ctx) {
    BaseType_t woke = pdFALSE;
    vTaskNotifyGiveFromISR(scan_handle, &woke);
    return woke == pdTRUE;                      /* switch task at once if needed */
}
static void scan_timer_start(void) {
    gptimer_handle_t tm;
    gptimer_config_t tc = { .clk_src = GPTIMER_CLK_SRC_DEFAULT, .direction = GPTIMER_COUNT_UP,
                            .resolution_hz = 1000000 };               /* 1 us ticks */
    gptimer_new_timer(&tc, &tm);
    gptimer_alarm_config_t ac = { .alarm_count = 200, .reload_count = 0,
                                  .flags.auto_reload_on_alarm = true };
    gptimer_set_alarm_action(tm, &ac);
    gptimer_event_callbacks_t cb = { .on_alarm = scan_alarm };
    gptimer_register_event_callbacks(tm, &cb, NULL);
    gptimer_enable(tm); gptimer_start(tm);
}
static void scan_task(void *arg) {
    scan_timer_start();
    for (;;) {
        ulTaskNotifyTake(pdTRUE, portMAX_DELAY);  /* sleep until the timer fires */
        keyscan_pass((uint32_t)esp_timer_get_time());
    }
}

/* ---------- audio: I2S to the PCM5102A ---------- */
static i2s_chan_handle_t tx;
static void audio_init(void) {
    i2s_chan_config_t cc = I2S_CHANNEL_DEFAULT_CONFIG(I2S_NUM_0, I2S_ROLE_MASTER);
    cc.dma_desc_num = 2; cc.dma_frame_num = BLOCK;     /* 2 x 2.9 ms buffers */
    i2s_new_channel(&cc, &tx, NULL);
    i2s_std_config_t sc = {
        .clk_cfg  = I2S_STD_CLK_DEFAULT_CONFIG(SR),
        .slot_cfg = I2S_STD_PHILIPS_SLOT_DEFAULT_CONFIG(I2S_DATA_BIT_WIDTH_16BIT, I2S_SLOT_MODE_STEREO),
        .gpio_cfg = { .mclk = I2S_GPIO_UNUSED, .bclk = PIN_I2S_BCK, .ws = PIN_I2S_LRCK,
                      .dout = PIN_I2S_DOUT, .din = I2S_GPIO_UNUSED },
    };
    i2s_channel_init_std_mode(tx, &sc);
    i2s_channel_enable(tx);
}
static void audio_task(void *arg) {
    static int16_t buf[BLOCK * 2];
    kev_t e; size_t written;
    for (;;) {
        while (xQueueReceive(kq, &e, 0))                 /* apply key events */
            e.type ? note_on(e.note, e.vel) : note_off(e.note);
        engine_render(buf, BLOCK);                       /* 128 frames       */
        i2s_channel_write(tx, buf, sizeof buf, &written, portMAX_DELAY); /* blocks until DMA has room */
    }
}

/* ---------- pedal, volume pot, headphone detect ---------- */
static adc_oneshot_unit_handle_t adc;
static int pedal_open_level = -1;              /* learned at power-on */
static void analog_task(void *arg) {
    int raw;
    adc_oneshot_read(adc, ADC_CH_PEDAL, &raw);
    pedal_open_level = raw;                    /* pedal is up at start-up */
    float vol = 0;
    for (;;) {
        adc_oneshot_read(adc, ADC_CH_PEDAL, &raw);
        int down = abs(raw - pedal_open_level) > 1500;   /* works for both pedal types */
        if (down != cfg.sustain) { set_sustain(down); ui_pedal(down); }  /* flag only */
        adc_oneshot_read(adc, ADC_CH_VOLUME, &raw);
        vol += 0.2f * (raw / 4095.0f - vol);   /* smooth the knob */
        cfg.volume = vol * vol;                /* audio taper     */
        int hp = gpio_get_level(PIN_HP_DETECT) == 0;     /* plug closes switch */
        gpio_set_level(PIN_AMP_SDZ, !hp);      /* mute speakers with phones in    */
        ui_headphones(hp);                     /* only sets a flag: LVGL runs in one task */
        vTaskDelay(pdMS_TO_TICKS(10));
    }
}

static void gpio_setup(void) {
    gpio_config_t out = { .mode = GPIO_MODE_OUTPUT,
        .pin_bit_mask = 1ULL<<PIN_ROW_A | 1ULL<<PIN_ROW_B | 1ULL<<PIN_ROW_C | 1ULL<<PIN_ROW_EN |
                        1ULL<<PIN_SR_LOAD | 1ULL<<PIN_AMP_SDZ };
    gpio_config(&out);
    gpio_config_t in = { .mode = GPIO_MODE_INPUT, .pull_up_en = 1, .pin_bit_mask = 1ULL<<PIN_HP_DETECT };
    gpio_config(&in);
    gpio_set_level(PIN_AMP_SDZ, 0);            /* amp off until audio runs: no pop */
    spi_bus_config_t bus = { .sclk_io_num = PIN_SR_CLK, .miso_io_num = PIN_SR_DATA, .mosi_io_num = -1,
                             .quadwp_io_num = -1, .quadhd_io_num = -1 };
    spi_bus_initialize(SPI2_HOST, &bus, SPI_DMA_DISABLED);
    spi_device_interface_config_t dev = { .clock_speed_hz = 10 * 1000 * 1000, .mode = 2, .spics_io_num = -1, .queue_size = 1 };
    spi_bus_add_device(SPI2_HOST, &dev, &sr);
    adc_oneshot_unit_init_cfg_t ac = { .unit_id = ADC_UNIT_1 };
    adc_oneshot_new_unit(&ac, &adc);
    adc_oneshot_chan_cfg_t ch = { .atten = ADC_ATTEN_DB_12, .bitwidth = ADC_BITWIDTH_12 };
    adc_oneshot_config_channel(adc, ADC_CH_PEDAL, &ch);
    adc_oneshot_config_channel(adc, ADC_CH_VOLUME, &ch);
}

void app_main(void) {
    kq = xQueueCreate(64, sizeof(kev_t));
    gpio_setup();
    engine_init();
    settings_load();                           /* NVS: voice, tuning, touch ... */
    audio_init();
    ui_init();                                 /* display, touch, LVGL, screens */
    xTaskCreatePinnedToCore(audio_task,  "audio",  4096, NULL, 22, NULL, 1);
    xTaskCreatePinnedToCore(scan_task,   "scan",   3072, NULL, 20, &scan_handle, 0);
    xTaskCreatePinnedToCore(analog_task, "analog", 3072, NULL, 5,  NULL, 0);
    vTaskDelay(pdMS_TO_TICKS(300));
    gpio_set_level(PIN_AMP_SDZ, 1);            /* un-mute after the DAC is running */
    for (;;) {                                 /* the only task that touches LVGL */
        ui_panel(panel_bits);                  /* panel buttons -> actions */
        ui_tick();                             /* LVGL timer handler       */
        vTaskDelay(pdMS_TO_TICKS(5));
    }
}
