#include <ctype.h>
#include <dirent.h>
#include <errno.h>
#include <fcntl.h>
#include <stdio.h>
#include <string.h>
#include <strings.h>
#include <sys/stat.h>
#include <unistd.h>

#include "json.h"
#include "local_platform.h"

static char staged_files[64][MAX_PATH_LEN];
static int staged_count;

// Function = Staging Reset
void local_stage_files_begin(void) { staged_count = 0; }

// Function = Track Staged Save
int local_stage_file(const char *filename) {
    if (strlen(filename) >= MAX_PATH_LEN || staged_count >= 64) return -1;
    for (int i = 0; i < staged_count; i++) if (!strcmp(staged_files[i], filename)) return 0;
    strcpy(staged_files[staged_count++], filename);
    return 0;
}

// Function = Clear Staged Saves
void local_stage_files_clear(void) {
    for (int i = 0; i < staged_count; i++) {
        char companion[MAX_PATH_LEN + 4];
        snprintf(companion, sizeof(companion), "%s.bin", staged_files[i]);
        unlink(companion);
        unlink(staged_files[i]);
    }
    staged_count = 0;
}

// Function = Publish Local Save
int local_publish_save(const char *source, const char *destination, int ps4,
                       int (*copy)(const char *, const char *)) {
    char source_key[MAX_PATH_LEN + 4], destination_key[MAX_PATH_LEN + 4];
    if (!strcmp(source, destination) || strlen(source) >= MAX_PATH_LEN || strlen(destination) >= MAX_PATH_LEN) return -1;
    snprintf(source_key, sizeof(source_key), "%s.bin", source);
    snprintf(destination_key, sizeof(destination_key), "%s.bin", destination);
    if (copy(source, destination) < 0 || (ps4 && copy(source_key, destination_key) < 0)) {
        unlink(destination);
        if (ps4) unlink(destination_key);
        return -1;
    }
    if (ps4) unlink(source_key);
    unlink(source);
    return 0;
}

// Function = Job Platform
int local_job_platform(const char *request, int *ps4) {
    char platform[16] = {0};
    int length = json_get_string(request, "platform", platform, sizeof(platform));
    if (length < 0) {
        if (strstr(request, "\"platform\"")) return -1;
        *ps4 = 0;
        return 0;
    }
    if (strcmp(platform, "ps4") && strcmp(platform, "ps5")) return -1;
    *ps4 = !strcmp(platform, "ps4");
    return 0;
}

// Function = Account Bytes
int local_account_bytes(const char *hex, int ps4, uint8_t out[8]) {
    if (hex[0] == '0' && (hex[1] == 'x' || hex[1] == 'X')) hex += 2;
    if (strlen(hex) != 16) return -1;
    for (int i = 0; i < 8; i++) {
        unsigned value = 0;
        for (int n = 0; n < 2; n++) {
            unsigned char ch = (unsigned char)hex[i * 2 + n];
            unsigned digit;
            if (ch >= '0' && ch <= '9') digit = ch - '0';
            else if (ch >= 'a' && ch <= 'f') digit = ch - 'a' + 10;
            else if (ch >= 'A' && ch <= 'F') digit = ch - 'A' + 10;
            else return -1;
            value = value * 16 + digit;
        }
        out[ps4 ? 7 - i : i] = (uint8_t)value;
    }
    return 0;
}

// Function = Save Name
int local_save_name(const char *params) {
    char name[257] = {0};
    int length = json_get_string(params, "savename", name, sizeof(name));
    if (length < 0) return strstr(params, "\"savename\"") ? -1 : 0;
    if (!length || length >= (int)sizeof(name) - 1 || !strcmp(name, ".") || !strcmp(name, "..")) return -1;
    for (int i = 0; i < length; i++)
        if ((unsigned char)name[i] < 0x20 || name[i] == '/' || name[i] == '\\' || name[i] == ':') return -1;
    return 0;
}

// Function = Save Size
uint64_t local_save_size(int blocks, int ps4) {
    return blocks > 0 ? (uint64_t)blocks * (ps4 ? 32768 : 65536) : 0;
}

// Function = Save Header
static int image_platform(const char *filename) {
    int fd = open(filename, O_RDONLY);
    if (fd < 0) return LOCAL_FIND_READ;
    struct stat st;
    uint8_t first = 0;
    uint8_t key[8];
    int result = LOCAL_FIND_READ;
    if (fstat(fd, &st) == 0 && S_ISREG(st.st_mode)) {
        ssize_t first_read = read(fd, &first, 1);
        if (first_read == 0) result = -1;
        else if (first_read == 1 && first == 1) result = 1;
        else if (first_read == 1) {
            ssize_t key_read = pread(fd, key, sizeof(key), 0x800);
            if (key_read >= 0)
                result = key_read == (ssize_t)sizeof(key) && !memcmp(key, "pfsSKKey", 8) ? 0 : -1;
        }
    }
    close(fd);
    return result;
}

