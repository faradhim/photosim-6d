/*
 * DRJS PhotoSim for EOS 6D - film looks for Magic Lantern
 *
 * A film is a tone curve and colour table of its own, plus contrast, sharpness,
 * saturation, colour tone and white-balance shift. It goes into User Def. 3;
 * the other Picture Styles are left alone. The design follows the a7S app.
 *
 * This program is free software; you can redistribute it and/or modify it
 * under the terms of the GNU General Public License, version 2 or later.
 */

/* At -Os, gcc divides by constants through __aeabi_idiv, which older Magic
 * Lantern builds may not offer to modules. At -O2 it multiplies instead. */
#pragma GCC optimize ("O2")

#include <module.h>
#include <dryos.h>
#include <menu.h>
#include <config.h>
#include <property.h>
#include <bmp.h>
#include <string.h>

#include "layout.h"

/* ------------------------------------------------------------------ */
/* Magic Lantern functions that older builds may not export.           */
/* The module loader sets missing weak symbols to NULL.                */
/* ------------------------------------------------------------------ */

extern uint8_t *bmp_vram(void) __attribute__((weak));
extern void __mem_free(void *buf) __attribute__((weak));
extern void canon_gui_disable_front_buffer(void) __attribute__((weak));
extern void canon_gui_enable_front_buffer(int also_redraw) __attribute__((weak));
extern int menu_redraw_blocked;

/* ------------------------------------------------------------------ */
/* Property numbers of the EOS 6D. Modules are built for every camera,  */
/* so property.h does not define the ones that differ between cameras.  */
/* ------------------------------------------------------------------ */

#undef  PROP_PICTURE_STYLE
#define PROP_PICTURE_STYLE                0x80000028
#undef  PROP_PICSTYLE_SETTINGS_USERDEF3
#define PROP_PICSTYLE_SETTINGS_USERDEF3   0x02060009
#undef  PROP_PICSTYLE_OF_USERDEF3
#define PROP_PICSTYLE_OF_USERDEF3         0x0206000c
#undef  PROP_FOLDER_NUMBER_B
#define PROP_FOLDER_NUMBER_B              0x02010001
#undef  PROP_FILE_NUMBER_B
#define PROP_FILE_NUMBER_B                0x02010004

/* ------------------------------------------------------------------ */
/* Films                                                               */
/* ------------------------------------------------------------------ */

enum { STOCK, TRIPAN, PORTRAIT, VELVET, KCHROME, FILMS };

struct film
{
    const char *name;
    uint32_t base;          /* Canon Picture Style */
    int8_t contrast, sharpness, saturation, tone, wb_ba, wb_gm;
};

static const struct film films[FILMS] = {
    [STOCK]    = { "Stock",        0x81, 0, 3,  0,  0,  0,  0 },
    [TRIPAN]   = { "Tri-Pan 400",  0x86, 2, 4,  0,  0,  0,  0 },
    [PORTRAIT] = { "Portrait 400", 0x85, 1, 3, -2,  1,  1,  0 },
    [VELVET]   = { "Velvet 50",    0x81, 2, 4,  3,  0, -1, -1 },
    [KCHROME]  = { "K-Chrome 64",  0x81, 2, 4,  2, -1,  1,  0 },
};

/* order of the frames on the strip */
static const uint8_t frame_film[FILMS] = { TRIPAN, PORTRAIT, VELVET, KCHROME, STOCK };

static int film_frame(int film)
{
    for (int i = 0; i < FILMS; i++)
        if (frame_film[i] == film) return i;
    return FILMS - 1;
}

/* A film always goes into User Def. 3. No other Picture Style is changed.
 * Stock empties User Def. 3 and switches to Canon's Standard. */
#define FILM_STYLE  0x23
#define STOCK_STYLE 0x81

/* the film in User Def. 3; it keeps the name from when there were three slots */
static CONFIG_INT("photosim.slot3", saved_film, STOCK);

static int loaded_film(void)
{
    return saved_film >= STOCK && saved_film < FILMS ? saved_film : STOCK;
}

static const char *style_name(uint32_t style)
{
    switch (style)
    {
        case 0x81: return "Standard";
        case 0x82: return "Portrait";
        case 0x83: return "Landscape";
        case 0x84: return "Neutral";
        case 0x85: return "Faithful";
        case 0x86: return "Monochrome";
        case 0x87: return "Auto";
        case 0x21: return "User Def. 1";
        case 0x22: return "User Def. 2";
        case 0x23: return "User Def. 3";
        case 0x41: case 0x42: case 0x43: return "Film data";
        default:   return "?";
    }
}

/* ------------------------------------------------------------------ */
/* Camera state, kept up to date by Canon's properties                 */
/* ------------------------------------------------------------------ */

/* contrast, sharpness, saturation, colour tone, filter effect, toning effect */
#define SETTINGS_LEN 24
#define FILTER_NONE 0
#define TONING_NONE 0

static volatile uint32_t cur_style = 0xFFFFFFFF;
static volatile int recording;
static volatile int cur_iso;
static volatile int wb_ba, wb_gm;
static volatile int wb_known;                   /* bit 0: BA, bit 1: GM */
static int32_t  known_settings[SETTINGS_LEN / 4];
static uint32_t known_settings_len;
static volatile uint32_t user_base;
static volatile uint32_t user_base_len;

/* the film the camera is shooting with now, or -1 */
static int active_film(void)
{
    int film = loaded_film();
    return cur_style == (film == STOCK ? STOCK_STYLE : FILM_STYLE) ? film : -1;
}

PROP_HANDLER(PROP_PICTURE_STYLE)                { cur_style = buf[0]; }
PROP_HANDLER(PROP_MVR_REC_START)                { recording = buf[0]; }
PROP_HANDLER(PROP_ISO)                          { cur_iso = buf[0]; }
PROP_HANDLER(PROP_WBS_BA)                       { wb_ba = (int8_t) buf[0]; wb_known |= 1; }
PROP_HANDLER(PROP_WBS_GM)                       { wb_gm = (int8_t) buf[0]; wb_known |= 2; }
PROP_HANDLER(PROP_PICSTYLE_OF_USERDEF3)         { user_base = buf[0]; user_base_len = len; }
PROP_HANDLER(PROP_PICSTYLE_SETTINGS_USERDEF3)
{
    if (len != SETTINGS_LEN) return;
    memcpy(known_settings, buf, len);
    known_settings_len = len;
}

