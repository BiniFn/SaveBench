import { useCallback, useEffect, useState } from "react";
import {
  Activity, ArrowDownToLine, ArrowRight, Check, ChevronRight, CircleAlert,
  CircleHelp, CloudDownload, Gamepad2, KeyRound, LoaderCircle, LockKeyhole,
  Monitor, PackageCheck, RefreshCw, ShieldCheck, Wrench,
} from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { ConfirmDialog } from "@/components/ui/dialog";
import { Switch } from "@/components/ui/switch";
import { useToast } from "@/components/ui/toast";
import {
  apiJson,
  formatDate,
  friendlyError,
  type ConsoleInfo,
  type GarageJob,
  type GarageState,
} from "@/lib/garage-api";
import { translate, useLocale } from "@/lib/locale";
import { formatJobLogEntry } from "@/lib/sg-art";
import SaveEditor from "./editor/SaveEditor";
import { LocalFilesAndHistory } from "./workflow/LocalFilesAndHistory";
import { SendWorkflow } from "./workflow/SendWorkflow";
import { SigninAndAccounts } from "./workflow/SigninAndAccounts";
import "./core-workflow.css";

export type WorkflowRoute = "connect" | "signin" | "pair" | "download" | "edit" | "send";

export interface CoreWorkflowProps {
  route: WorkflowRoute;
  onNavigate: (route: string) => void;
}

type ConsoleCandidate = ConsoleInfo & { host: string };
type FirewallStatus = { supported?: boolean; ok?: boolean; rules?: unknown[]; blocked?: unknown[]; profile?: string };

const steps: Array<{ id: WorkflowRoute; name: string }> = [
  { id: "connect", name: "Connect" },
  { id: "signin", name: "Sign in" },
  { id: "pair", name: "Pair" },
  { id: "download", name: "Download" },
  { id: "edit", name: "Edit" },
  { id: "send", name: "Send back" },
];

function jobName(job?: GarageJob) {
  if (!job) return "No active job";
  if (job.needPower && job.kind !== "upload") return "Hold PS5 power button (1 sec · 1 beep)";
  if (job.stage === "need_power") return "Hold PS5 power button (1 sec · 1 beep)";
  return [job.kind?.replaceAll("-", " "), job.stage?.replaceAll("_", " ")].filter(Boolean).join(" · ") || "SaveBench job";
}

function Header({ route, onNavigate, state }: { route: WorkflowRoute; onNavigate: CoreWorkflowProps["onNavigate"]; state: GarageState | null }) {
  const completed: Record<WorkflowRoute, boolean> = {
    connect: Boolean(state?.console),
    signin: Boolean(state?.garlic?.signedIn || state?.ownPs5?.alone),
    pair: Boolean(state?.paired),
    download: Boolean(state?.hasSession || state?.localEdit),
    edit: Boolean(state?.hasSession || state?.localEdit),
    send: Boolean(state?.readyToUpload),
  };
  return (
    <nav className="cw-stepper" aria-label="Save workflow">
      {steps.map((step, index) => (
        <button
          key={step.id}
          type="button"
          className={`cw-stepper-item ${step.id === route ? "is-current" : ""} ${completed[step.id] ? "is-done" : ""}`}
          aria-current={step.id === route ? "step" : undefined}
          onClick={() => onNavigate(step.id)}
        >
          <span className="cw-step-number">
            {completed[step.id] && step.id !== route ? <Check aria-hidden="true" /> : String(index + 1).padStart(2, "0")}
          </span>
          <span>{translate(step.name)}</span>
          {index < steps.length - 1 ? <ChevronRight className="cw-step-chevron" aria-hidden="true" /> : null}
        </button>
      ))}
    </nav>
  );
}

function SectionHeading({
  eyebrow,
  title,
  description,
  icon: Icon,
  right,
}: {
  eyebrow: string;
  title: string;
  description: string;
  icon: typeof Gamepad2;
  right?: React.ReactNode;
}) {
  return (
    <header className="cw-page-heading">
      <div className="cw-heading-icon"><Icon aria-hidden="true" /></div>
      <div className="cw-heading-copy">
        <p className="cw-eyebrow">{translate(eyebrow)}</p>
        <h1>{translate(title)}</h1>
        <p className="cw-description">{translate(description)}</p>
      </div>
      {right ? <div className="cw-heading-extra">{right}</div> : null}
    </header>
  );
}

