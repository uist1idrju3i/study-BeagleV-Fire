#ifndef TEST_SD_DAEMON_H
#define TEST_SD_DAEMON_H

#include <stdint.h>

int sd_notify(int unset_environment, const char *state);
int sd_watchdog_enabled(int unset_environment, uint64_t *usec);

#endif