/* ------------------------------------------------------------------ */
/* Reading saved settings from the camera                              */
/* ------------------------------------------------------------------ */

/* Canon's PROP_GetMulticastProperty in firmware 1.1.6: finds the saved value
 * of a property and returns 0, or an error code. It can wait up to a second
 * and must not be called from a property handler.
 *
 * It is called at its ROM address because Magic Lantern does not offer it,
 * and a handler would never be called: on the 6D, Magic Lantern registers its
 * property list once, before modules load. */
#define GET_PROPERTY_ADDR 0xFF1304D4
typedef int (*get_property_t)(uint32_t property, void **data, uint32_t *len);

/* is this the firmware whose code was checked? */
static int get_property_known(void)
{
    static const uint32_t start[4] = { 0xE92D41F0, 0xE1A08000, 0xE1A05001, 0xE24DD018 };
    return memcmp((const void *) GET_PROPERTY_ADDR, start, sizeof(start)) == 0;
}

/* Copies a saved property. Returns its length, or minus the error code. */
static int read_property(uint32_t property, void *out, int max)
{
    void *data = NULL;
    uint32_t len = 0;
    int err = ((get_property_t) GET_PROPERTY_ADDR)(property, &data, &len);
    if (err) return err > 0 ? -err : err;
    if (!data) return 0;
    memcpy(out, data, MIN(len, (uint32_t) max));
    return len;
}

/* ------------------------------------------------------------------ */
/* Loading a film into the camera                                      */
/* ------------------------------------------------------------------ */

static void write_settings(const struct film *f)
{
    static int32_t s[SETTINGS_LEN / 4];     /* static: read by another task */
    int known = known_settings_len == SETTINGS_LEN;

    if (known)
    {
        memcpy(s, known_settings, SETTINGS_LEN);
    }
    else
    {
        s[2] = s[3] = 0;
        s[4] = s[5] = 0xDEADBEEF;           /* Canon's "not used" marker in colour */
    }

    s[0] = COERCE(f->contrast, -4, 4);
    s[1] = COERCE(f->sharpness, 0, 7);
    s[2] = COERCE(f->saturation, -4, 4);
    s[3] = COERCE(f->tone, -4, 4);
    if (f->base == 0x86)
    {
        /* In a black-and-white style these are the filter and toning effects.
         * A value left over from a colour style tints the picture (0.72: green). */
        s[4] = FILTER_NONE;
        s[5] = TONING_NONE;
    }

    if (known && memcmp(s, known_settings, SETTINGS_LEN) == 0) return;
    prop_request_change(PROP_PICSTYLE_SETTINGS_USERDEF3, s, SETTINGS_LEN);
    msleep(150);
}

static void write_base(uint32_t base)
{
    static uint32_t value;

    if (user_base_len == 4 && user_base == base) return;
    value = base;
    prop_request_change(PROP_PICSTYLE_OF_USERDEF3, &value, 4);
    msleep(150);
}

static void write_wb_shift(int ba, int gm)
{
    static int value_ba, value_gm;

    if (!(wb_known & 1) || wb_ba != ba)
    {
        value_ba = ba;
        prop_request_change(PROP_WBS_BA, &value_ba, 4);
        msleep(50);
    }
    if (!(wb_known & 2) || wb_gm != gm)
    {
        value_gm = gm;
        prop_request_change(PROP_WBS_GM, &value_gm, 4);
        msleep(50);
    }
}

#define DATA_DIR "ML/DATA/PHOTOSIM/"

/* A film's own curve and colours: 16,704 bytes that the camera keeps for User
 * Def. 3 after power-off, as EOS Utility stores them.
 *
 * The camera wants the two color tables in there scrambled. LOOK1-4.BIN hold
 * them unscrambled, and the camera's own firmware scrambles them just before
 * they are stored, so no key is in this module or in the files.
 *
 * Canon's prop_request_change is called at its ROM address, because Magic
 * Lantern's refuses a property that it has no handler for.
 *
 * Tri-Pan's look is a colour style with a grey table: the camera ignores the
 * custom table of a Monochrome style. */
#define LOOK_LEN 16704
#define LOOK_NAME 4                     /* where the film's name is */
#define PROP_LOOK_VALID 0x04010004
#define PROP_LOOK_DATA  0x04010005
#define LOOK_BASE       0x43            /* "use the custom data of User Def. 3" */
#define REQUEST_CHANGE_ADDR 0xFF12FD6C
typedef void (*request_change_t)(uint32_t property, const void *data, uint32_t len);

static uint8_t look_data[LOOK_LEN] __attribute__((aligned(4)));

/* A LOOK file: the start of the data with the two tables unscrambled, then two
 * check values, for the file and for the finished data. */
#define TABLE_LEN    0x1000
#define TABLE_1      0x140
#define TABLE_2      (TABLE_1 + TABLE_LEN)
#define TABLES_END   (TABLE_2 + TABLE_LEN)
#define FILE_LEN     (TABLES_END + 8)

/* Canon's function that scrambles or unscrambles a table in place, and the
 * place in Canon's code that calls it for a custom style's two tables. The
 * numbers it passes are read from there. */
#define SCRAMBLE_ADDR      0xFF5EF044
#define SCRAMBLE_BODY_ADDR 0xFF5EEFCC
#define SCRAMBLE_CALL_ADDR 0xFF463688
#define SCRAMBLE_ARGS_ADDR 0xFF463784
typedef void (*scramble_t)(void *table, uint32_t len, uint32_t start);

static int request_change_known(void)
{
    static const uint32_t start[4] = { 0xE92D43F8, 0xE1A07000, 0xE282800C, 0xE1A09001 };
    return memcmp((const void *) REQUEST_CHANGE_ADDR, start, sizeof(start)) == 0;
}

static int scramble_known(void)
{
    static const uint32_t entry[1] = { 0xEAFFFFE0 };
    static const uint32_t body[4]  = { 0xE92D47F0, 0xE59F7070, 0xE1A06001, 0xE1A05000 };
    static const uint32_t call[5]  = { 0xE7950104, 0xE59F20F0, 0xE2800004, 0xE3A01A01, 0xEB062E69 };
    return memcmp((const void *) SCRAMBLE_ADDR, entry, sizeof(entry)) == 0
        && memcmp((const void *) SCRAMBLE_BODY_ADDR, body, sizeof(body)) == 0
        && memcmp((const void *) SCRAMBLE_CALL_ADDR, call, sizeof(call)) == 0;
}

