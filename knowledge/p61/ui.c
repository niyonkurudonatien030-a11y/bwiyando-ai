/* ui.c - Bwiyando P61 control panel (LVGL 9, ST7796S 480x320, FT6336U touch)
 * Screens: Play, Voices, Sound, Rhythm, Record, Learn, Settings.            */
#include "lvgl.h"
#include "esp_lcd_panel_io.h"
#include "esp_lcd_panel_ops.h"
#include "esp_lcd_st7796.h"
#include "esp_lcd_touch_ft5x06.h"
#include "driver/spi_master.h"
#include "driver/i2c_master.h"
#include "esp_heap_caps.h"
#include "engine.h"
#include "pins.h"
#include "ui.h"

/* ---------- house colours (the five book colours on a dark ground) ---------- */
#define C_BG     lv_color_hex(0x14100C)
#define C_PANEL  lv_color_hex(0x1F1914)
#define C_INK    lv_color_hex(0xF6EFE6)
#define C_MUTE   lv_color_hex(0xA8977F)
#define C_RED    lv_color_hex(0xE63946)
#define C_ORANGE lv_color_hex(0xF77F00)
#define C_GOLD   lv_color_hex(0xFCBF49)
#define C_GREEN  lv_color_hex(0x2A9D8F)
#define C_BLUE   lv_color_hex(0x3A86FF)

static esp_lcd_panel_handle_t panel;
static esp_lcd_touch_handle_t touch;
static lv_obj_t *scr_tab[7], *tabbar, *lbl_voice, *lbl_transpose, *bar_volume, *lbl_poly;
static lv_style_t st_card, st_btn, st_btn_on;
static const char *VOICE_NAME[V_COUNT] = {"Grand Piano", "Bright Piano", "Electric Piano",
                                          "Organ", "Strings", "Inanga"};

/* ---------- display driver: LVGL draws into a buffer, we push it over SPI ---------- */
static void flush_cb(lv_display_t *d, const lv_area_t *a, uint8_t *px) {
    lv_draw_sw_rgb565_swap(px, lv_area_get_size(a));          /* panel wants big-endian */
    esp_lcd_panel_draw_bitmap(panel, a->x1, a->y1, a->x2 + 1, a->y2 + 1, px);
}
static bool flush_done(esp_lcd_panel_io_handle_t io, esp_lcd_panel_io_event_data_t *e, void *ctx) {
    lv_display_flush_ready((lv_display_t *)ctx);              /* DMA finished */
    return false;
}
static void touch_cb(lv_indev_t *in, lv_indev_data_t *data) {
    uint16_t x, y; uint8_t n = 0;
    esp_lcd_touch_read_data(touch);
    esp_lcd_touch_get_coordinates(touch, &x, &y, NULL, &n, 1);
    data->state = n ? LV_INDEV_STATE_PRESSED : LV_INDEV_STATE_RELEASED;
    if (n) { data->point.x = x; data->point.y = y; }
}

static lv_display_t *display_init(void) {
    spi_bus_config_t bus = { .sclk_io_num = PIN_LCD_SCK, .mosi_io_num = PIN_LCD_MOSI, .miso_io_num = -1,
                             .quadwp_io_num = -1, .quadhd_io_num = -1, .max_transfer_sz = 480 * 40 * 2 };
    spi_bus_initialize(SPI3_HOST, &bus, SPI_DMA_CH_AUTO);
    lv_display_t *disp = lv_display_create(480, 320);
    esp_lcd_panel_io_handle_t io;
    esp_lcd_panel_io_spi_config_t ioc = { .dc_gpio_num = PIN_LCD_DC, .cs_gpio_num = PIN_LCD_CS,
        .pclk_hz = 40 * 1000 * 1000, .lcd_cmd_bits = 8, .lcd_param_bits = 8, .spi_mode = 0,
        .trans_queue_depth = 10, .on_color_trans_done = flush_done, .user_ctx = disp };
    esp_lcd_new_panel_io_spi((esp_lcd_spi_bus_handle_t)SPI3_HOST, &ioc, &io);
    esp_lcd_panel_dev_config_t pc = { .reset_gpio_num = PIN_LCD_RST, .bits_per_pixel = 16,
                                      .rgb_ele_order = LCD_RGB_ELEMENT_ORDER_BGR };
    esp_lcd_new_panel_st7796(io, &pc, &panel);
    esp_lcd_panel_reset(panel); esp_lcd_panel_init(panel);
    esp_lcd_panel_swap_xy(panel, true); esp_lcd_panel_mirror(panel, true, false);  /* landscape */
    esp_lcd_panel_disp_on_off(panel, true);
    /* two partial buffers of 40 lines in internal RAM (DMA-capable) */
    size_t sz = 480 * 40 * 2;
    void *b1 = heap_caps_malloc(sz, MALLOC_CAP_DMA), *b2 = heap_caps_malloc(sz, MALLOC_CAP_DMA);
    lv_display_set_buffers(disp, b1, b2, sz, LV_DISPLAY_RENDER_MODE_PARTIAL);
    lv_display_set_flush_cb(disp, flush_cb);
    return disp;
}

