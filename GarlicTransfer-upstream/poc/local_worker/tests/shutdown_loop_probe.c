#include <stdatomic.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
#include <sys/socket.h>

#include "config.h"
#include "json.h"
#include "local_runtime.h"
#include "log.h"
#include "tcp.h"
#include "util.h"

pthread_mutex_t local_operation_mutex = PTHREAD_MUTEX_INITIALIZER;
static tcp_conn_t *g_tcp;
static int g_transport_mode;
static int g_local_job_active, g_local_job_ps4;
static uint32_t g_regen_source_sfo_len;
static uint32_t cached_sfo_length;
static int dispatch_ps4, dispatch_operation;
static uint8_t dispatch_account[8];
static char g_last_error[128];
static atomic_int stage;
static atomic_int bad_order;
static atomic_int unmount_blocked;
static atomic_int unmount_attempts;
static int mounted;
static char job_folder[MAX_PATH_LEN];
static char staged_path[MAX_PATH_LEN];

static void ps5param_capture_for_image(const char *path) { (void)path; cached_sfo_length = 0; }
#include "../src/local_job_state.inc"

// Function Cleanup Checking
static void advance(int before, int after) {
    int expected = before;
    if (!atomic_compare_exchange_strong(&stage, &expected, after)) atomic_store(&bad_order, 1);
}

void local_credentials_save(local_credentials_t *saved) {
    memset(saved, 0, sizeof(*saved));
    advance(0, 1);
}

void local_credentials_restore(const local_credentials_t *saved) {
    (void)saved;
    advance(3, 4);
}

static int save_is_mounted(void) { return mounted; }
static int save_unmount(void) {
    atomic_fetch_add(&unmount_attempts, 1);
    if (atomic_load(&unmount_blocked)) return -1;
    mounted = 0; advance(2, 3); return 0;
}
static void worker_set_status(worker_config_t *cfg, const char *id, const char *status, const char *error) {
    (void)cfg; (void)id; (void)error;
    if (strcmp(status, "running")) advance(4, 5);
}

void delete_recursive(const char *path) {
    if (strcmp(path, job_folder) || rmdir(path)) atomic_store(&bad_order, 1);
    advance(5, 6);
}

// Function Job Waiting
static int process_decrypt(worker_config_t *cfg, const char *id, const char *params, const char *work_dir) {
    (void)cfg; (void)id; (void)params; (void)work_dir;
    mounted = 1;
    dispatch_ps4 = g_local_job_ps4;
    if (!dispatch_operation) dispatch_operation = 1;
    if (cached_sfo_length || g_regen_source_sfo_len || !g_local_job_active) atomic_store(&bad_order, 1);
    if (snprintf(staged_path, sizeof(staged_path), "%s/backing", work_dir) >= (int)sizeof(staged_path)
        || local_stage_file(staged_path)) atomic_store(&bad_order, 1);
    FILE *file = fopen(staged_path, "wb");
    if (!file || fputc(1, file) == EOF || fclose(file)) atomic_store(&bad_order, 1);
    char key[MAX_PATH_LEN + 4];
    snprintf(key, sizeof(key), "%s.bin", staged_path);
    file = fopen(key, "wb");
    if (!file || fputc(2, file) == EOF || fclose(file)) atomic_store(&bad_order, 1);
    advance(1, 2);
    char byte;
    (void)recv(g_tcp->sock, &byte, 1, 0);
    usleep(100000);
    return -1;
}

static int process_encrypt(worker_config_t *cfg, const char *id, const char *params, const char *work_dir, int ps4) {
    if (ps4 != g_local_job_ps4) atomic_store(&bad_order, 1);
    dispatch_operation = 2;
    char account[64] = {0};
    json_get_string(params, "account_id", account, sizeof(account));
    if (local_account_bytes(account, ps4, dispatch_account)) atomic_store(&bad_order, 1);
    return process_decrypt(cfg, id, params, work_dir);
}

static int process_resign(worker_config_t *cfg, const char *id, const char *params, const char *work_dir, int ps4) {
    int result = process_encrypt(cfg, id, params, work_dir, ps4);
    dispatch_operation = 3;
    return result;
}

static char *probe_mkdtemp(char *output) {
    const char *root = getenv("GARLIC_SHUTDOWN_TEST_DIR");
    if (!root || snprintf(job_folder, sizeof(job_folder), "%s/job-XXXXXX", root) >= (int)sizeof(job_folder)) return NULL;
    if (!mkdtemp(job_folder)) return NULL;
    strcpy(output, job_folder);
    return output;
}

#define mkdtemp probe_mkdtemp
#include "../src/local_loop.inc"
#undef mkdtemp

void probe_worker_loop(int listener) {
    worker_loop_local(listener);
    if (atomic_load(&stage)) advance(6, 7);
}

void probe_reset(void) {
    atomic_store(&stage, 0);
    atomic_store(&bad_order, 0);
    atomic_store(&unmount_blocked, 0);
    atomic_store(&unmount_attempts, 0);
    mounted = 0;
    dispatch_ps4 = dispatch_operation = 0;
    memset(dispatch_account, 0, sizeof(dispatch_account));
    cached_sfo_length = g_regen_source_sfo_len = 31;
    job_folder[0] = 0;
    staged_path[0] = 0;
}

int probe_stage(void) { return atomic_load(&bad_order) ? -1 : atomic_load(&stage); }
void probe_block_unmount(int blocked) { atomic_store(&unmount_blocked, blocked); }
int probe_unmount_attempts(void) { return atomic_load(&unmount_attempts); }
int probe_platform(void) { return dispatch_ps4; }
int probe_operation(void) { return dispatch_operation; }
const uint8_t *probe_account(void) { return dispatch_account; }
int probe_pair_present(void) {
    char key[MAX_PATH_LEN + 4];
    snprintf(key, sizeof(key), "%s.bin", staged_path);
    return access(staged_path, F_OK) == 0 && access(key, F_OK) == 0;
}