static uint32_t check_value(const void *data, int len)
{
    const uint32_t *w = data;
    uint32_t sum = 0;
    for (int i = 0; i < len / 4; i++) sum = ((sum << 5) | (sum >> 27)) + w[i];
    return sum;
}

/* does the camera hold exactly this value? */
static int property_is(uint32_t property, const void *want, uint32_t len)
{
    void *data = NULL;
    uint32_t have = 0;
    int err = ((get_property_t) GET_PROPERTY_ADDR)(property, &data, &have);
    return !err && data && have == len && memcmp(data, want, len) == 0;
}

/* writes a value unless it is there already, and reads it back */
static int store_property(uint32_t property, const void *value, uint32_t len)
{
    if (property_is(property, value, len)) return 1;
    if (recording) return 0;
    ((request_change_t) REQUEST_CHANGE_ADDR)(property, value, len);
    for (int i = 0; i < 20; i++)
    {
        msleep(100);
        if (property_is(property, value, len)) return 1;
    }
    return 0;
}

static int read_whole_file(const char *path, void *out, int len)
{
    int size = 0;
    uint8_t *file = read_entire_file(path, &size);
    if (!file) return 0;
    if (size == len) memcpy(out, file, len);
    if (__mem_free) __mem_free(file);
    return size == len;
}

/* what User Def. 3 held before the first write */
#define ORIGINAL_PATH DATA_DIR "STYLE3.BIN"

/* reads the slot's original data; blank if there is no copy */
static void read_original(void)
{
    if (!read_whole_file(ORIGINAL_PATH, look_data, LOOK_LEN))
        memset(look_data, 0, LOOK_LEN);
}

static void look_note(const char *film, const char *result)
{
    FILE *f = FIO_CreateFileOrAppend(DATA_DIR "WRITE.TXT");
    if (!f || f == (FILE *) -1) return;
    my_fprintf(f, "PhotoSim 0.86, %s: %s\n", film, result);
    FIO_CloseFile(f);
}

/* puts back what the slot held; returns 1 if the camera kept it */
static int restore_original(void)
{
    static const uint32_t invalid = 0;
    int ok = store_property(PROP_LOOK_VALID, &invalid, 4);
    read_original();
    return store_property(PROP_LOOK_DATA, look_data, LOOK_LEN) && ok;
}

/* Puts the film's data in look_data, ready to store. Returns NULL, or what is
 * wrong. Nothing has been written to the camera by then. */
static const char *prepare_look(int film)
{
    static char path[] = DATA_DIR "LOOK1.BIN";
    const uint32_t *start = (const uint32_t *) SCRAMBLE_ARGS_ADDR;
    uint32_t file_check, data_check;

    path[sizeof(path) - 6] = '0' + film;
    if (!read_whole_file(path, look_data, FILE_LEN))
        return "nothing written, LOOK file is missing or not for this version";
    memcpy(&file_check, look_data + TABLES_END, 4);
    memcpy(&data_check, look_data + TABLES_END + 4, 4);
    if (check_value(look_data, TABLES_END) != file_check)
        return "nothing written, LOOK file is damaged";

    ((scramble_t) SCRAMBLE_ADDR)(look_data + TABLE_1, TABLE_LEN, start[0]);
    ((scramble_t) SCRAMBLE_ADDR)(look_data + TABLE_2, TABLE_LEN, start[1]);
    memcpy(look_data + TABLES_END, look_data + TABLE_1, 2 * TABLE_LEN);
    if (check_value(look_data, LOOK_LEN) != data_check)
        return "nothing written, the camera prepared the film differently";
    return NULL;
}

/* Returns 1 if User Def. 3 can be switched to the film's own data. */
static int store_look(int film)
{
    static const uint32_t valid = 1;
    const char *result;
    uint32_t size = 0;

    if (!get_property_known() || !request_change_known() || !scramble_known())
        result = "nothing written, not firmware 1.1.6";
    else if (FIO_GetFileSize(ORIGINAL_PATH, &size) != 0 || size != LOOK_LEN)
        result = "nothing written, STYLE3.BIN is missing";
    else if (!(result = prepare_look(film)))
    {
        if (store_property(PROP_LOOK_DATA, look_data, LOOK_LEN)
         && store_property(PROP_LOOK_VALID, &valid, 4))
        {
            look_note(films[film].name, "stored and checked");
            return 1;
        }
        result = restore_original()
               ? "the camera did not keep the film, original put back"
               : "the camera did not keep the film, original NOT put back";
    }
    look_note(films[film].name, result);
    return 0;
}

/* Undo. Only when the slot no longer uses the custom data. */
static void remove_look(void)
{
    static const uint32_t valid = 1;
    if (!get_property_known() || !request_change_known()) return;
    if (!property_is(PROP_LOOK_VALID, &valid, 4)) return;
    look_note("Stock", restore_original() ? "original put back" : "original NOT put back");
}

/* Returns 1 once the camera reports the film's Picture Style. */
static int apply_film(int film)
{
    static uint32_t style;
    const struct film *f = &films[film];

    if (recording) return 0;

    saved_film = film;
    if (film != STOCK && store_look(film))
    {
        write_base(LOOK_BASE);
    }
    else
    {
        write_base(f->base);
        /* never while the slot still uses it */
        for (int i = 0; i < 20 && user_base != f->base; i++) msleep(50);
        if (film == STOCK && user_base == f->base) remove_look();
    }
    write_settings(f);
    write_wb_shift(f->wb_ba, f->wb_gm);

    if (recording) return 0;
    style = film == STOCK ? STOCK_STYLE : FILM_STYLE;
    prop_request_change(PROP_PICTURE_STYLE, &style, 4);

    for (int i = 0; i < 20 && cur_style != style; i++) msleep(50);
    return cur_style == style;
}

/* ------------------------------------------------------------------ */
/* Shot log: ML/DATA/PHOTOSIM/SHOTS.CSV                                */
/* ------------------------------------------------------------------ */


struct shot { int16_t folder, file, film, style, iso; };

#define SHOT_RING 64
static struct shot shots[SHOT_RING];
static volatile int shot_head, shot_tail, shots_lost, ticks_since_shot;
static volatile int cur_folder = -1, last_file = -1;

static void queue_shot(int file)
{
    int next = (shot_head + 1) % SHOT_RING;
    if (next == shot_tail) { shots_lost++; return; }

    struct shot *s = &shots[shot_head];
    s->folder = cur_folder;
    s->file   = file;
    s->film   = active_film();
    s->style  = cur_style;
    s->iso    = cur_iso;
    ticks_since_shot = 0;
    shot_head = next;
}