static void touch_init(void) {
    i2c_master_bus_handle_t i2c;
    i2c_master_bus_config_t bc = { .i2c_port = 0, .sda_io_num = PIN_TOUCH_SDA, .scl_io_num = PIN_TOUCH_SCL,
                                   .clk_source = I2C_CLK_SRC_DEFAULT, .flags.enable_internal_pullup = 1 };
    i2c_new_master_bus(&bc, &i2c);
    esp_lcd_panel_io_handle_t tio;
    esp_lcd_panel_io_i2c_config_t tc = ESP_LCD_TOUCH_IO_I2C_FT5x06_CONFIG();
    tc.scl_speed_hz = 400000;
    esp_lcd_new_panel_io_i2c(i2c, &tc, &tio);
    esp_lcd_touch_config_t cfgt = { .x_max = 480, .y_max = 320, .int_gpio_num = PIN_TOUCH_INT,
                                    .rst_gpio_num = -1, .flags.swap_xy = 1, .flags.mirror_x = 1 };
    esp_lcd_touch_new_i2c_ft5x06(tio, &cfgt, &touch);
    lv_indev_t *in = lv_indev_create();
    lv_indev_set_type(in, LV_INDEV_TYPE_POINTER);
    lv_indev_set_read_cb(in, touch_cb);
}

/* ---------- styles ---------- */
static void styles_init(void) {
    lv_style_init(&st_card);
    lv_style_set_bg_color(&st_card, C_PANEL); lv_style_set_radius(&st_card, 10);
    lv_style_set_border_width(&st_card, 0);   lv_style_set_pad_all(&st_card, 8);
    lv_style_set_text_color(&st_card, C_INK);
    lv_style_init(&st_btn);
    lv_style_set_bg_color(&st_btn, lv_color_hex(0x2A221B)); lv_style_set_radius(&st_btn, 8);
    lv_style_set_text_color(&st_btn, C_INK);
    lv_style_init(&st_btn_on);
    lv_style_set_bg_color(&st_btn_on, C_GOLD); lv_style_set_text_color(&st_btn_on, lv_color_hex(0x1A1108));
}

/* ---------- tab bar: seven tabs, one screen each ---------- */
static const char *TAB_NAME[7] = {"Play", "Voices", "Sound", "Rhythm", "Record", "Learn", "Settings"};
static void show_tab(int i) {
    for (int k = 0; k < 7; k++) lv_obj_add_flag(scr_tab[k], LV_OBJ_FLAG_HIDDEN);
    lv_obj_remove_flag(scr_tab[i], LV_OBJ_FLAG_HIDDEN);
    for (int k = 0; k < 7; k++) {
        lv_obj_t *b = lv_obj_get_child(tabbar, k);
        lv_obj_set_style_bg_opa(b, k == i ? LV_OPA_COVER : LV_OPA_TRANSP, 0);
    }
}
static void tab_cb(lv_event_t *e) { show_tab((int)(intptr_t)lv_event_get_user_data(e)); }
static void build_tabbar(lv_obj_t *root) {
    tabbar = lv_obj_create(root);
    lv_obj_set_size(tabbar, 480, 46); lv_obj_align(tabbar, LV_ALIGN_BOTTOM_MID, 0, 0);
    lv_obj_set_flex_flow(tabbar, LV_FLEX_FLOW_ROW);
    lv_obj_set_style_pad_all(tabbar, 0, 0); lv_obj_set_style_bg_color(tabbar, lv_color_hex(0x0D0A08), 0);
    for (int i = 0; i < 7; i++) {
        lv_obj_t *b = lv_button_create(tabbar);
        lv_obj_set_flex_grow(b, 1); lv_obj_set_height(b, 46);
        lv_obj_set_style_bg_color(b, C_PANEL, 0); lv_obj_set_style_radius(b, 0, 0);
        lv_obj_t *l = lv_label_create(b); lv_label_set_text(l, TAB_NAME[i]); lv_obj_center(l);
        lv_obj_set_style_text_font(l, &lv_font_montserrat_12, 0);
        lv_obj_add_event_cb(b, tab_cb, LV_EVENT_CLICKED, (void *)(intptr_t)i);
    }
}