function JobStatus({ job, onCancel, busy }: { job?: GarageJob; onCancel: () => void; busy: boolean }) {
  if (!job || job.status !== "running") return null;
  const progress = job.progress?.total
    ? `${job.progress.files ?? 0} of ${job.progress.total} files`
    : "SaveBench is working on this task.";
  const showDownloadPower = Boolean(job.needPower && job.kind !== "upload");
  const recentLogs = (job.log || []).slice(-6).map(formatJobLogEntry);
  return (
    <div className="grid gap-2">
      <div className="cw-job" role="status" aria-live="polite">
        <span className="cw-job-icon"><LoaderCircle aria-hidden="true" /></span>
        <span className="cw-job-copy">
          <strong>{translate(jobName(job))}</strong>
          <small>{translate(showDownloadPower ? "Hold the physical power button on your PS5 for about 1 second until you hear 1 beep, then let go." : progress)}</small>
        </span>
        <button type="button" className="cw-quiet-button" onClick={onCancel} disabled={busy}>
          {translate("Cancel job")}
        </button>
      </div>
      <div className="sb-transfer-beam" aria-hidden="true" />
      {showDownloadPower ? (
        <div className="flex items-start gap-3 rounded-xl border border-warn/50 bg-warn/15 px-4 py-3 text-sm text-foreground" role="alert">
          <CircleAlert className="mt-0.5 size-5 shrink-0 text-warn" aria-hidden="true" />
          <div className="grid gap-1">
            <strong className="text-base text-warn">Hold the PS5 power button for 1 second until you hear 1 beep</strong>
            <span className="text-xs text-foreground/90">
              Use the physical power button on the PS5 console itself — not the PS button on the controller. Let go right after the 1st beep so the PS5 restarts into Data Transfer mode (holding it longer turns the PS5 off). You have about 5 minutes.
            </span>
          </div>
        </div>
      ) : null}
      {recentLogs.length > 0 ? (
        <pre className="max-h-28 overflow-auto rounded-lg border border-border bg-background/90 px-3 py-2 font-mono text-[11px] leading-relaxed text-muted-foreground">
          {recentLogs.join("\n")}
        </pre>
      ) : null}
    </div>
  );
}

function JobResult({ job }: { job?: GarageJob }) {
  if (job?.status !== "error") return null;
  const detail = typeof job.error === "string" ? job.error : job.error?.detail;
  const code = typeof job.error === "string" ? job.error : job.error?.code || "job_failed";
  const problem = friendlyError({ code, detail });
  const recentLogs = (job.log || []).slice(-8).map(formatJobLogEntry);
  return (
    <div className="grid gap-2">
      <div className="cw-alert" role="alert">
        <CircleAlert aria-hidden="true" />
        <div>
          <strong>{translate(problem.text)}</strong>
          <small>{translate("Last job")}: {translate(jobName(job))} · {translate("Service code")}: {code}</small>
        </div>
      </div>
      {recentLogs.length > 0 ? (
        <pre className="max-h-32 overflow-auto rounded-lg border border-danger/30 bg-background/90 px-3 py-2 font-mono text-[11px] leading-relaxed text-muted-foreground">
          {recentLogs.join("\n")}
        </pre>
      ) : null}
    </div>
  );
}

function WorkflowAlert({ error, onClose }: { error: { code: string; text: string } | null; onClose: () => void }) {
  if (!error) return null;
  return (
    <div className="cw-alert" role="alert">
      <CircleAlert aria-hidden="true" />
      <div>
        <strong>{translate(error.text)}</strong>
        <small>{translate("Service code")}: {error.code}</small>
      </div>
      <button type="button" onClick={onClose} aria-label={translate("Dismiss message")}>×</button>
    </div>
  );
}

