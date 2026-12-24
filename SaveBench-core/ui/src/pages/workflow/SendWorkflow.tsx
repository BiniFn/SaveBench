import { useCallback, useEffect, useState } from "react";
import {
  ArrowRight, Check, CircleAlert, CloudUpload, PackageCheck,
  RefreshCw, ShieldAlert, ShieldCheck, Wrench,
} from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { ConfirmDialog } from "@/components/ui/dialog";
import { Progress } from "@/components/ui/progress";
import { Select } from "@/components/ui/input";
import { Switch } from "@/components/ui/switch";
import { useToast } from "@/components/ui/toast";
import { apiJson, friendlyError, type GarageState } from "@/lib/garage-api";
import { formatJobLogEntry } from "@/lib/sg-art";

type KeyCheck = { ready?: boolean; why?: string; seconds?: number; provider?: string };

export function SendWorkflow({
  state,
  busy,
  onRun,
  onRefresh,
  onNavigate,
}: {
  state: GarageState | null;
  busy: boolean;
  onRun: (path: string, body?: Record<string, unknown>, okMessage?: string) => Promise<unknown>;
  onRefresh: () => Promise<GarageState | null>;
  onNavigate: (route: string) => void;
}) {
  const { push } = useToast();
  const [targetUser, setTargetUser] = useState("");
  const [ipv4, setIpv4] = useState(Boolean(state?.uploadIpv4));
  const [globalIpv6, setGlobalIpv6] = useState(false);
  const [overwrite, setOverwrite] = useState(false);
  const [keyCheck, setKeyCheck] = useState<KeyCheck | null>(null);
  const [checkingKeys, setCheckingKeys] = useState(false);
  const [confirmUpload, setConfirmUpload] = useState(false);
  const [checkedBackup, setCheckedBackup] = useState(false);
  const [checkedClosed, setCheckedClosed] = useState(false);
  const [checkedDelete, setCheckedDelete] = useState(false);

  const checkKeys = useCallback(async () => {
    setCheckingKeys(true);
    try {
      const result = await apiJson<KeyCheck>("/api/key-check");
      setKeyCheck(result);
    } catch (error) {
      setKeyCheck({ ready: false, why: friendlyError(error).text });
    } finally {
      setCheckingKeys(false);
    }
  }, []);

  useEffect(() => {
    const timer = window.setTimeout(() => {
      void checkKeys();
    }, 0);
    return () => window.clearTimeout(timer);
  }, [checkKeys]);

  const modified = state?.slots?.filter((slot) => slot.modified).length ?? 0;
  const users = state?.users || [];
  const otherUser = Boolean(targetUser && users.some((u) => u.id === targetUser));
  const jobRunning = state?.job?.status === "running";
  const canPrepare = Boolean(
    state?.hasSession &&
      !state.localEdit &&
      (state.readyToUpload || otherUser) &&
      state.backupReady === true &&
      (state.sendPrep?.pending ?? 0) > 0 &&
      !jobRunning,
  );
  const canSend = Boolean(
    state?.console &&
      state.paired &&
      (state.readyToUpload || otherUser) &&
      state.backupReady === true &&
      !jobRunning,
  );
  const portError =
    state?.job?.status === "error" &&
    typeof state.job.error === "object" &&
    state.job.error?.code === "port_in_use"
      ? state.job.error
      : null;

  const cryptoEntries = Object.entries(state?.job?.crypto || {});
  const progressFiles = state?.job?.progress?.files ?? 0;
  const progressTotal = state?.job?.progress?.total ?? 0;

  const openConfirm = () => {
    setCheckedBackup(false);
    setCheckedClosed(false);
    setCheckedDelete(false);
    setConfirmUpload(true);
  };

  const confirmAndUpload = () => {
    setConfirmUpload(false);
    const body: Record<string, unknown> = { ipv4, globalIpv6, overwrite };
    if (otherUser) body.to = targetUser;
    void onRun("/api/upload", body, "Started sending saves back to your PS5.");
  };

  return (
    <div className="cw-two-column">
      <section className="cw-panel">
        <div className="cw-panel-heading flex flex-wrap items-start justify-between gap-3">
          <div>
            <h2>Send edited saves back to PS5</h2>
            <p>Encrypts edited copies locally, checks transfer keys, and executes the verified PS5 Data Transfer workflow.</p>
          </div>
          <Button variant="outline" size="sm" disabled={checkingKeys} onClick={() => void checkKeys()}>
            <RefreshCw className={`size-3.5 ${checkingKeys ? "animate-spin" : ""}`} />
            Check keys
          </Button>
        </div>

        {!state?.hasSession ? (
          <div className="grid gap-3">
            <div className="cw-prerequisite">
              <PackageCheck />
              <div>
                <strong>No open save session</strong>
                <p>Download a save from your PS5 or reopen a kept download before sending.</p>
              </div>
              <Button size="sm" variant="secondary" onClick={() => onNavigate("download")}>
                Download <ArrowRight className="size-3.5" />
              </Button>
            </div>
            {state?.keptSend ? (
              <div className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-border bg-surface-2 px-4 py-3 text-xs">
                <div>
                  <strong className="text-foreground">Saved download ready to send</strong>
                  <p className="text-muted-foreground">
                    Session {state.keptSend.date}
                    {state.keptSend.edited ? " (has unsent edits)" : ""}
                    {state.keptSend.sent ? " · previously sent" : ""}
                  </p>
                </div>
                <Button
                  size="sm"
                  variant="default"
                  disabled={busy}
                  onClick={() =>
                    void onRun("/api/open-history", { session: state.keptSend!.id }, "Opened saved session for send-back.")
                  }
                >
                  Open this download
                </Button>
              </div>
            ) : null}
          </div>
        ) : (
          <div className="grid gap-4">
            <div className="cw-edit-summary">
              <div>
                <span>EDITED SAVES</span>
                <strong>{modified}</strong>
              </div>
              <div>
                <span>BACKUP CHECK</span>
                <strong>{state.backupReady === true ? "Verified" : state.backupReady === false ? "Failed" : "Checking"}</strong>
              </div>
              <div>
                <span>PREP STATUS</span>
                <strong>
                  {state.sendPrep?.pending === 0
                    ? "Prepared"
                    : state.sendPrep?.pending != null
                      ? `${state.sendPrep.pending} pending`
                      : "Ready"}
                </strong>
              </div>
            </div>

            {/* Key service status */}
            <div
              className={`flex flex-wrap items-center justify-between gap-2 rounded-lg border px-3.5 py-2.5 text-xs ${
                keyCheck?.ready
                  ? "border-good/35 bg-good/10 text-foreground"
                  : keyCheck
                    ? "border-warn/35 bg-warn/10 text-foreground"
                    : "border-border bg-surface-2 text-muted-foreground"
              }`}
            >
              <span className="flex items-center gap-2">
                {keyCheck?.ready ? <ShieldCheck className="size-4 text-good" /> : <ShieldAlert className="size-4 text-warn" />}
                <span>
                  {keyCheck?.ready
                    ? `Transfer-key service ready${keyCheck.provider ? ` (${keyCheck.provider})` : ""}`
                    : keyCheck
                      ? `Transfer-key check: ${keyCheck.why || "not ready"}${keyCheck.seconds ? ` (${keyCheck.seconds}s)` : ""}`
                      : "Checking transfer-key service…"}
                </span>
              </span>
              <Badge variant={keyCheck?.ready ? "good" : "warn"}>
                {keyCheck?.ready ? "Ready" : checkingKeys ? "Checking" : "Check"}
              </Badge>
            </div>

            {state.backupReady === false && state.backupWhy ? (
              <div className="cw-hint cw-hint-warn">
                Backup check incomplete: {state.backupWhy}
              </div>
            ) : null}

            {state.job?.stopWhy ? (
              <div className="cw-hint cw-hint-warn">
                {state.job.stopWhy.why === "region"
                  ? "This PS5 asked for a Japan-region account detail (0x8c0) missing from your download. Sign in to PSN on that user, start a download once (even if no save is found), then send back again."
                  : state.job.stopWhy.why === "account"
                    ? `Data Transfer ran as ${state.job.stopWhy.signedIn || "another PS5 user"} instead of ${state.job.stopWhy.sendTo || "the target user"}. Switch users on the PS5 and start Data Transfer again.`
                    : "The PS5 stopped the transfer before finishing."}
              </div>
            ) : null}

            {state.localEdit ? (
              <div className="cw-hint cw-hint-warn">
                You are editing a standalone local file. Reopen it from its parent PS5 download (or export it in Save Editor) to send directly back to a PS5.
              </div>
            ) : null}

            {/* Target PS5 account & network options */}
            <div className="grid gap-3 rounded-lg border border-border bg-surface-2 p-4 text-xs">
              {users.length > 0 ? (
                <label className="grid gap-1">
                  <span className="font-medium text-foreground">Destination PS5 account</span>
                  <Select
                    value={targetUser}
                    onChange={(event) => setTargetUser(event.target.value)}
                    className="h-8 text-xs"
                  >
                    <option value="">Original save owner</option>
                    {users.map((user) => (
                      <option key={user.id} value={user.id}>
                        {user.name} ({user.id})
                      </option>
                    ))}
                  </Select>
                </label>
              ) : null}

              <div className="flex items-center justify-between gap-3">
                <div>
                  <strong className="text-foreground">IPv4 send-back</strong>
                  <p className="text-muted-foreground">Use IPv4 instead of IPv6 if your LAN blocks link-local IPv6.</p>
                </div>
                <Switch aria-label="IPv4 send-back" checked={ipv4} onCheckedChange={setIpv4} />
              </div>

              <div className="flex items-center justify-between gap-3">
                <div>
                  <strong className="text-foreground">Global IPv6 send-back</strong>
                  <p className="text-muted-foreground">Advanced fallback for certain router setups.</p>
                </div>
                <Switch aria-label="Global IPv6 send-back" checked={globalIpv6} onCheckedChange={setGlobalIpv6} />
              </div>

              <div className="flex items-center justify-between gap-3">
                <div>
                  <strong className="text-foreground">Experimental: replace without deleting</strong>
                  <p className="text-muted-foreground">Off by default. Removed saves may remain on PS5 unless deleted first.</p>
                </div>
                <Switch aria-label="Experimental replace without deleting" checked={overwrite} onCheckedChange={setOverwrite} />
              </div>

              {state.uploadIpv4 ? (
                <Button
                  size="sm"
                  variant="ghost"
                  className="justify-self-start"
                  onClick={() =>
                    void onRun("/api/upload/ipv4", { on: false }, "Cleared remembered IPv4 preference.")
                  }
                >
                  Forget remembered IPv4 preference
                </Button>
              ) : null}
            </div>

            {/* Active transfer animation & real timestamped log */}
            {state.job?.status === "running" && (state.job.kind === "send-prep" || state.job.kind === "upload") ? (
              <div className="grid gap-3 rounded-xl border border-good/40 bg-card p-4 text-xs shadow-lg">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex items-center gap-3">
                    <span className="sb-transfer-pulse grid size-9 place-items-center rounded-full border border-good/50 bg-good/15 text-good">
                      <CloudUpload className="size-4" />
                    </span>
                    <div>
                      <strong className="block text-sm text-foreground">
                        {state.job.kind === "upload" ? "Sending save to your PS5…" : "Encrypting edited save…"}
                      </strong>
                      <small className="text-[11px] text-muted-foreground">
                        {state.job.stage ? state.job.stage.replaceAll("_", " ") : "working"}
                        {progressTotal > 0 ? ` · ${progressFiles} of ${progressTotal} files` : ""}
                      </small>
                    </div>
                  </div>
                  <Button size="sm" variant="outline" onClick={() => void onRun("/api/cancel", {}, "Cancel requested.")}>
                    Cancel
                  </Button>
                </div>
                <div className="sb-transfer-beam" aria-hidden="true" />
                {state.job.needPower ? (
                  <p className="rounded-lg border border-warn/40 bg-warn/10 px-3 py-2 font-medium text-warn">
                    Do NOT press your PS5’s power button during send-back — SaveBench acts as the other console and handles that automatically. (Pressing power on your PS5 puts it in rest mode and stops the transfer.)
                  </p>
                ) : null}
                {progressTotal > 0 ? (
                  <Progress value={progressFiles} max={progressTotal} tone="good" label="Transfer progress" />
                ) : null}
                {cryptoEntries.map(([name, info]) => (
                  <div key={name} className="flex flex-wrap items-center justify-between gap-2 rounded bg-surface-2 px-2.5 py-1.5">
                    <span className="font-mono">{name}</span>
                    <span className="text-muted-foreground">
                      {info.op} · {info.service} · {info.status}
                      {info.position ? ` (#${info.position})` : ""}
                      {info.elapsed != null ? ` · ${Math.round(info.elapsed)}s` : ""}
                    </span>
                  </div>
                ))}
                {state.job.log?.length ? (
                  <div className="grid gap-1">
                    <span className="text-[10px] font-medium uppercase tracking-wider text-muted-foreground">Live transfer log</span>
                    <pre className="max-h-44 overflow-auto rounded-lg border border-border bg-background p-2.5 font-mono text-[11px] leading-relaxed text-foreground/90">
                      {state.job.log.slice(-20).map(formatJobLogEntry).join("\n")}
                    </pre>
                  </div>
                ) : null}
              </div>
            ) : null}

            {/* Completed upload animation banner & log */}
            {state.job?.status === "done" && state.job.kind === "upload" ? (
              <div className="grid gap-2.5 rounded-xl border border-good/50 bg-good/10 p-4 text-xs">
                <div className="flex items-center gap-3">
                  <span className="grid size-9 place-items-center rounded-full bg-good text-background">
                    <Check className="size-5" />
                  </span>
                  <div>
                    <strong className="block text-sm text-foreground">Sent to your PS5 successfully</strong>
                    <small className="text-muted-foreground">You can now launch GTA VI on your PS5 and load the updated save.</small>
                  </div>
                </div>
                {state.job.log?.length ? (
                  <pre className="max-h-36 overflow-auto rounded-lg border border-border bg-background/80 p-2.5 font-mono text-[11px] leading-relaxed text-foreground/85">
                    {state.job.log.slice(-12).map(formatJobLogEntry).join("\n")}
                  </pre>
                ) : null}
              </div>
            ) : null}

            {portError?.pid ? (
              <div className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-danger/40 bg-danger/10 p-3 text-xs">
                <span>A previous send helper (PID {portError.pid}) is still holding the transfer port.</span>
                <Button
                  size="sm"
                  variant="destructive"
                  onClick={() =>
                    void onRun("/api/send-tool/end", { pid: portError.pid }, "Stopped lingering transfer process.")
                  }
                >
                  End it and retry
                </Button>
              </div>
            ) : null}

            <div className="flex flex-wrap gap-2">
              <Button
                variant="secondary"
                disabled={!canPrepare || busy}
                onClick={() => void onRun("/api/send-prep", targetUser ? { to: targetUser } : {}, "Started encrypting edited saves.")}
              >
                <PackageCheck className="size-4" />
                Prepare edited saves
              </Button>
              <Button
                variant="default"
                disabled={!canSend || busy}
                onClick={openConfirm}
              >
                <CloudUpload className="size-4" />
                Send to PS5
              </Button>
              {!state.readyToUpload && !otherUser ? (
                <Button variant="ghost" onClick={() => onNavigate("edit")}>
                  <Wrench className="size-4" />
                  Open editor
                </Button>
              ) : null}
            </div>
          </div>
        )}
      </section>

      <aside className="cw-side-stack">
        <section className="cw-panel">
          <div className="cw-panel-heading">
            <div>
              <h2>Safety checklist</h2>
            </div>
          </div>
          <ol className="cw-mini-list">
            <li>Prepare edited saves so encryption finishes before touching your PS5.</li>
            <li>Close GTA VI completely and verify your local backup is green.</li>
            <li>Review the transfer confirmation dialog carefully before starting upload.</li>
            <li>Keep SaveBench open until the PS5 returns to its home screen.</li>
          </ol>
        </section>

        <section className="cw-panel">
          <div className="cw-panel-heading">
            <div>
              <h2>Recovery tools</h2>
              <p>If a send fails or a cloud save looks damaged, you can re-pack flagged saves here.</p>
            </div>
          </div>
          <Button
            variant="outline"
            size="sm"
            disabled={!state?.hasSession || !state?.slots?.length || busy}
            onClick={async () => {
              const files = (state?.slots || []).filter((s) => s.modified).map((s) => s.file);
              if (!files.length) {
                push("No modified saves to re-pack.", "info");
                return;
              }
              try {
                await apiJson("/api/cloud-fix", { body: { files, selectionId: state?.selectionId } });
                await onRefresh();
                push("Started re-packing edited saves.", "success");
              } catch (error) {
                push(friendlyError(error).text, "error");
              }
            }}
          >
            <RefreshCw className="size-3.5" />
            Re-pack edited saves
          </Button>
        </section>
      </aside>

      <ConfirmDialog
        open={confirmUpload}
        title="Confirm PS5 save transfer"
        description="Please confirm each step before SaveBench opens the Data Transfer upload listener."
        confirmLabel="Start PS5 upload"
        destructive={!overwrite}
        busy={busy}
        onCancel={() => setConfirmUpload(false)}
        onConfirm={() => {
          if (!checkedBackup || !checkedClosed || (!overwrite && !checkedDelete)) {
            push("Check all required safety confirmations first.", "warn");
            return;
          }
          confirmAndUpload();
        }}
      >
        <div className="grid gap-3 text-xs">
          <label className="flex cursor-pointer items-start gap-2.5 rounded-lg border border-border bg-surface-2 p-3">
            <input type="checkbox" checked={checkedBackup} onChange={(e) => setCheckedBackup(e.target.checked)} className="mt-0.5" />
            <span>I confirmed SaveBench shows a verified local backup for this session.</span>
          </label>
          <label className="flex cursor-pointer items-start gap-2.5 rounded-lg border border-border bg-surface-2 p-3">
            <input type="checkbox" checked={checkedClosed} onChange={(e) => setCheckedClosed(e.target.checked)} className="mt-0.5" />
            <span>GTA VI is closed and the PS5 is sitting on its home screen.</span>
          </label>
          {!overwrite ? (
            <label className="flex cursor-pointer items-start gap-2.5 rounded-lg border border-warn/35 bg-warn/10 p-3">
              <input type="checkbox" checked={checkedDelete} onChange={(e) => setCheckedDelete(e.target.checked)} className="mt-0.5" />
              <span>I understand I must delete the existing GTA VI save on the PS5 when prompted (or right before starting Data Transfer) so the edited save cleanly replaces it.</span>
            </label>
          ) : (
            <div className="flex items-start gap-2 rounded-lg border border-warn/35 bg-warn/10 p-3 text-warn">
              <CircleAlert className="mt-0.5 size-4 shrink-0" />
              <span>Experimental overwrite-without-deleting is enabled. Saves removed from this session may stay on your PS5.</span>
            </div>
          )}
          <div className="flex items-center gap-2 text-muted-foreground">
            <Check className="size-3.5 text-good" />
            <span>
              Target: {otherUser ? users.find((u) => u.id === targetUser)?.name || targetUser : "Original owner"} ·{" "}
              {ipv4 ? "IPv4" : globalIpv6 ? "Global IPv6" : "Default LAN"}
            </span>
          </div>
        </div>
      </ConfirmDialog>
    </div>
  );
}