PROP_HANDLER(PROP_FOLDER_NUMBER_B) { cur_folder = buf[0]; }

PROP_HANDLER(PROP_FILE_NUMBER_B)
{
    int file = buf[0];
    if (last_file < 0)
    {
        queue_shot(file);
    }
    else if (file > last_file && file - last_file <= 50)
    {
        /* a burst can report only its last number: fill the gap */
        for (int i = last_file + 1; i <= file; i++) queue_shot(i);
    }
    last_file = file;
}

/* Canon raw ISO to a number; 0 is Auto */
static int iso_value(int raw)
{
    static const int iso[] = {
        50, 64, 80, 100, 125, 160, 200, 250, 320, 400, 500, 640, 800, 1000,
        1250, 1600, 2000, 2500, 3200, 4000, 5000, 6400, 8000, 10000, 12800,
        16000, 20000, 25600, 32000, 40000, 51200, 64000, 80000, 102400
    };
    if (raw < 64) return 0;
    int third = raw & 7;
    int i = ((raw - 64) >> 3) * 3 + (third > 4 ? 2 : third > 2 ? 1 : 0);
    return i < COUNT(iso) ? iso[i] : 0;
}

static FILE *open_shot_log(int *is_new)
{
    static const char * const paths[] = { DATA_DIR "SHOTS.CSV", "B:/" DATA_DIR "SHOTS.CSV" };
    for (int i = 0; i < COUNT(paths); i++)
    {
        uint32_t size = 0;
        int missing = FIO_GetFileSize(paths[i], &size) != 0;
        FILE *f = FIO_CreateFileOrAppend(paths[i]);
        if (f && f != (FILE *) -1)
        {
            *is_new = missing || size == 0;
            return f;
        }
    }
    return NULL;
}

static void write_shots(void)
{
    int is_new = 0;
    FILE *f = open_shot_log(&is_new);
    if (!f) return;     /* the shots stay queued for the next try */

    if (is_new) my_fprintf(f, "folder,file,film,picture_style,iso\n");
    while (shot_tail != shot_head)
    {
        struct shot *s = &shots[shot_tail];
        char iso[8];
        int value = iso_value(s->iso);
        if (value) snprintf(iso, sizeof(iso), "%d", value);
        else strcpy(iso, "auto");
        my_fprintf(f, "%d,%04d,%s,%s,%s\n", s->folder, s->file,
            s->film < 0 ? "none" : films[s->film].name, style_name(s->style), iso);
        shot_tail = (shot_tail + 1) % SHOT_RING;
    }
    if (shots_lost)
    {
        my_fprintf(f, "# %d shots not logged (too fast)\n", shots_lost);
        shots_lost = 0;
    }
    FIO_CloseFile(f);
}

/* Saves what User Def. 3 holds as STYLE3.BIN, before a film is ever stored in
 * it. If the copy got lost while a film is in there, blank is the best guess:
 * the film itself must not become the "original". */
static void save_original(void)
{
    static uint8_t data[LOOK_LEN] __attribute__((aligned(4)));
    uint32_t size = 0;

    if (!get_property_known()) return;
    if (FIO_GetFileSize(ORIGINAL_PATH, &size) == 0 && size == LOOK_LEN) return;
    if (read_property(PROP_LOOK_DATA, data, LOOK_LEN) != LOOK_LEN) return;
    for (int i = 0; i < FILMS; i++)
    {
        /* 8 letters tell the films apart; strcmp may not be there for modules */
        if (memcmp(data + LOOK_NAME, films[i].name, 8) == 0 && i != STOCK)
        {
            memset(data, 0, LOOK_LEN);
            break;
        }
    }

    FILE *f = FIO_CreateFile(ORIGINAL_PATH);
    if (!f || f == (FILE *) -1) return;
    FIO_WriteFile(f, data, LOOK_LEN);
    FIO_CloseFile(f);
}

static void shotlog_task(void)
{
    int ticks = 0;
    while (!ml_shutdown_requested)
    {
        msleep(500);
        if (ticks < 20 && ++ticks == 20) save_original();     /* 10 s after start */
        if (shot_tail == shot_head) continue;
        if (++ticks_since_shot > 3) write_shots();  /* wait for a burst to end */
    }
}

/* ------------------------------------------------------------------ */
/* Artwork                                                             */
/* ------------------------------------------------------------------ */

struct sprite { uint16_t w, h; uint32_t offset; };

struct art
{
    uint8_t *file;                  /* whole file, or NULL */
    const uint32_t *palette;
    const struct sprite *sprites;
    const uint8_t *pixels;
};

static struct art ui;
static struct art panels[FILMS];

static void release(uint8_t *buf)
{
    if (buf && __mem_free) __mem_free(buf);
}

static void art_free(struct art *a)
{
    release(a->file);
    memset(a, 0, sizeof(*a));
}

static uint8_t *read_data(const char *name, int *size)
{
    static const char * const formats[] = { DATA_DIR "%s", "B:/" DATA_DIR "%s" };
    for (int i = 0; i < COUNT(formats); i++)
    {
        char path[48];
        snprintf(path, sizeof(path), formats[i], name);
        uint8_t *buf = read_entire_file(path, size);
        if (buf) return buf;
    }
    return NULL;
}

/* Loads a sprite file and checks it, so that a damaged or wrong file is refused. */
static int art_load(struct art *a, const char *name, const char *magic, uint32_t sprites, uint32_t colours)
{
    if (a->file) return 1;

    int size = 0;
    uint8_t *f = read_data(name, &size);
    if (!f) return 0;

    const uint32_t *head = (const uint32_t *) f;
    uint32_t body = 12 + colours * 4 + sprites * sizeof(struct sprite);
    if (size <= (int) body || memcmp(f, magic, 4) || head[1] != sprites || head[2] != colours)
        goto bad;

    const struct sprite *dir = (const struct sprite *) (f + 12 + colours * 4);
    uint32_t room = size - body;
    for (uint32_t i = 0; i < sprites; i++)
    {
        uint32_t pixels = dir[i].w * dir[i].h;
        if (dir[i].offset > room || pixels > room - dir[i].offset) goto bad;
    }

    a->file = f;
    a->palette = head + 3;
    a->sprites = dir;
    a->pixels = f + body;
    return 1;

bad:
    release(f);
    return 0;
}