function ConnectScreen({
  state,
  candidates,
  discoveryDone,
  busy,
  onDiscover,
  onSelect,
  onHost,
  onRun,
  onNavigate,
  push,
  setError,
}: {
  state: GarageState | null;
  candidates: ConsoleCandidate[];
  discoveryDone: boolean;
  busy: boolean;
  onDiscover: () => void;
  onSelect: (host: string) => void;
  onHost: (host: string) => void;
  onRun: (path: string, body?: Record<string, unknown>, okMessage?: string) => Promise<unknown>;
  onNavigate: CoreWorkflowProps["onNavigate"];
  push: (text: string, variant?: "success" | "error" | "info" | "warn") => void;
  setError: (error: { code: string; text: string } | null) => void;
}) {
  const [host, setHost] = useState("");
  const authReady = Boolean(state?.garlic?.signedIn || state?.ownPs5?.alone);
  return (
    <>
      <SectionHeading
        eyebrow="01 · CONSOLE"
        title="Connect your PS5"
        description="Find your console on the local network, reconnect your last PS5, or open a local save file."
        icon={Gamepad2}
      />
      <div className="cw-two-column">
        <section className="cw-panel">
          <div className="cw-panel-heading">
            <div>
              <h2>{translate("Console connection")}</h2>
              <p>{translate("Discovery uses Save Garage’s local console search.")}</p>
            </div>
          </div>
          {state?.console ? (
            <div className="cw-selected-console">
              <span className="cw-console-icon"><Monitor aria-hidden="true" /></span>
              <span className="cw-console-copy">
                <strong>{state.console.name || "PS5 selected"}</strong>
                <small>
                  {state.console.host || "Local address unavailable"}
                  {state.console.firmware ? ` · System software ${state.console.firmware}` : ""}
                </small>
              </span>
              <span className="cw-connected"><span />{translate("Selected")}</span>
            </div>
          ) : (
            <div className="cw-empty-console">
              <span className="cw-empty-icon"><Gamepad2 aria-hidden="true" /></span>
              <strong>{translate("No PS5 selected")}</strong>
              <span>{translate("Keep the PS5 on its home screen and connect it to the same router as this computer.")}</span>
            </div>
          )}
          <div className="cw-actions">
            <button className="cw-primary-button" type="button" onClick={onDiscover} disabled={busy}>
              <RefreshCw aria-hidden="true" className={busy ? "cw-spin" : ""} />
              {translate(busy ? "Searching network…" : "Find my PS5")}
            </button>
            <Button
              variant="secondary"
              disabled={busy}
              onClick={async () => {
                const result = await onRun("/api/console/last", {});
                if (result === null) return;
                const found = typeof result === "object" && (result as { found?: boolean }).found;
                if (!found) {
                  const msg = {
                    code: "no_last_console",
                    text: "No last connected PS5 found. Use Find my PS5 or enter its address.",
                  };
                  setError(msg);
                  push(msg.text, "error");
                }
              }}
            >
              Use last PS5
            </Button>
            <Button
              variant="outline"
              disabled={busy}
              onClick={() => void onRun("/api/network", {}, "Local network check finished.")}
            >
              Check network
            </Button>
          </div>
          {state?.network ? (
            <p className="cw-hint">
              Network check: {state.network.ok ? "OK" : "Issue detected"}
              {state.network.proxy ? " · proxy detected (may interfere with pairing)" : ""}
            </p>
          ) : null}
          {discoveryDone ? (
            <div className="cw-candidate-list" aria-live="polite">
              {candidates.length ? (
                candidates.map((item) => (
                  <article className="cw-candidate" key={item.host}>
                    <div>
                      <strong>{item.name || "PlayStation 5"}</strong>
                      <small>{item.host}{item.firmware ? ` · System software ${item.firmware}` : ""}</small>
                    </div>
                    <button className="cw-secondary-button" type="button" disabled={busy} onClick={() => onSelect(item.host)}>
                      {translate("Use PS5")}<ArrowRight aria-hidden="true" />
                    </button>
                  </article>
                ))
              ) : (
                <p className="cw-empty-note">{translate("No PS5 answered. Check its power and network, then search again or enter its address.")}</p>
              )}
            </div>
          ) : null}
          <form className="cw-address-form" onSubmit={(event) => { event.preventDefault(); onHost(host.trim()); }}>
            <label htmlFor="cw-host">{translate("Enter an address")}</label>
            <div>
              <input
                id="cw-host"
                inputMode="decimal"
                autoComplete="off"
                placeholder="192.168.1.50"
                value={host}
                onChange={(event) => setHost(event.target.value)}
              />
              <button className="cw-secondary-button" type="submit" disabled={busy || !host.trim()}>
                {translate("Use address")}
              </button>
            </div>
            <small>{translate("On PS5: Settings → Network → Connection Status → View Connection Status.")}</small>
          </form>
        </section>

        <aside className="cw-side-stack">
          <section className="cw-panel">
            <div className="cw-panel-heading"><div><h2>{translate("Next in the workflow")}</h2></div></div>
            <div className="cw-next-step">
              <span className="cw-next-icon"><LockKeyhole aria-hidden="true" /></span>
              <div>
                <strong>{translate(authReady ? "Pair this console" : "Sign in to GarlicSaves")}</strong>
                <p>{translate(authReady ? "Pair once so SaveBench can transfer saves." : "Sign in or link multiple GarlicSaves accounts for pairing and transfers.")}</p>
              </div>
            </div>
            <button className="cw-text-button" type="button" onClick={() => onNavigate(authReady ? "pair" : "signin")}>
              {translate("Continue to")} {translate(authReady ? "pairing" : "sign in")}<ArrowRight aria-hidden="true" />
            </button>
          </section>
          <section className="cw-panel">
            <div className="cw-panel-heading"><div><h2>Offline save files</h2></div></div>
            <p className="cw-panel-note">Already have a decrypted file, encrypted PS5 archive, Xbox save, or downloaded backup on this computer?</p>
            <Button variant="outline" size="sm" onClick={() => onNavigate("download")}>
              Open local files & history <ArrowRight className="size-3.5" />
            </Button>
          </section>
        </aside>
      </div>
    </>
  );
}

