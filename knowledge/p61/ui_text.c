/* ui_text.c - every word on the screen, in three languages.
 * Change a translation here and nowhere else. Words marked "check"
 * should be confirmed with Rwandan music teachers.                  */
typedef enum { L_RW, L_EN, L_FR, L_COUNT } lang_t;
typedef enum { T_PLAY, T_VOICES, T_SOUND, T_RHYTHM, T_RECORD, T_LEARN, T_SETTINGS,
               T_VOLUME, T_TEMPO, T_TRANSPOSE, T_SPLIT, T_LAYER, T_HEADPHONES, T_COUNT } text_t;

static const char *TEXT[T_COUNT][L_COUNT] = {
    /*               Ikinyarwanda        English            Francais        */
    [T_PLAY]      = {"Gucuranga",        "Play",            "Jouer"},
    [T_VOICES]    = {"Amajwi",           "Voices",          "Sons"},
    [T_SOUND]     = {"Ijwi",             "Sound",           "Son"},
    [T_RHYTHM]    = {"Injyana",          "Rhythm",          "Rythme"},
    [T_RECORD]    = {"Gufata amajwi",    "Record",          "Enregistrer"},
    [T_LEARN]     = {"Kwiga",            "Learn",           "Apprendre"},
    [T_SETTINGS]  = {"Igenamiterere",    "Settings",        "R\xC3\xA9glages"},
    [T_VOLUME]    = {"Ingano y'ijwi",    "Volume",          "Volume"},
    [T_TEMPO]     = {"Umuvuduko",        "Tempo",           "Tempo"},
    [T_TRANSPOSE] = {"Iyimurangeno",     "Transpose",       "Transposer"},
    [T_SPLIT]     = {"Gutandukanya",     "Split",           "Partage"},
    [T_LAYER]     = {"Guhuza",           "Layer",           "Superposer"},
    [T_HEADPHONES]= {"Utwumvirizo",      "Headphones",      "Casque"},   /* check */
};
static lang_t lang = L_RW;
const char *tr(text_t t) { return TEXT[t][lang]; }
void ui_set_language(int l) { if (l >= 0 && l < L_COUNT) lang = (lang_t)l; }
