/* SPDX-License-Identifier: MIT */
#include "rt-led-wamr.h"
#include <stdbool.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <wasm_export.h>

static bool initialized;
static uint8_t *bytes;
static wasm_module_t module;
static wasm_module_inst_t instance;
static wasm_exec_env_t env;
static wasm_function_inst_t flip, finish;

int bv_wamr_open(const char *path)
{
    char error[256] = {0};
    FILE *stream = fopen(path, "rb");
    if (!stream)
        return -1;
    if (fseek(stream, 0, SEEK_END)) {
        fclose(stream);
        return -1;
    }
    long size = ftell(stream);
    if (size <= 0 || size > 65536 || fseek(stream, 0, SEEK_SET)) {
        fclose(stream);
        return -1;
    }
    bytes = malloc((size_t)size);
    bool read_ok = bytes && fread(bytes, 1, (size_t)size, stream) == (size_t)size;
    fclose(stream);

    if (!read_ok || !wasm_runtime_init())
        return -1;
    initialized = true;
    module = wasm_runtime_load(bytes, (uint32_t)size, error, sizeof(error));
    if (module)
        instance = wasm_runtime_instantiate(module, 16 * 1024, 0, error, sizeof(error));
    if (instance) {
        env = wasm_runtime_create_exec_env(instance, 16 * 1024);
        flip = wasm_runtime_lookup_function(instance, "flip");
        finish = wasm_runtime_lookup_function(instance, "finish");
    }
    if (!env || !flip || !finish) {
        fprintf(stderr, "load RT LED Wasm module: %s\n", *error ? error : "missing exports");
        return -1;
    }
    return bv_wamr_flip(0) == 1 && bv_wamr_finish(0, 0, 100000000) == 0 ? 0 : -1;
}

void bv_wamr_close(void)
{
    if (env)
        wasm_runtime_destroy_exec_env(env);
    if (instance)
        wasm_runtime_deinstantiate(instance);
    if (module)
        wasm_runtime_unload(module);
    if (initialized)
        wasm_runtime_destroy();
    free(bytes);
}

int bv_wamr_enter(void)
{
    return wasm_runtime_init_thread_env() ? 0 : -1;
}

void bv_wamr_leave(void *unused)
{
    (void)unused;
    wasm_runtime_destroy_thread_env();
}

int bv_wamr_flip(int active)
{
    wasm_val_t arg = {.kind = WASM_I32, .of.i32 = active}, result;
    if (!wasm_runtime_call_wasm_a(env, flip, 1, &result, 1, &arg)) {
        fprintf(stderr, "WAMR flip: %s\n", wasm_runtime_get_exception(instance));
        return -1;
    }
    if (result.kind != WASM_I32)
        return -1;
    return result.of.i32 == 0 || result.of.i32 == 1 ? result.of.i32 : -1;
}

int64_t bv_wamr_finish(int64_t late, int64_t elapsed, int64_t period)
{
    wasm_val_t args[] = {
        {.kind = WASM_I64, .of.i64 = late},
        {.kind = WASM_I64, .of.i64 = elapsed},
        {.kind = WASM_I64, .of.i64 = period},
    };
    wasm_val_t result;
    if (!wasm_runtime_call_wasm_a(env, finish, 1, &result, 3, args)) {
        fprintf(stderr, "WAMR finish: %s\n", wasm_runtime_get_exception(instance));
        return -1;
    }
    if (result.kind != WASM_I64)
        return -1;
    return result.of.i64;
}