static int panel_load(int film)
{
    char name[16];
    snprintf(name, sizeof(name), "FILM%d.BIN", film);
    if (art_load(&panels[film], name, "PSF2", F_COUNT, PAL_DYN)) return 1;

    /* maybe memory ran out: drop the other panels and try once more */
    for (int i = 0; i < FILMS; i++) art_free(&panels[i]);
    return art_load(&panels[film], name, "PSF2", F_COUNT, PAL_DYN);
}

/* ------------------------------------------------------------------ */
/* Palette                                                             */
/* ------------------------------------------------------------------ */

static uint32_t shown[PAL_COUNT];       /* what the display should hold */

static void palette_send(int first, int count)
{
    for (int i = first; i < first + count; i++)
    {
        int reg = 3 * (PAL_FIRST + i);
        EngDrvOut(LCD_Palette[reg], shown[i]);
        EngDrvOut(LCD_Palette[reg + 0x300], shown[i]);
    }
}

/* the brightness of the screen's background, where fades end */
#define DARK 16

/* The top byte of a palette word is how solid the colour is, 0 to 0x3F on the 6D
 * (firmware 1.1.6 makes it from an alpha of 0 to 255, at 0xff139e5c). With less,
 * a photo in playback or live view shows through the screen. */
#define SOLID 0x3F000000

/* level 0 (dark) to 256 (full colour) */
static void palette_set(int first, const uint32_t *pal, int count, int level)
{
    for (int i = 0; i < count; i++)
    {
        uint32_t c = pal[i];
        int y = (c >> 16) & 0xFF, u = (int8_t) (c >> 8), v = (int8_t) c;
        if (y > DARK) y = DARK + (((y - DARK) * level) >> 8);
        u = (u * level) / 256;
        v = (v * level) / 256;
        shown[first + i] = SOLID | (y << 16) | ((u & 0xFF) << 8) | (v & 0xFF);
    }
    palette_send(first, count);
}

static void palette_restore(void)
{
    for (int i = PAL_FIRST; i < PAL_FIRST + PAL_COUNT; i++)
    {
        EngDrvOut(LCD_Palette[3*i], LCD_Palette[3*i + 2]);
        EngDrvOut(LCD_Palette[3*i + 0x300], LCD_Palette[3*i + 2]);
    }
}

/* ------------------------------------------------------------------ */
/* Clock, from the DIGIC microsecond timer (20 bits)                    */
/* ------------------------------------------------------------------ */

static uint32_t clock_ms, clock_us, clock_last;

/* must be called at least once a second to keep count */
static uint32_t now_ms(void)
{
    uint32_t t = *(volatile uint32_t *) 0xC0242014;
    clock_us += (t - clock_last) & 0xFFFFF;
    clock_last = t;
    clock_ms += clock_us / 1000;
    clock_us %= 1000;
    return clock_ms;
}

/* ------------------------------------------------------------------ */
/* Drawing: everything goes straight to the visible 8-bit overlay       */
/* ------------------------------------------------------------------ */

#define PITCH  960
#define SCREEN_W 720
#define SCREEN_H 480

static uint8_t *screen;

/* small off-screen area, so that moving canisters don't flicker */
static uint8_t tile[L_CW * L_CH];

static void fill(uint8_t *dst, int pitch, int x, int y, int w, int h, int colour)
{
    for (int j = y; j < y + h; j++) memset(dst + j * pitch + x, colour, w);
}

static void draw_art(const struct art *a, int id, int x, int y)
{
    const struct sprite *s = &a->sprites[id];
    const uint8_t *src = a->pixels + s->offset;
    for (int j = 0; j < s->h; j++)
        memcpy(screen + (y + j) * PITCH + x, src + j * s->w, s->w);
}

/* draws a UI sprite with see-through index 0 into the tile, clipped to its height */
static void tile_sprite(int id, int x, int y, int tile_w, int tile_h)
{
    const struct sprite *s = &ui.sprites[id];
    const uint8_t *src = ui.pixels + s->offset;
    for (int j = 0; j < s->h; j++)
    {
        if (y + j < 0 || y + j >= tile_h) continue;
        uint8_t *dst = tile + (y + j) * tile_w + x;
        for (int i = 0; i < s->w; i++)
        {
            uint8_t p = src[j * s->w + i];
            if (p) dst[i] = p;
        }
    }
}

static void tile_show(int x, int y, int w, int h)
{
    for (int j = 0; j < h; j++)
        memcpy(screen + (y + j) * PITCH + x, tile + j * w, w);
}

/* ------------------------------------------------------------------ */
/* Selection screen                                                    */
/* ------------------------------------------------------------------ */

static int view_film;           /* film shown in the viewfinder and the gate */
static int in_about;

static void draw_hint(void)
{
    int id = recording ? S_HINT1 : S_HINT0;
    fill(screen, PITCH, 0, L_HY, SCREEN_W, ui.sprites[S_HINT0].h, C_BG);
    draw_art(&ui, id, (SCREEN_W - ui.sprites[id].w) / 2, L_HY);
}

/* "Loaded in the camera" or "Press SET to load" */
static void draw_status(void)
{
    draw_art(&panels[view_film], view_film == active_film() ? F_LOADED : F_READY, L_STX, L_STY);
}

static void draw_panel(void)
{
    draw_art(&panels[view_film], F_PANEL, L_PX, L_PY);
    draw_art(&panels[view_film], F_DOTS, L_DX, L_DY);
    draw_status();
}

/* one row of the endless film strip: n pixels from column u */
static void strip_span(uint8_t *dst, const uint8_t *src, int u, int n)
{
    const int width = FILMS * L_PITCH;
    while (n > 0)
    {
        int run = MIN(n, width - u);
        memcpy(dst, src + u, run);
        dst += run;
        n -= run;
        u = 0;
    }
}