function PairScreen({
  state,
  busy,
  onRun,
  onNavigate,
}: {
  state: GarageState | null;
  busy: boolean;
  onRun: (path: string, body?: Record<string, unknown>, okMessage?: string) => Promise<unknown>;
  onNavigate: CoreWorkflowProps["onNavigate"];
}) {
  const { push } = useToast();
  const [confirmForget, setConfirmForget] = useState(false);
  const [fw, setFw] = useState<FirewallStatus | null>(null);
  const signedIn = Boolean(state?.garlic?.signedIn || state?.ownPs5?.alone);
  const keyRefused = Boolean(state?.garlic?.refused);
  const ready = Boolean(state?.console && signedIn && !keyRefused);

  const checkFirewall = async () => {
    try {
      const res = await apiJson<FirewallStatus>("/api/firewall");
      setFw(res);
    } catch (reason) {
      push(friendlyError(reason).text, "error");
    }
  };

  return (
    <>
      <SectionHeading
        eyebrow="03 · PAIRING"
        title="Pair your PS5"
        description="Pairing lets SaveBench and your PS5 exchange saves over your home network."
        icon={ShieldCheck}
        right={state?.paired ? <span className="cw-status-chip"><span />{translate("Paired")}</span> : undefined}
      />
      <div className="cw-two-column">
        <section className="cw-panel">
          <div className="cw-panel-heading">
            <div>
              <h2>{translate("Pairing checklist")}</h2>
              <p>{translate("Leave the PS5 awake and on its home screen until the pairing completes.")}</p>
            </div>
          </div>
          {!state?.console ? (
            <div className="cw-prerequisite">
              <Gamepad2 />
              <div><strong>Connect a PS5 first</strong><p>Pairing needs the selected console.</p></div>
              <Button size="sm" variant="secondary" onClick={() => onNavigate("connect")}>Connect <ArrowRight className="size-3.5" /></Button>
            </div>
          ) : null}
          {!signedIn ? (
            <div className="cw-prerequisite">
              <KeyRound />
              <div><strong>Sign in first</strong><p>Pairing needs GarlicSaves or an enabled own-PS5 worker.</p></div>
              <Button size="sm" variant="secondary" onClick={() => onNavigate("signin")}>Sign in <ArrowRight className="size-3.5" /></Button>
            </div>
          ) : null}
          {keyRefused ? (
            <div className="cw-prerequisite cw-prerequisite-warn">
              <CircleAlert />
              <div><strong>Sign-in key was refused by GarlicSaves</strong><p>Your saved GarlicSaves key is no longer accepted. Sign in again to restore pairing and downloads.</p></div>
              <Button size="sm" variant="secondary" onClick={() => onNavigate("signin")}>Sign in again <ArrowRight className="size-3.5" /></Button>
            </div>
          ) : null}
          {state?.pairingStatus === "previous" ? (
            <div className="cw-hint cw-hint-warn">This console has an older pairing. Pair it again for the current system software.</div>
          ) : null}
          {state?.job?.kind === "pair" && state.job.stage === "pair_key_retry" ? (
            <div className="cw-hint cw-hint-warn">
              The PS5 gave up waiting for its transfer keys, but SaveBench is still listening. Pick “SaveBench Pairing” on your PS5 again — or restart the listener below.
            </div>
          ) : null}
          {state?.job?.kind === "pair" && state.job.stage === "key_rate_wait" ? (
            <div className="cw-hint cw-hint-warn">
              Transfer-key service asked SaveBench to wait briefly before retrying. Leave this page open; SaveBench retries automatically.
            </div>
          ) : null}
          <ol className="cw-pair-steps">
            <li><span>1</span><div><strong>Start pairing here.</strong><p>SaveBench opens the multi-adapter pairing listener for your console.</p></div></li>
            <li><span>2</span><div><strong>On PS5, open Settings → System Software → Data Transfer.</strong><p>Choose the “SaveBench Pairing” entry when it appears.</p></div></li>
            <li><span>3</span><div><strong>Wait for SaveBench to confirm the pairing.</strong><p>The PS5 may display a transfer warning after pairing; SaveBench’s paired status is the confirmation.</p></div></li>
          </ol>
          <div className="cw-actions">
            {state?.paired ? (
              <Button variant="default" onClick={() => onNavigate("download")}>
                <Check className="size-4" /> Continue to download
              </Button>
            ) : (
              <Button variant="default" disabled={!ready || busy} onClick={() => void onRun("/api/pair", {}, "Pairing started.")}>
                <ShieldCheck className="size-4" /> {busy ? "Starting pairing…" : "Start pairing"}
              </Button>
            )}
            {state?.job?.kind === "pair" && state.job.status === "running" ? (
              <>
                {state.job.stage === "pair_key_retry" ? (
                  <Button
                    variant="secondary"
                    disabled={busy}
                    onClick={async () => {
                      await onRun("/api/cancel", {}, "Restarting pairing listener…");
                      for (let i = 0; i < 16; i += 1) {
                        await new Promise((r) => window.setTimeout(r, 250));
                        try {
                          const s = await apiJson<GarageState>("/api/state");
                          if (s?.job?.status !== "running") break;
                        } catch {
                          break;
                        }
                      }
                      await onRun("/api/pair", {}, "Pairing listener restarted.");
                    }}
                  >
                    <RefreshCw className="size-4" /> Restart listener
                  </Button>
                ) : null}
                <Button variant="ghost" disabled={busy} onClick={() => void onRun("/api/cancel", {}, "Pairing cancelled.")}>
                  Cancel pairing
                </Button>
              </>
            ) : null}
            {state?.paired ? (
              <Button variant="destructive" disabled={busy} onClick={() => setConfirmForget(true)}>Forget pairing</Button>
            ) : null}
          </div>
          {state?.paired ? <p className="cw-success-line"><Check />Pairing is ready for this SaveBench session.</p> : null}
        </section>

        <aside className="cw-side-stack">
          <section className="cw-panel">
            <div className="cw-panel-heading"><div><h2>Selected console</h2></div></div>
            {state?.console ? (
              <div className="cw-detail-row">
                <Monitor />
                <span><strong>{state.console.name || "PS5"}</strong><small>{state.console.host || "Address unavailable"}</small></span>
              </div>
            ) : (
              <p className="cw-panel-note">No console selected yet.</p>
            )}
          </section>

          <section className="cw-panel">
            <div className="cw-panel-heading"><div><h2>Pairing options</h2></div></div>
            <div className="grid gap-3 text-xs">
              <div className="flex items-center justify-between gap-3 rounded-lg border border-border bg-surface-2 px-3 py-2.5">
                <div>
                  <strong className="text-foreground">Remember pairing</strong>
                  <p className="text-muted-foreground">Keep pairing data across restarts.</p>
                </div>
                <Switch
                  aria-label="Remember pairing"
                  checked={state?.rememberPairing !== false}
                  disabled={busy}
                  onCheckedChange={(checked) =>
                    void onRun("/api/pair/settings", { remember: checked }, `Remember pairing ${checked ? "enabled" : "turned off"}.`)
                  }
                />
              </div>
              <div className="flex flex-wrap gap-2">
                <Button size="sm" variant="outline" onClick={() => void checkFirewall()}>Check Windows firewall</Button>
                {fw?.supported && !fw.ok ? (
                  <Button size="sm" variant="secondary" onClick={() => void onRun("/api/firewall/allow", {}, "Requested firewall rule update.")}>
                    Allow pairing rules
                  </Button>
                ) : null}
              </div>
              {fw ? (
                <p className="text-muted-foreground">
                  {fw.supported ? `Firewall status: ${fw.ok ? "OK" : "Action needed"}${fw.profile ? ` · ${fw.profile}` : ""}` : "Windows firewall check applies on Windows hosts only."}
                </p>
              ) : null}
            </div>
          </section>
        </aside>
      </div>

      <ConfirmDialog
        open={confirmForget}
        title="Forget PS5 pairing?"
        description="You will need to pair again before downloading or sending saves back to this PS5."
        confirmLabel="Forget pairing"
        destructive
        onCancel={() => setConfirmForget(false)}
        onConfirm={() => {
          setConfirmForget(false);
          void onRun("/api/pair/forget", {}, "Pairing forgotten.");
        }}
      />
    </>
  );
}

