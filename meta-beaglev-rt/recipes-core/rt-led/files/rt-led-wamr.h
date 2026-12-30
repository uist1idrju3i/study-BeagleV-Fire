/* SPDX-License-Identifier: MIT */
#ifndef BV_RT_LED_WAMR_H
#define BV_RT_LED_WAMR_H

#include <stdint.h>

int bv_wamr_open(const char *path);
void bv_wamr_close(void);
int bv_wamr_enter(void);
void bv_wamr_leave(void *unused);
int bv_wamr_flip(int active);
int64_t bv_wamr_finish(int64_t late, int64_t elapsed, int64_t period);

#endif