/* pos: frame in the gate, in 1/256 frames; the last frame is leftmost */
static void draw_strip(int pos)
{
    const int width = FILMS * L_PITCH;
    const int g0 = L_GX - L_THUMB_W / 2 - 4, g1 = L_GX + L_THUMB_W / 2 + 4;
    const uint8_t *lit = ui.pixels + ui.sprites[S_STRIP].offset;
    const uint8_t *dim = ui.pixels + ui.sprites[S_STRIP_DIM].offset;
    int shift = L_PITCH / 2 + (((FILMS - 1) * 256 - pos) * L_PITCH) / 256 - L_GX;
    static uint8_t line[L_WX1 - L_WX0];

    for (int j = 0; j < L_FH; j++)
    {
        #define COLUMN(x) ((((x) + shift) % width + width) % width)
        strip_span(line, dim + j * width, COLUMN(L_WX0), g0 - L_WX0);
        strip_span(line + g0 - L_WX0, lit + j * width, COLUMN(g0), g1 - g0);
        strip_span(line + g1 - L_WX0, dim + j * width, COLUMN(g1), L_WX1 - g1);
        #undef COLUMN
        if (j < 3 || j >= L_FH - 3)
        {
            memset(line + g0 - L_WX0, C_AMBER, g1 - g0);
        }
        else
        {
            memset(line + g0 - L_WX0, C_AMBER, 3);
            memset(line + g1 - L_WX0 - 3, C_AMBER, 3);
        }
        memcpy(screen + (L_FY + j) * PITCH + L_WX0, line, L_WX1 - L_WX0);
    }
}

/* the chamber, with one canister leaving at the bottom as the next comes in */
static void draw_canister(int from, int to, int slide)
{
    const int y = (L_CH - ui.sprites[S_CAN0].h) / 2;
    fill(tile, L_CW, 0, 0, L_CW, L_CH, C_CHAMBER);
    if (slide < L_CH) tile_sprite(S_CAN0 + from, 5, y + slide, L_CW, L_CH);
    if (from != to)   tile_sprite(S_CAN0 + to, 5, y + slide - L_CH, L_CW, L_CH);
    tile_show(L_CX, L_CY, L_CW, L_CH);
}

static int knob_turn;

static void draw_knob(int turn)
{
    knob_turn = turn;
    draw_art(&ui, S_KNOB0 + (turn & (L_KN - 1)), L_KX, L_KY);
}

static void draw_all(void)
{
    fill(screen, PITCH, 0, 0, SCREEN_W, SCREEN_H, C_BG);
    draw_panel();
    fill(screen, PITCH, L_SX, L_SY, L_SW, L_SH, C_BODY);
    draw_canister(view_film, view_film, 0);
    fill(screen, PITCH, L_WX0, L_FY - 3, L_WX1 - L_WX0, 2, C_RAIL);
    fill(screen, PITCH, L_WX0, L_FY + L_FH + 1, L_WX1 - L_WX0, 2, C_RAIL);
    draw_strip(film_frame(view_film) * 256);
    draw_knob(knob_turn);
    draw_art(&ui, S_REWIND, L_CX, L_TY);
    draw_art(&ui, S_ADVANCE, L_KX + ui.sprites[S_KNOB0].w - ui.sprites[S_ADVANCE].w, L_TY);
    draw_hint();
}

static void fade_ui(int up)
{
    for (int level = 0; level <= 256; level += 32)
    {
        int l = up ? level : 256 - level;
        palette_set(0, panels[view_film].palette, PAL_DYN, l);
        palette_set(PAL_DYN, ui.palette, PAL_STATIC, l);
        msleep(15);
    }
}

/* ------------------------------------------------------------------ */
/* Keys                                                                */
/* ------------------------------------------------------------------ */

enum { K_NONE, K_UP, K_DOWN, K_LEFT, K_RIGHT, K_SET, K_SHOOT, K_INFO };

#define KEYS 8
static volatile int key_ring[KEYS], key_head, key_tail;
static volatile int screen_wanted;      /* cleared to close the screen */
static volatile int screen_running;     /* the task still exists */

static void key_put(int key)
{
    int next = (key_head + 1) % KEYS;
    if (next == key_tail) return;
    key_ring[key_head] = key;
    key_head = next;
}

static int key_waiting(void) { return key_tail != key_head; }

static int key_get(void)
{
    if (!key_waiting()) return K_NONE;
    int key = key_ring[key_tail];
    key_tail = (key_tail + 1) % KEYS;
    return key;
}

/* returns 0 for the keys the screen uses, so that nothing else acts on them */
static unsigned int photosim_keypress(unsigned int key)
{
    if (!screen_wanted) return 1;

    switch (key)
    {
        case MODULE_KEY_WHEEL_UP:
        case MODULE_KEY_PRESS_UP:
            key_put(K_UP);
            return 0;
        case MODULE_KEY_WHEEL_DOWN:
        case MODULE_KEY_PRESS_DOWN:
            key_put(K_DOWN);
            return 0;
        case MODULE_KEY_WHEEL_LEFT:
        case MODULE_KEY_PRESS_LEFT:
            key_put(K_LEFT);
            return 0;
        case MODULE_KEY_WHEEL_RIGHT:
        case MODULE_KEY_PRESS_RIGHT:
            key_put(K_RIGHT);
            return 0;
        case MODULE_KEY_PRESS_SET:
            key_put(K_SET);
            return 0;
        case MODULE_KEY_Q:
        case MODULE_KEY_PRESS_HALFSHUTTER:
            key_put(K_SHOOT);
            return 0;
        case MODULE_KEY_INFO:
            key_put(K_INFO);
            return 0;
        case MODULE_KEY_PLAY:
        case MODULE_KEY_TRASH:
            screen_wanted = 0;
            return 0;
        case MODULE_KEY_UNPRESS_HALFSHUTTER:
        case MODULE_KEY_UNPRESS_SET:
        case MODULE_KEY_JOY_CENTER:
        case MODULE_KEY_PRESS_UP_RIGHT:
        case MODULE_KEY_PRESS_UP_LEFT:
        case MODULE_KEY_PRESS_DOWN_RIGHT:
        case MODULE_KEY_PRESS_DOWN_LEFT:
        case MODULE_KEY_UNPRESS_UDLR:
            return 0;
        default:
            return 1;
    }
}

static int screen_alive(void)
{
    return screen_wanted && !ml_shutdown_requested && gui_menu_shown();
}

/* ------------------------------------------------------------------ */
/* Keeping Canon's screen away                                         */
/* ------------------------------------------------------------------ */

/* If the shooting info display is on, Canon can go on drawing under Magic
 * Lantern's menu, for example when the Picture Style changes. The menu hides
 * that by drawing itself again and again. This screen is drawn once, so it
 * asks Canon not to draw, and repairs itself if something got through. */
static void keep_canon_off(void)
{
    /* closing the menu lets Canon draw again: don't undo that */
    if (canon_gui_disable_front_buffer && gui_menu_shown())
        canon_gui_disable_front_buffer();

    /* Canon may also show its other buffer: take the picture there */
    uint8_t *now = bmp_vram ? bmp_vram() : screen;
    if (!screen || now == screen) return;
    for (int y = 0; y < SCREEN_H; y++)
        memcpy(now + y * PITCH, screen + y * PITCH, SCREEN_W);
    screen = now;
}

