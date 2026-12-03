/* Minimal libretro frontend: runs a ROM for N frames with fixed input, dumps WRAM $C000-$C00F. */
#include <dlfcn.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "libretro.h"

static unsigned held; /* bitmask of RETRO_DEVICE_ID_JOYPAD_* held on port 0 */
static const char *extra_option = "enabled";

static bool env(unsigned cmd, void *data) {
    if (cmd == RETRO_ENVIRONMENT_GET_VARIABLE) {
        struct retro_variable *v = data;
        if (!strcmp(v->key, "sameboy_extra_buttons")) { v->value = extra_option; return true; }
        if (!strcmp(v->key, "sameboy_model")) { v->value = "Auto"; return true; }
        v->value = NULL; return false;
    }
    if (cmd == RETRO_ENVIRONMENT_SET_PIXEL_FORMAT) return true;
    if (cmd == RETRO_ENVIRONMENT_GET_LOG_INTERFACE) return false;
    return false;
}
static void video(const void *d, unsigned w, unsigned h, size_t p) {}
static void audio(int16_t l, int16_t r) {}
static size_t audio_batch(const int16_t *d, size_t f) { return f; }
static void poll(void) {}
static int16_t state(unsigned port, unsigned dev, unsigned idx, unsigned id) {
    if (port != 0) return 0;
    if (id == RETRO_DEVICE_ID_JOYPAD_MASK) return held;
    return (held >> id) & 1;
}

int main(int argc, char **argv) {
    if (argc < 4) { fprintf(stderr, "usage: harness core.so rom held_mask [disabled]\n"); return 2; }
    held = strtoul(argv[3], NULL, 0);
    if (argc > 4) extra_option = argv[4];
    void *h = dlopen(argv[1], RTLD_NOW);
    if (!h) { fprintf(stderr, "%s\n", dlerror()); return 1; }
#define SYM(n) __typeof__(n) *p_##n = dlsym(h, #n)
    SYM(retro_set_environment);
    SYM(retro_set_video_refresh);
    SYM(retro_set_audio_sample);
    SYM(retro_set_audio_sample_batch);
    SYM(retro_set_input_poll);
    SYM(retro_set_input_state);
    SYM(retro_init);
    SYM(retro_load_game);
    SYM(retro_run);
    SYM(retro_get_memory_data);
    p_retro_set_environment(env);
    p_retro_init();
    p_retro_set_video_refresh(video); p_retro_set_audio_sample(audio); p_retro_set_audio_sample_batch(audio_batch);
    p_retro_set_input_poll(poll); p_retro_set_input_state(state);
    FILE *f = fopen(argv[2], "rb"); static unsigned char rom[1 << 23]; size_t n = fread(rom, 1, sizeof rom, f); fclose(f);
    struct retro_game_info info = { argv[2], rom, n, NULL };
    if (!p_retro_load_game(&info)) { fprintf(stderr, "load failed\n"); return 1; }
    for (int i = 0; i < 300; i++) p_retro_run();
    unsigned char *wram = p_retro_get_memory_data(RETRO_MEMORY_SYSTEM_RAM);
    for (int i = 0; i < 16; i++) printf("%02X ", wram[i]);
    printf("\n");
    return 0;
}