/* ---------- Play screen ---------- */
static void build_play(lv_obj_t *s) {
    lv_obj_t *small = lv_label_create(s); lv_label_set_text(small, "Voice");
    lv_obj_set_style_text_color(small, C_MUTE, 0); lv_obj_set_pos(small, 12, 8);
    lbl_voice = lv_label_create(s);
    lv_obj_set_style_text_font(lbl_voice, &lv_font_montserrat_32, 0);
    lv_obj_set_style_text_color(lbl_voice, C_INK, 0); lv_obj_set_pos(lbl_voice, 12, 24);
    lv_obj_t *tc = lv_obj_create(s); lv_obj_add_style(tc, &st_card, 0);
    lv_obj_set_size(tc, 118, 76); lv_obj_align(tc, LV_ALIGN_TOP_RIGHT, -12, 8);
    lbl_transpose = lv_label_create(tc);
    lv_obj_set_style_text_font(lbl_transpose, &lv_font_montserrat_28, 0); lv_obj_center(lbl_transpose);
    lv_obj_t *vc = lv_obj_create(s); lv_obj_add_style(vc, &st_card, 0);
    lv_obj_set_size(vc, 145, 46); lv_obj_set_pos(vc, 12, 100);
    bar_volume = lv_bar_create(vc); lv_obj_set_size(bar_volume, 125, 8); lv_obj_align(bar_volume, LV_ALIGN_BOTTOM_MID, 0, 0);
    lv_obj_set_style_bg_color(bar_volume, C_RED, LV_PART_INDICATOR);
    lbl_poly = lv_label_create(s); lv_obj_set_pos(lbl_poly, 330, 112);
}

/* ---------- Voices screen: six tiles ---------- */
static lv_obj_t *tile[V_COUNT];
static const uint32_t VOICE_COL[V_COUNT] = {0xE63946, 0xF77F00, 0xFCBF49, 0x2A9D8F, 0x3A86FF, 0x95D5B2};
static void voice_cb(lv_event_t *e) {
    int v = (int)(intptr_t)lv_event_get_user_data(e);
    ui_select_voice(v);
}
void ui_select_voice(int v) {
    cfg.patch = v;                                   /* the engine reads this */
    lv_label_set_text(lbl_voice, VOICE_NAME[v]);
    for (int k = 0; k < V_COUNT; k++)
        lv_obj_set_style_border_width(tile[k], k == v ? 2 : 0, 0);
    leds_show_voice(v);                              /* light the panel button */
    settings_save_later();                           /* remember after 2 s    */
}
static void build_voices(lv_obj_t *s) {
    for (int k = 0; k < V_COUNT; k++) {
        tile[k] = lv_button_create(s); lv_obj_add_style(tile[k], &st_card, 0);
        lv_obj_set_size(tile[k], 146, 72);
        lv_obj_set_pos(tile[k], 12 + (k % 3) * 154, 36 + (k / 3) * 80);
        lv_obj_set_style_border_color(tile[k], lv_color_hex(VOICE_COL[k]), 0);
        lv_obj_t *l = lv_label_create(tile[k]); lv_label_set_text(l, VOICE_NAME[k]);
        lv_obj_add_event_cb(tile[k], voice_cb, LV_EVENT_CLICKED, (void *)(intptr_t)k);
    }
}

