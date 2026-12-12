// Function = Local Job Start
static void local_job_begin(int ps4) {
    g_local_job_active = 1;
    g_local_job_ps4 = ps4;
    local_stage_files_begin();
    ps5param_capture_for_image(NULL);
    g_regen_source_sfo_len = 0;
}

// Function = Local Job End
static void local_job_end(void) {
    local_stage_files_clear();
    ps5param_capture_for_image(NULL);
    g_regen_source_sfo_len = 0;
    g_local_job_active = g_local_job_ps4 = 0;
}