// Function = Save Platform
int local_validate_image(const char *filename, int ps4) {
    if (image_platform(filename) != !!ps4) return -1;
    if (!ps4) return 0;
    char companion[1024];
    return local_ps4_companion(filename, companion, sizeof(companion));
}

// Function = Find Local Saves
static int find_local(const char *directory, char files[][MAX_PATH_LEN], int maximum, int count, int depth) {
    if (depth > 16) return LOCAL_FIND_DEPTH;
    DIR *dir = opendir(directory);
    if (!dir) return LOCAL_FIND_OPEN;
    struct dirent *entry;
    for (;;) {
        errno = 0;
        entry = readdir(dir);
        if (!entry) {
            if (errno) count = LOCAL_FIND_READ;
            break;
        }
        if (entry->d_name[0] == '.') continue;
        char path[MAX_PATH_LEN];
        if (snprintf(path, sizeof(path), "%s/%s", directory, entry->d_name) >= (int)sizeof(path)) { count = LOCAL_FIND_PATH; break; }
        struct stat st;
        if (lstat(path, &st)) { count = LOCAL_FIND_READ; break; }
        if (S_ISLNK(st.st_mode)) { count = LOCAL_FIND_LINK; break; }
        if (S_ISDIR(st.st_mode)) {
            count = find_local(path, files, maximum, count, depth + 1);
            if (count < 0) break;
        } else if (S_ISREG(st.st_mode)) {
            int platform = image_platform(path);
            if (platform == LOCAL_FIND_READ) { count = platform; break; }
            if (platform < 0) continue;
            if (count >= maximum) { count = LOCAL_FIND_LIMIT; break; }
            for (int i = 0; i < count; i++) {
                const char *name = strrchr(files[i], '/');
                if (!strcasecmp(name ? name + 1 : files[i], entry->d_name)) { count = LOCAL_FIND_DUPLICATE; break; }
            }
            if (count < 0) break;
            snprintf(files[count++], MAX_PATH_LEN, "%s", path);
        }
    }
    if (closedir(dir) && count >= 0) count = LOCAL_FIND_READ;
    return count;
}

// Function = Save Discovery
int local_find_save_files(const char *directory, char files[][MAX_PATH_LEN], int maximum) {
    return find_local(directory, files, maximum, 0, 0);
}

// Function = Discovery Error
const char *local_find_error(int result) {
    switch (result) {
        case LOCAL_FIND_OPEN: return "Could not open a local save folder";
        case LOCAL_FIND_READ: return "Could not read a local save file or folder";
        case LOCAL_FIND_DEPTH: return "Local save folders exceed the supported nesting depth";
        case LOCAL_FIND_LIMIT: return "The local save selection exceeds the supported save count";
        case LOCAL_FIND_DUPLICATE: return "Local saves must have unique filenames across folders";
        case LOCAL_FIND_LINK: return "Local save folders cannot contain symbolic links";
        case LOCAL_FIND_PATH: return "A local save path exceeds the supported path length";
        default: return "No save files found";
    }
}

// Function = PS4 Companion
int local_ps4_companion(const char *filename, char *output, size_t capacity) {
    char directory[1024], same[1024], stripped[1024];
    if (strlen(filename) >= sizeof(directory)) return -1;
    strcpy(directory, filename);
    char *slash = strrchr(directory, '/');
    const char *base = slash ? slash + 1 : filename;
    if (snprintf(same, sizeof(same), "%s.bin", base) >= (int)sizeof(same)) return -1;
    const char *stem = !strncasecmp(base, "sdimg_", 6) ? base + 6 : base;
    if (snprintf(stripped, sizeof(stripped), "%s.bin", stem) >= (int)sizeof(stripped)) return -1;
    if (slash) *slash = 0;
    else strcpy(directory, ".");
    DIR *dir = opendir(directory[0] ? directory : "/");
    if (!dir) return -1;
    int matches = 0;
    struct dirent *entry;
    while ((entry = readdir(dir))) {
        if (strcasecmp(entry->d_name, same) && strcasecmp(entry->d_name, stripped)) continue;
        char path[1024];
        if (snprintf(path, sizeof(path), "%s/%s", directory, entry->d_name) >= (int)sizeof(path)) { matches = -1; break; }
        uint8_t sealed[96];
        int fd = open(path, O_RDONLY);
        struct stat st;
        int valid = fd >= 0 && fstat(fd, &st) == 0 && S_ISREG(st.st_mode) && st.st_size == 96 &&
                read(fd, sealed, sizeof(sealed)) == (ssize_t)sizeof(sealed) && !memcmp(sealed, "pfsSKKey", 8);
        if (fd >= 0) close(fd);
        if (!valid) { matches = -1; break; }
        if (snprintf(output, capacity, "%s", path) >= (int)capacity) { matches = -1; break; }
        matches++;
    }
    closedir(dir);
    return matches == 1 ? 0 : -1;
}