/* a check value over every 4th row; Canon's smallest text is taller */
static uint32_t screen_check(void)
{
    uint32_t sum = 0;
    for (int y = 0; y < SCREEN_H; y += 4)
    {
        const uint32_t *w = (const uint32_t *) (screen + y * PITCH);
        for (int x = 0; x < SCREEN_W / 4; x++) sum = ((sum << 5) | (sum >> 27)) + w[x];
    }
    return sum;
}

/* ------------------------------------------------------------------ */
/* Winding                                                             */
/* ------------------------------------------------------------------ */

#define WIND_MS 560

/* Winds to another film. A waiting key cuts it short, so fast turns keep up. */
static void wind_to(int film)
{
    int old = view_film;
    if (film == old) return;
    if (!panel_load(film))
    {
        /* its art can't be read: stay on the film whose art is shown */
        panel_load(old);
        return;
    }

    /* the shorter way round the endless strip */
    int from = film_frame(old), step = film_frame(film) - from;
    if (step > FILMS / 2) step -= FILMS;
    if (step < -(FILMS / 2)) step += FILMS;

    int swapped = 0;
    uint32_t start = now_ms();
    for (;;)
    {
        int t = MIN(now_ms() - start, WIND_MS) * 256 / WIND_MS;
        if (key_waiting() || !screen_alive()) t = 256;
        int ease = t * t * (768 - 2 * t) / 65536;      /* 0..256, smooth both ends */

        if (t >= 128 && !swapped)
        {
            /* the mirror is up: change the photo while the finder is dark */
            palette_set(0, panels[film].palette, PAL_DYN, 0);
            view_film = film;
            draw_panel();
            swapped = 1;
        }
        /* panels[old] may be gone if memory was short: then stay dark */
        const uint32_t *pal = panels[swapped ? film : old].palette;
        if (pal) palette_set(0, pal, PAL_DYN, ABS(2 * t - 256));

        draw_strip(from * 256 + step * ease);
        draw_canister(old, film, L_CH * ease / 256);
        draw_knob((step * ease) / 12);
        if (t == 256) break;
        msleep(10);
        keep_canon_off();
    }
    draw_canister(film, film, 0);
    draw_strip((from + step + FILMS) % FILMS * 256);
}

/* ------------------------------------------------------------------ */
/* Film loading animation                                              */
/* ------------------------------------------------------------------ */

/* Paints the changed pixels of one frame. Returns 0 if the data is bad. */
static int play_frame(const uint8_t *p, const uint8_t *end)
{
    int at = 0;
    while (end - p >= 4)
    {
        int skip = p[0] | p[1] << 8;
        int n    = p[2] | p[3] << 8;
        int same = n & 0x8000;
        p += 4;
        n &= 0x7FFF;
        at += skip;
        if (at + n > SCREEN_W * SCREEN_H || (same ? 1 : n) > end - p) return 0;

        int x = at % SCREEN_W, y = at / SCREEN_W;
        at += n;
        while (n > 0)
        {
            int run = MIN(n, SCREEN_W - x);
            if (same) memset(screen + y * PITCH + x, *p, run);
            else { memcpy(screen + y * PITCH + x, p, run); p += run; }
            n -= run;
            x = 0;
            y++;
        }
        if (same) p++;
    }
    return 1;
}

static void play_loading(int film)
{
    char name[16];
    int size = 0;

    keep_canon_off();

    /* the photos are not needed any more, and the film is about 2 MB */
    for (int i = 0; i < FILMS; i++) art_free(&panels[i]);

    snprintf(name, sizeof(name), "LOAD%d.BIN", film);
    uint8_t *f = read_data(name, &size);
    if (!f) return;

    const uint32_t *head = (const uint32_t *) f;
    const uint8_t *p = f + 12 + PAL_COUNT * 4, *end = f + size;
    if (size > 12 + PAL_COUNT * 4 && !memcmp(f, "PSA2", 4) && head[2] == PAL_COUNT)
    {
        fill(screen, PITCH, 0, 0, SCREEN_W, SCREEN_H, COLOR_BLACK);
        palette_set(0, head + 3, PAL_COUNT, 256);
        fill(screen, PITCH, 0, 0, SCREEN_W, SCREEN_H, PAL_FIRST);

        uint32_t start = now_ms();
        for (uint32_t i = 0; i < head[1] && end - p >= 8; i++)
        {
            uint32_t due = ((const uint32_t *) p)[0];
            uint32_t len = ((const uint32_t *) p)[1];
            p += 8;
            if (len > (uint32_t) (end - p)) break;

            while (now_ms() - start < due && !key_waiting() && screen_alive()) msleep(10);
            if (key_waiting() || !screen_alive()) break;    /* any key skips */
            keep_canon_off();
            if (!play_frame(p, p + len)) break;
            p += len;
        }
    }
    release(f);
}

/* ------------------------------------------------------------------ */
/* Plain text screen, if the artwork is not on the card                */
/* ------------------------------------------------------------------ */

static void draw_text(void)
{
    const uint32_t font = FONT(FONT_MED, COLOR_WHITE, COLOR_BLACK);
    const uint32_t mark = FONT(FONT_MED, COLOR_YELLOW, COLOR_BLACK);

    bmp_fill(COLOR_BLACK, 0, 0, SCREEN_W, SCREEN_H);
    bmp_printf(font, 40, 30, "DRJS PhotoSim for EOS 6D");
    bmp_printf(font, 40, 60, "Photo art not found in ML/DATA/PHOTOSIM");
    for (int i = 0; i < FILMS; i++)
    {
        int film = frame_film[i];
        bmp_printf(film == view_film ? mark : font, 40, 120 + i * 40, "%s %s%s",
            film == view_film ? ">" : " ", films[film].name,
            film == active_film() ? "  (loaded)" : "");
    }
    bmp_printf(font, 40, 360, recording
        ? "Recording: the film can't be changed"
        : "Left/Right: film  SET: load");
}

/* ------------------------------------------------------------------ */
/* The screen task                                                     */
/* ------------------------------------------------------------------ */

static int have_art;

static void wind_film(int step)
{
    int film = frame_film[(film_frame(view_film) + step + FILMS) % FILMS];
    if (have_art) wind_to(film);
    else view_film = film;
}