/* ---------- Sound screen: a slider changes the engine at once ---------- */
static void slider_cb(lv_event_t *e) {
    lv_obj_t *sl = lv_event_get_target(e);
    float *target = lv_event_get_user_data(e);
    int v = lv_slider_get_value(sl);                 /* 0..100 or -12..+12 */
    *target = (target == &cfg.reverb) ? v / 100.0f : (float)v;
}
static void add_slider(lv_obj_t *s, const char *name, int x, int y, int lo, int hi, int val, float *target) {
    lv_obj_t *c = lv_obj_create(s); lv_obj_add_style(c, &st_card, 0);
    lv_obj_set_size(c, 222, 54); lv_obj_set_pos(c, x, y);
    lv_obj_t *l = lv_label_create(c); lv_label_set_text(l, name); lv_obj_align(l, LV_ALIGN_TOP_LEFT, 0, 0);
    lv_obj_t *sl = lv_slider_create(c); lv_obj_set_width(sl, 200); lv_obj_align(sl, LV_ALIGN_BOTTOM_MID, 0, -4);
    lv_slider_set_range(sl, lo, hi); lv_slider_set_value(sl, val, LV_ANIM_OFF);
    lv_obj_set_style_bg_color(sl, C_GOLD, LV_PART_INDICATOR);
    lv_obj_add_event_cb(sl, slider_cb, LV_EVENT_VALUE_CHANGED, target);
}
static void build_sound(lv_obj_t *s) {
    add_slider(s, "Reverb",         12, 36,   0, 100, 25, &cfg.reverb);
    add_slider(s, "Bass (200 Hz)",  246, 36, -12, 12, 0, &cfg.bass);
    add_slider(s, "Treble (4 kHz)", 12, 98,  -12, 12, 0, &cfg.treble);
}

/* ---------- physical panel buttons (bits from the 74HC165 chain) ---------- */
enum { B_GRAND, B_BRIGHT, B_EPIANO, B_ORGAN, B_STRINGS, B_INANGA, B_BACK, B_METRO,
       B_REC, B_PLAY, B_TDOWN, B_TUP, B_FUNC, B_ENTER, B_POWER, B_SPARE };
void ui_panel(uint32_t bits) {
    static uint32_t last = 0xFFFFFFFF;
    uint32_t pressed = last & ~bits;                 /* 1 -> 0 = just pressed */
    last = bits;
    for (int b = 0; b < 16; b++) {
        if (!(pressed >> b & 1)) continue;
        if (b <= B_INANGA)      { ui_select_voice(b); show_tab(0); }
        else if (b == B_TDOWN && cfg.transpose > -12) cfg.transpose--;
        else if (b == B_TUP   && cfg.transpose <  12) cfg.transpose++;
        else if (b == B_METRO)  metronome_toggle();
        else if (b == B_REC)    recorder_toggle_record();
        else if (b == B_PLAY)   recorder_toggle_play();
        else if (b == B_FUNC)   show_tab(6);
        else if (b == B_BACK)   show_tab(0);
        else if (b == B_POWER)  power_standby();
    }
    if (pressed) lv_label_set_text_fmt(lbl_transpose, "%+d", cfg.transpose);
}

void ui_init(void) {
    lv_init();
    lv_display_t *d = display_init();
    touch_init();
    styles_init();
    lv_obj_t *root = lv_display_get_screen_active(d);
    lv_obj_set_style_bg_color(root, C_BG, 0);
    for (int i = 0; i < 7; i++) {
        scr_tab[i] = lv_obj_create(root);
        lv_obj_set_size(scr_tab[i], 480, 250); lv_obj_set_pos(scr_tab[i], 0, 24);
        lv_obj_set_style_bg_opa(scr_tab[i], LV_OPA_TRANSP, 0); lv_obj_set_style_border_width(scr_tab[i], 0, 0);
    }
    build_play(scr_tab[0]); build_voices(scr_tab[1]); build_sound(scr_tab[2]);
    build_rhythm(scr_tab[3]); build_record(scr_tab[4]); build_learn(scr_tab[5]); build_settings(scr_tab[6]);
    build_statusbar(root); build_tabbar(root);
    ui_select_voice(cfg.patch); show_tab(0);
}

void ui_tick(void) {
    static uint32_t n;
    lv_tick_inc(5);
    lv_timer_handler();
    if (++n % 20 == 0) {                             /* 10 times a second */
        lv_bar_set_value(bar_volume, (int)(cfg.volume * 100), LV_ANIM_OFF);
        lv_label_set_text_fmt(lbl_poly, "%d / %d", voices_active(), MAX_VOICES);
    }
}
