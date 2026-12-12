#ifndef GARLIC_LOCAL_PLATFORM_H
#define GARLIC_LOCAL_PLATFORM_H

#include <stdint.h>
#include <stddef.h>
#include "util.h"

int local_job_platform(const char *request, int *ps4);
int local_account_bytes(const char *hex, int ps4, uint8_t out[8]);
int local_validate_image(const char *filename, int ps4);
int local_ps4_companion(const char *filename, char *output, size_t capacity);
int local_save_name(const char *params);
uint64_t local_save_size(int blocks, int ps4);
enum local_find_result {
    LOCAL_FIND_OPEN = -1,
    LOCAL_FIND_READ = -2,
    LOCAL_FIND_DEPTH = -3,
    LOCAL_FIND_LIMIT = -4,
    LOCAL_FIND_DUPLICATE = -5,
    LOCAL_FIND_LINK = -6,
    LOCAL_FIND_PATH = -7
};
int local_find_save_files(const char *directory, char files[][MAX_PATH_LEN], int maximum);
const char *local_find_error(int result);
void local_stage_files_begin(void);
int local_stage_file(const char *filename);
void local_stage_files_clear(void);
int local_publish_save(const char *source, const char *destination, int ps4,
                       int (*copy)(const char *, const char *));

#endif