function DownloadScreen({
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
  onNavigate: CoreWorkflowProps["onNavigate"];
}) {
  const { push } = useToast();
  const [reuse, setReuse] = useState(true);
  const [confirmReplace, setConfirmReplace] = useState(false);
  const canDownload = Boolean(state?.console && state?.paired && (state?.garlic?.signedIn || state?.ownPs5?.alone) && !state?.garlic?.refused);
  const chooseAccounts = state?.job?.stage === "choose_account" && state.job.accounts?.length ? state.job.accounts : null;

  const startDownload = () => {
    if (state?.readyToUpload) return;
    if (state?.hasSession) {
      setConfirmReplace(true);
      return;
    }
    void onRun("/api/download", { reuse }, "Started PS5 save download.");
  };

  return (
    <div className="grid gap-5">
      <SectionHeading
        eyebrow="04 · DOWNLOAD"
        title="Download or open a save"
        description="Copy GTA VI saves from your PS5 with automatic backups, or open local saves on this computer."
        icon={CloudDownload}
        right={state?.hasSession ? <span className="cw-status-chip"><span />{translate("Save session open")}</span> : undefined}
      />
      <div className="cw-two-column">
        <section className="cw-panel">
          <div className="cw-panel-heading">
            <div>
              <h2>{translate("Save session")}</h2>
              <p>{translate("SaveBench keeps the original copy locally so edits can always be undone.")}</p>
            </div>
          </div>
          {!state?.console ? (
            <div className="cw-prerequisite">
              <Gamepad2 /><div><strong>Choose a PS5</strong><p>SaveBench needs the console you want to read.</p></div>
              <Button size="sm" variant="secondary" onClick={() => onNavigate("connect")}>Connect <ArrowRight className="size-3.5" /></Button>
            </div>
          ) : null}
          {!state?.paired ? (
            <div className="cw-prerequisite">
              <ShieldCheck /><div><strong>Pair the console</strong><p>The PS5 must be paired before downloading.</p></div>
              <Button size="sm" variant="secondary" onClick={() => onNavigate("pair")}>Pair <ArrowRight className="size-3.5" /></Button>
            </div>
          ) : null}
          {!state?.garlic?.signedIn && !state?.ownPs5?.alone ? (
            <div className="cw-prerequisite">
              <KeyRound /><div><strong>Sign in to GarlicSaves</strong><p>Download and save decryption require a service sign-in or own PS5 worker.</p></div>
              <Button size="sm" variant="secondary" onClick={() => onNavigate("signin")}>Sign in <ArrowRight className="size-3.5" /></Button>
            </div>
          ) : null}
          {state?.garlic?.refused ? (
            <div className="cw-prerequisite cw-prerequisite-warn">
              <CircleAlert /><div><strong>Sign-in key was refused by GarlicSaves</strong><p>Your saved GarlicSaves key is no longer accepted. Sign in again to restore downloads.</p></div>
              <Button size="sm" variant="secondary" onClick={() => onNavigate("signin")}>Sign in again <ArrowRight className="size-3.5" /></Button>
            </div>
          ) : null}

          {chooseAccounts ? (
            <div className="grid gap-2 rounded-lg border border-warn/40 bg-warn/10 p-3.5 text-xs">
              <strong className="text-foreground">Choose the PS5 account to download</strong>
              <div className="flex flex-wrap gap-2">
                {chooseAccounts.map((acc) => (
                  <Button
                    key={acc.id}
                    size="sm"
                    variant="default"
                    onClick={() => void onRun("/api/choose-account", { owner: acc.id }, `Selected ${acc.name}.`)}
                  >
                    {acc.name} ({acc.id})
                  </Button>
                ))}
              </div>
            </div>
          ) : null}

          {state?.backupReady === false && state.backupWhy ? (
            <div className="cw-hint cw-hint-warn">
              Local backup check incomplete: {state.backupWhy}
            </div>
          ) : null}

          {state?.hasSession ? (
            <div className="cw-session-card">
              <span className="cw-session-icon"><PackageCheck aria-hidden="true" /></span>
              <div>
                <strong>Local save session available</strong>
                <p>{state.slots?.length ?? 0} {(state.slots?.length ?? 0) === 1 ? "save" : "saves"} in the current session.</p>
                {state.readyToUpload ? <small className="cw-unsent">Unsent edits waiting — review Send back before replacing this session.</small> : null}
              </div>
            </div>
          ) : (
            <div className="cw-download-intro">
              <span className="cw-download-icon"><ArrowDownToLine aria-hidden="true" /></span>
              <div><strong>Before you begin</strong><p>Save to a manual slot in GTA VI, close the game, and leave the PS5 on its home screen. When SaveBench asks during download, hold the PS5’s physical power button for about 1 second until you hear 1 beep, then let go.</p></div>
            </div>
          )}

          <div className="flex items-center justify-between gap-3 rounded-lg border border-border bg-surface-2 px-3 py-2 text-xs">
            <span className="text-muted-foreground">Reuse cached decrypted copies when unchanged</span>
            <Switch aria-label="Reuse cached decrypted copies" checked={reuse} onCheckedChange={setReuse} />
          </div>

          <div className="cw-download-actions">
            <Button variant="default" disabled={!canDownload || busy || Boolean(state?.readyToUpload)} onClick={startDownload}>
              <CloudDownload className="size-4" />
              {busy ? "Starting download…" : state?.hasSession ? "Download again" : "Download save"}
            </Button>
            {state?.backupReady === false && state.backupWhy ? (
            <div className="cw-hint cw-hint-warn">
              Local backup check incomplete: {state.backupWhy}
            </div>
          ) : null}

          {state?.hasSession ? (
              <Button variant="secondary" onClick={() => onNavigate("edit")}>
                <Wrench className="size-4" /> Open save editor
              </Button>
            ) : null}
          </div>

          {state?.hasSession && state.slots?.length ? (
            <div className="cw-save-list">
              <h3>Current saves</h3>
              {state.slots.map((slot) => (
                <div className="cw-save-row" key={slot.file}>
                  <span className={`cw-save-dot ${slot.modified ? "edited" : ""}`} />
                  <span className="min-w-0 flex-1">
                    <strong>{slot.subtitle || slot.file}</strong>
                    <small>
                      {slot.modified
                        ? "Edited locally"
                        : slot.decrypt
                          ? `Decryption: ${slot.decrypt}${slot.decryptInfo?.stage ? ` (${slot.decryptInfo.stage})` : ""}`
                          : "Original backup kept"}
                      {slot.savedAt ? ` · Saved ${formatDate(slot.savedAt)}` : ""}
                    </small>
                  </span>
                  {slot.decrypt === "waiting" || slot.decrypt === "failed" ? (
                    <Button
                      size="sm"
                      variant="secondary"
                      onClick={async () => {
                        try {
                          await apiJson("/api/decrypt-slot", {
                            body: { file: slot.file, selectionId: state.selectionId, retry: slot.decrypt === "failed" },
                          });
                          await onRefresh();
                          push(`Queued decrypt for ${slot.file}.`, "info");
                        } catch (reason) {
                          push(friendlyError(reason).text, "error");
                        }
                      }}
                    >
                      {slot.decrypt === "failed" ? "Retry" : "Decrypt"}
                    </Button>
                  ) : (
                    <Badge variant={slot.modified ? "warn" : "good"}>{slot.modified ? "Edited" : "Safe"}</Badge>
                  )}
                </div>
              ))}
            </div>
          ) : null}
        </section>

        <aside className="cw-side-stack">
          <section className="cw-panel">
            <div className="cw-panel-heading"><div><h2>What happens next</h2></div></div>
            <ol className="cw-mini-list">
              <li>SaveBench requests the save transfer from your PS5.</li>
              <li>The PS5 switches into Data Transfer mode and returns home.</li>
              <li>SaveBench backs up the originals and decrypts your working copy on demand.</li>
            </ol>
          </section>
          <section className="cw-panel">
            <div className="cw-panel-heading"><div><h2>Quick jump</h2></div></div>
            <p className="cw-panel-note">Need to check an archive or inspect saves offline?</p>
            <div className="flex flex-wrap gap-2">
              <Button size="sm" variant="outline" onClick={() => onNavigate("tools")}>Workbench</Button>
              <Button size="sm" variant="outline" onClick={() => onNavigate("transfer")}>Transfer Hub</Button>
            </div>
          </section>
        </aside>
      </div>

      <LocalFilesAndHistory state={state} onRefresh={onRefresh} onNavigate={onNavigate} />

      <ConfirmDialog
        open={confirmReplace}
        title="Replace open download session?"
        description="Your previous download remains in Local History on this computer. Start a fresh download from your PS5?"
        confirmLabel="Download again"
        onCancel={() => setConfirmReplace(false)}
        onConfirm={() => {
          setConfirmReplace(false);
          void onRun("/api/download", { reuse }, "Started fresh PS5 save download.");
        }}
      />
    </div>
  );
}