static void set_about(int on)
{
    in_about = on;
    if (on)
    {
        draw_art(&ui, S_ABOUT, 0, 0);
        draw_art(&ui, S_HINT2, (SCREEN_W - ui.sprites[S_HINT2].w) / 2, L_HY);
    }
    else
    {
        draw_all();
    }
}

/* returns 1 when the screen is done and the camera should go to shooting */
static int handle_key(int key)
{
    if (in_about)
    {
        if (key == K_SHOOT || key == K_SET || key == K_INFO) set_about(0);
        return 0;
    }

    switch (key)
    {
        case K_UP:
        case K_LEFT:  wind_film(-1); break;
        case K_DOWN:
        case K_RIGHT: wind_film(1);  break;
        case K_INFO:  if (have_art) set_about(1); break;

        case K_SET:
            if (recording) break;
            if (apply_film(view_film) && have_art)
            {
                key_tail = key_head;        /* keys from before don't skip it */
                play_loading(view_film);
            }
            return 1;

        case K_SHOOT:
            apply_film(view_film);
            return 1;
    }
    return 0;
}

static int open_screen(void)
{
    view_film = loaded_film();
    in_about = 0;
    knob_turn = 0;

    if (bmp_vram)
    {
        bmp_draw_to_idle(0);
        screen = bmp_vram();
    }
    have_art = screen
            && art_load(&ui, "UI.BIN", "PSU2", S_COUNT, PAL_STATIC)
            && panel_load(view_film);
    return have_art;
}

static void screen_task(void)
{
    int shoot = 0, seen_style, seen_recording, idle = 0;
    int check_in = 0, check_every = 5, repairs = 0;
    uint32_t drawn = 0;

    menu_redraw_blocked = 1;
    msleep(100);                /* let a menu redraw that has begun finish */
    keep_canon_off();
    clrscr();
    now_ms();

    if (open_screen())
    {
        palette_set(0, panels[view_film].palette, PAL_DYN, 0);
        palette_set(PAL_DYN, ui.palette, PAL_STATIC, 0);
        draw_all();
        fade_ui(1);
    }
    else
    {
        draw_text();
    }
    seen_style = cur_style;
    seen_recording = recording;
    if (have_art) drawn = screen_check();

    while (screen_alive() && !shoot)
    {
        if (have_art && (key_waiting() || --check_in <= 0))
        {
            keep_canon_off();
            if (screen_check() != drawn)
            {
                palette_send(0, PAL_COUNT);
                if (in_about) set_about(1);
                else draw_all();
                drawn = screen_check();
                repairs++;
                /* don't flicker if something keeps drawing */
                check_every = MIN(check_every * 2, 50);
            }
            else check_every = 5;
            check_in = check_every;
        }

        int key = key_get();
        if (key)
        {
            shoot = handle_key(key);
            if (!have_art && !shoot) draw_text();
            if (have_art && !shoot) drawn = screen_check();
            continue;
        }

        if (seen_style != (int) cur_style || seen_recording != recording)
        {
            /* changed from outside, for example by a remote */
            seen_style = cur_style;
            seen_recording = recording;
            if (!have_art) draw_text();
            else if (!in_about) draw_all();
            if (have_art) drawn = screen_check();
        }

        /* Canon resets the colours when the display sleeps: send them again */
        if (have_art && ++idle >= 25)
        {
            palette_send(0, PAL_COUNT);
            idle = 0;
        }
        msleep(40);
    }

    clrscr();
    if (have_art) palette_restore();
    if (canon_gui_enable_front_buffer && !gui_menu_shown()) canon_gui_enable_front_buffer(0);
    if (repairs) look_note("screen", "drawn again, something had drawn over it");
    for (int i = 0; i < FILMS; i++) art_free(&panels[i]);
    art_free(&ui);
    menu_redraw_blocked = 0;
    if (shoot) gui_stop_menu();
    screen_wanted = 0;
    screen_running = 0;
}

static MENU_SELECT_FUNC(screen_open)
{
    if (screen_running) return;
    key_head = key_tail = 0;
    screen_running = 1;
    screen_wanted = 1;
    task_create("photosim_ui", 0x1c, 0x2000, screen_task, 0);
}

/* ------------------------------------------------------------------ */
/* Menu and module                                                     */
/* ------------------------------------------------------------------ */

static MENU_UPDATE_FUNC(photosim_update)
{
    int film = active_film();
    MENU_SET_VALUE("%s", film < 0 ? style_name(cur_style) : films[film].name);
    if (recording) MENU_SET_WARNING(MENU_WARN_NOT_WORKING, "Not while recording.");
}

static struct menu_entry photosim_menu[] = {
    {
        .name      = "PhotoSim",
        .select    = screen_open,
        .update    = photosim_update,
        .icon_type = IT_ACTION,
        .help      = "Film loader for User Def. 3. Left/Right: film  SET: load",
        .help2     = "Q or half-press shutter: apply and shoot. MENU: leave, no change.",
    },
};

static unsigned int photosim_init(void)
{
    menu_add("Shoot", photosim_menu, COUNT(photosim_menu));
    task_create("photosim_log", 0x1e, 0x1000, shotlog_task, 0);
    return 0;
}

static unsigned int photosim_deinit(void) { return 0; }

MODULE_INFO_START()
    MODULE_INIT(photosim_init)
    MODULE_DEINIT(photosim_deinit)
MODULE_INFO_END()

MODULE_CBRS_START()
    MODULE_CBR(CBR_KEYPRESS, photosim_keypress, 0)
MODULE_CBRS_END()

MODULE_CONFIGS_START()
    MODULE_CONFIG(saved_film)
MODULE_CONFIGS_END()

MODULE_PROPHANDLERS_START()
    MODULE_PROPHANDLER(PROP_PICTURE_STYLE)
    MODULE_PROPHANDLER(PROP_MVR_REC_START)
    MODULE_PROPHANDLER(PROP_ISO)
    MODULE_PROPHANDLER(PROP_WBS_BA)
    MODULE_PROPHANDLER(PROP_WBS_GM)
    MODULE_PROPHANDLER(PROP_PICSTYLE_SETTINGS_USERDEF3)
    MODULE_PROPHANDLER(PROP_PICSTYLE_OF_USERDEF3)
    MODULE_PROPHANDLER(PROP_FOLDER_NUMBER_B)
    MODULE_PROPHANDLER(PROP_FILE_NUMBER_B)
MODULE_PROPHANDLERS_END()
