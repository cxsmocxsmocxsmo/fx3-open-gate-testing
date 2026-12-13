#ifndef FX3_DUMMY_MENU_H
#define FX3_DUMMY_MENU_H
typedef unsigned int u32;
typedef unsigned long long u64;
#define API __attribute__((visibility("default")))
enum { OG_ENABLE, OG_RESOLUTION, OG_FPS, OG_CODEC, OG_HDMI, OG_ROWS };
enum { OG_OK, OG_BAD_ROW, OG_BAD_CHOICE, OG_BUSY, OG_UNSUPPORTED, OG_NOT_OPEN };
/* Every value here is private test state. No camera setting is read/written. */
struct og_state {
    u32 version, values[OG_ROWS], picker_open, picker_row, pending;
    u32 recording, callbacks, revision, last_result;
};
API u32 og_current_value(u32 row);
API void og_reset(void);
API const struct og_state *og_snapshot(void);
API u32 og_count(u32 row);
API const char *og_row_label(u32 row);
API const char *og_choice_label(u32 row, u32 choice);
API const char *og_value_label(u32 row);
API u32 og_begin(u32 row);
API u32 og_choose(u32 choice);
API u32 og_commit(void);
API u32 og_back(void);
API void og_set_recording(u32 recording);
API u32 og_can_restore(void);
#endif