export default function CoreWorkflow({ route, onNavigate }: CoreWorkflowProps) {
  const { t } = useLocale();
  const { push } = useToast();
  const [state, setState] = useState<GarageState | null>(null);
  const [serviceUnavailable, setServiceUnavailable] = useState(false);
  const [actionBusy, setActionBusy] = useState(false);
  const [discovering, setDiscovering] = useState(false);
  const [candidates, setCandidates] = useState<ConsoleCandidate[]>([]);
  const [discoveryDone, setDiscoveryDone] = useState(false);
  const [error, setError] = useState<{ code: string; text: string } | null>(null);

  const refresh = useCallback(async (signal?: AbortSignal) => {
    try {
      const next = await apiJson<GarageState>("/api/state", { signal });
      setState(next);
      setServiceUnavailable(false);
      return next;
    } catch (failure) {
      if ((failure as Error).name !== "AbortError") setServiceUnavailable(true);
      return null;
    }
  }, []);

  useEffect(() => {
    let stopped = false;
    let timer = 0;
    const controller = new AbortController();
    const poll = async () => {
      await refresh(controller.signal);
      if (!stopped) timer = window.setTimeout(poll, 1400);
    };
    void poll();
    return () => {
      stopped = true;
      controller.abort();
      window.clearTimeout(timer);
    };
  }, [refresh]);

  const run = async (
    path: string,
    body: Record<string, unknown> = {},
    okMessage?: string,
  ): Promise<unknown> => {
    setActionBusy(true);
    setError(null);
    try {
      const result = await apiJson(path, { body });
      await refresh();
      if (okMessage) push(okMessage, "success");
      return result;
    } catch (failure) {
      const msg = friendlyError(failure);
      setError(msg);
      push(msg.text, "error");
      return null;
    } finally {
      setActionBusy(false);
    }
  };

  const discover = async () => {
    setDiscovering(true);
    setDiscoveryDone(false);
    setError(null);
    try {
      const result = await apiJson<{ consoles?: ConsoleCandidate[] }>("/api/discover", { body: {} });
      setCandidates(Array.isArray(result.consoles) ? result.consoles : []);
      setDiscoveryDone(true);
    } catch (failure) {
      setError(friendlyError(failure));
      setDiscoveryDone(true);
    } finally {
      setDiscovering(false);
    }
  };

  const selectConsole = async (host: string) => {
    setActionBusy(true);
    setError(null);
    try {
      const next = await apiJson<GarageState>("/api/console", { body: { host } });
      setState(next);
      setServiceUnavailable(false);
      push(`Selected PS5 at ${host}.`, "success");
      onNavigate(next.garlic?.signedIn || next.ownPs5?.alone ? "pair" : "signin");
    } catch (failure) {
      setError(friendlyError(failure));
    } finally {
      setActionBusy(false);
    }
  };

  const content =
    route === "connect" ? (
      <ConnectScreen
        state={state}
        candidates={candidates}
        discoveryDone={discoveryDone}
        busy={actionBusy || discovering}
        onDiscover={() => void discover()}
        onSelect={(h) => void selectConsole(h)}
        onHost={(h) => void selectConsole(h)}
        onRun={run}
        onNavigate={onNavigate}
        push={push}
        setError={setError}
      />
    ) : route === "signin" ? (
      <>
        <SectionHeading
          eyebrow="02 · ACCOUNT"
          title="GarlicSaves & providers"
          description="Sign in, manage multiple linked GarlicSaves accounts, or configure your own jailbroken PS5 helper."
          icon={KeyRound}
        />
        <SigninAndAccounts state={state} busy={actionBusy} onRun={run} onRefresh={() => refresh()} onNavigate={onNavigate} />
      </>
    ) : route === "pair" ? (
      <PairScreen state={state} busy={actionBusy} onRun={run} onNavigate={onNavigate} />
    ) : route === "download" ? (
      <DownloadScreen state={state} busy={actionBusy} onRun={run} onRefresh={() => refresh()} onNavigate={onNavigate} />
    ) : route === "edit" ? (
      <>
        <SectionHeading
          eyebrow="05 · SAVE EDITOR"
          title="Edit your save"
          description="Modify balances, weapons, ammo, wardrobe, garage, progression, world state, and raw data directly in SaveBench."
          icon={Wrench}
          right={state?.hasSession || state?.localEdit ? <span className="cw-status-chip"><span />{state?.readyToUpload ? "Edits ready" : "Session open"}</span> : undefined}
        />
        <SaveEditor state={state} onRefresh={() => refresh()} onNavigate={onNavigate} />
      </>
    ) : (
      <>
        <SectionHeading
          eyebrow="06 · SEND BACK"
          title="Send save back to PS5"
          description="Prepare encrypted copies, check transfer keys, and complete the guided PS5 upload workflow."
          icon={Activity}
          right={state?.readyToUpload ? <span className="cw-status-chip cw-chip-warn"><span />{translate("Edits waiting")}</span> : undefined}
        />
        <SendWorkflow state={state} busy={actionBusy} onRun={run} onRefresh={() => refresh()} onNavigate={onNavigate} />
      </>
    );

  return (
    <section className="cw-root" data-workflow={route}>
      <Header route={route} onNavigate={onNavigate} state={state} />
      {serviceUnavailable ? (
        <div className="cw-alert cw-service-alert" role="status">
          <CircleHelp aria-hidden="true" />
          <div>
            <strong>Save Garage is not responding right now.</strong>
            <small>Showing the latest state while it retries the local API.</small>
          </div>
        </div>
      ) : null}
      <WorkflowAlert error={error} onClose={() => setError(null)} />
      <JobStatus job={state?.job} onCancel={() => void run("/api/cancel", {}, "Cancel requested.")} busy={actionBusy} />
      <JobResult job={state?.job} />
      <div className="cw-main">{content}</div>
      <footer className="cw-footer">
        <span>{t("SaveBench uses the local Save Garage API")}</span>
        <span>{t("Same-origin requests · Save data stays in its existing local workflow")}</span>
      </footer>
    </section>
  );
}
