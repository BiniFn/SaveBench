import { useState } from "react";
import {
  ArrowRight, Check, CircleAlert, Cpu, ExternalLink, KeyRound,
  LogOut, Plus, RefreshCw, ShieldAlert, ShieldCheck, Trash2, Users,
} from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { ConfirmDialog } from "@/components/ui/dialog";
import { Input, Select } from "@/components/ui/input";
import { Switch } from "@/components/ui/switch";
import { useToast } from "@/components/ui/toast";
import {
  apiJson,
  formatDate,
  friendlyError,
  type GarageState,
} from "@/lib/garage-api";
import { translate } from "@/lib/locale";

export function SigninAndAccounts({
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
  const [confirmSignOut, setConfirmSignOut] = useState(false);
  const [removeAccountId, setRemoveAccountId] = useState<string | null>(null);
  const [workerHostDraft, setWorkerHostDraft] = useState<string | null>(null);
  const [workerKeyPortDraft, setWorkerKeyPortDraft] = useState<string | null>(null);
  const [workerJobPortDraft, setWorkerJobPortDraft] = useState<string | null>(null);
  const [workerUseDraft, setWorkerUseDraft] = useState<"first" | "busy" | null>(null);
  const [workerBusy, setWorkerBusy] = useState(false);
  const [workerTest, setWorkerTest] = useState<{
    ok?: boolean; jobs?: boolean; keys?: boolean; jobsWhy?: string | null; keysWhy?: string | null;
  } | null>(null);
  const [queueMinutesDraft, setQueueMinutesDraft] = useState<string | null>(null);
  const [localError, setLocalError] = useState("");

  const workerHost = workerHostDraft ?? (state?.ownPs5?.host || "");
  const workerKeyPort = workerKeyPortDraft ?? String(state?.ownPs5?.keyPort || 9022);
  const workerJobPort = workerJobPortDraft ?? String(state?.ownPs5?.jobPort || 9023);
  const workerUse: "first" | "busy" = workerUseDraft ?? (state?.ownPs5?.use === "first" ? "first" : "busy");
  const queueMinutes =
    queueMinutesDraft ??
    (state?.queueWait?.minutes === null || state?.queueWait?.minutes === undefined
      ? ""
      : String(state.queueWait.minutes));

  const account = state?.garlic;
  const signin = account?.signin;
  const linked = account?.linkedAccounts;
  const canContinue = Boolean(account?.signedIn || state?.ownPs5?.alone);
  const webLink =
    typeof signin?.link === "string" && /^https?:\/\//i.test(signin.link) ? signin.link : "";
  const linkUrl =
    typeof linked?.link?.link === "string" && /^https?:\/\//i.test(linked.link.link)
      ? linked.link.link
      : "";
  const isWaiting =
    signin?.status === "waiting" ||
    signin?.status === "starting" ||
    signin?.status === "cooling";
  const isLinking =
    linked?.link?.status === "waiting" ||
    linked?.link?.status === "starting" ||
    linked?.link?.status === "cooling";

  const priorityLabel =
    account?.priority === true
      ? "Priority active"
      : account?.priority === false
        ? "Free queue"
        : "Not verified yet";

  const callLocal = async (fn: () => Promise<unknown>, okMsg: string) => {
    setWorkerBusy(true);
    setLocalError("");
    try {
      await fn();
      await onRefresh();
      push(okMsg, "success");
    } catch (error) {
      const msg = friendlyError(error);
      setLocalError(msg.text);
      push(msg.text, "error");
    } finally {
      setWorkerBusy(false);
    }
  };

  const saveWorker = async (on: boolean) => {
    await callLocal(
      () =>
        apiJson(
          "/api/worker/settings",
          on
            ? {
                body: {
                  on: true,
                  host: workerHost.trim(),
                  keyPort: Number(workerKeyPort) || 9022,
                  jobPort: Number(workerJobPort) || 9023,
                  use: workerUse,
                },
              }
            : { body: { on: false } },
        ),
      on ? "Own PS5 helper settings saved." : "Own PS5 helper turned off.",
    );
    setWorkerHostDraft(null);
    setWorkerKeyPortDraft(null);
    setWorkerJobPortDraft(null);
    setWorkerUseDraft(null);
  };

  const testWorker = async () => {
    setWorkerBusy(true);
    setLocalError("");
    setWorkerTest(null);
    try {
      const result = await apiJson<typeof workerTest>("/api/worker/test", {
        body: {
          host: workerHost.trim(),
          keyPort: Number(workerKeyPort) || 9022,
          jobPort: Number(workerJobPort) || 9023,
        },
      });
      setWorkerTest(result);
      push(result?.ok ? "Own PS5 helper answered." : "One or more helper ports did not respond.", result?.ok ? "success" : "warn");
    } catch (error) {
      const msg = friendlyError(error);
      setLocalError(msg.text);
    } finally {
      setWorkerBusy(false);
    }
  };

  const saveQueueWait = async (minutes: number | null) => {
    await callLocal(
      () => apiJson("/api/queue/settings", { body: { minutes } }),
      minutes === 0
        ? "Queue waiting turned off."
        : minutes === null
          ? "Queue waiting set to no limit."
          : `Queue waiting limit set to ${minutes} min.`,
    );
    setQueueMinutesDraft(null);
  };

  return (
    <div className="grid gap-5">
      {localError ? (
        <div className="cw-alert" role="alert">
          <CircleAlert aria-hidden="true" />
          <div>
            <strong>{localError}</strong>
          </div>
          <button type="button" onClick={() => setLocalError("")} aria-label="Dismiss message">
            ×
          </button>
        </div>
      ) : null}

      <div className="cw-two-column">
        <section className="cw-panel">
          <div className="cw-panel-heading">
            <div>
              <h2>{translate(canContinue ? "Primary account ready" : "Sign in to GarlicSaves")}</h2>
              <p>SaveBench authorizes this installation locally. Credentials never leave your computer’s private store.</p>
            </div>
            {canContinue ? (
              <Badge variant="good">{account?.priority === true ? "Priority" : account?.signedIn ? "Signed in" : "Own PS5"}</Badge>
            ) : null}
          </div>

          {account?.refused ? (
            <div className="cw-hint cw-hint-warn">
              GarlicSaves rejected the saved sign-in key. Sign in again to restore access.
            </div>
          ) : null}

          {canContinue ? (
            <div className="grid gap-3">
              <div className="cw-ready-card">
                <span className="cw-ready-icon">
                  <Check aria-hidden="true" />
                </span>
                <div className="min-w-0 flex-1">
                  <strong>
                    {account?.username ||
                      (state?.ownPs5?.alone ? "Own jailbroken PS5 configured" : "GarlicSaves connected")}
                  </strong>
                  <p>
                    {state?.ownPs5?.alone && !account?.signedIn
                      ? "Your own PS5 worker runs pairing, download, and upload without a GarlicSaves account."
                      : `${priorityLabel}${account?.prioritySource ? ` · source: ${account.prioritySource}` : ""}${account?.priorityAt ? ` · checked ${formatDate(account.priorityAt)}` : ""}`}
                  </p>
                </div>
              </div>
              {account?.accountCheck ? (
                <p className="rounded-lg border border-border bg-surface-2 px-3 py-2 text-xs text-muted-foreground">
                  {account.accountCheck}
                </p>
              ) : null}
              {account?.configNote ? (
                <p className="rounded-lg border border-warn/35 bg-warn/10 px-3 py-2 text-xs text-warn">
                  {account.configNote}
                </p>
              ) : null}
              <div className="flex flex-wrap gap-2">
                <Button variant="default" onClick={() => onNavigate(state?.console ? "pair" : "connect")}>
                  Continue to {state?.console ? "pairing" : "PS5 connection"}
                  <ArrowRight className="size-4" />
                </Button>
                {account?.signedIn && account?.here !== false ? (
                  <Button
                    variant="destructive"
                    disabled={busy || Boolean(account?.inUse)}
                    onClick={() => setConfirmSignOut(true)}
                  >
                    <LogOut className="size-4" />
                    Sign out
                  </Button>
                ) : null}
              </div>
            </div>
          ) : (
            <div className="grid gap-3">
              <div className="cw-signin-steps">
                <div><span>1</span><p>Request a short-lived device sign-in code from GarlicSaves.</p></div>
                <div><span>2</span><p>Approve the code in your browser on GarlicSaves.</p></div>
                <div><span>3</span><p>SaveBench detects approval automatically and updates your session.</p></div>
              </div>
              {signin?.code ? (
                <div className="cw-code-card">
                  <span>YOUR SIGN-IN CODE</span>
                  <strong>{signin.code}</strong>
                  {webLink ? (
                    <a className="cw-primary-button" href={webLink} target="_blank" rel="noopener noreferrer">
                      Open GarlicSaves
                      <ExternalLink aria-hidden="true" />
                    </a>
                  ) : null}
                  {signin.expiresIn != null ? (
                    <small>Code expires in about {Math.max(1, Math.ceil(signin.expiresIn / 60))} min.</small>
                  ) : null}
                </div>
              ) : null}
              {signin?.status === "cooling" ? (
                <div className="cw-hint">
                  GarlicSaves asked SaveBench to wait before requesting another code
                  {signin.waitLeft ? ` · ${Math.max(1, Math.ceil(signin.waitLeft))}s left` : ""}.
                </div>
              ) : null}
              {signin?.error ? (
                <div className="cw-hint cw-hint-warn">
                  Sign-in error: {signin.error.replaceAll("_", " ")}
                  {signin.detail ? ` · ${signin.detail}` : ""}
                  {signin.retryIn ? ` · retry in ${signin.retryIn}s` : ""}
                </div>
              ) : null}
              <div className="cw-actions">
                <Button
                  variant="default"
                  disabled={busy || isWaiting || Boolean(signin?.retryIn)}
                  onClick={() => void onRun("/api/signin", {}, "GarlicSaves sign-in started.")}
                >
                  <KeyRound className="size-4" />
                  {isWaiting
                    ? "Waiting for approval…"
                    : signin?.status === "error"
                      ? "Try sign in again"
                      : "Sign in to GarlicSaves"}
                </Button>
                {isWaiting ? (
                  <Button
                    variant="ghost"
                    disabled={busy}
                    onClick={() => void onRun("/api/signin/cancel", {}, "Sign-in cancelled.")}
                  >
                    Cancel sign-in
                  </Button>
                ) : null}
              </div>
            </div>
          )}

          <div className="cw-privacy">
            <ShieldCheck aria-hidden="true" />
            <span>The GarlicSaves key stays inside your local private data folder and OS credential store. It is never sent to this browser page.</span>
          </div>
        </section>

        <aside className="cw-side-stack">
          <section className="cw-panel">
            <div className="cw-panel-heading">
              <div>
                <h2>What sign-in enables</h2>
              </div>
            </div>
            <ul className="cw-check-list">
              <li><Check />Pair your PS5 and request transfer keys</li>
              <li><Check />Decrypt downloaded saves on demand</li>
              <li><Check />Encrypt and re-sign edited saves for PS5</li>
            </ul>
          </section>

          <section className="cw-panel">
            <div className="cw-panel-heading">
              <div>
                <h2>Queue & fallback controls</h2>
                <p>Configure how SaveBench handles busy queues and optional services.</p>
              </div>
            </div>
            <div className="grid gap-3 text-xs">
              <div className="flex items-center justify-between gap-3 rounded-lg border border-border bg-surface-2 px-3 py-2.5">
                <div>
                  <strong className="block text-foreground">Backup relay service</strong>
                  <span className="text-muted-foreground">
                    {state?.backupService?.available
                      ? "Allows the maintainer backup relay if GarlicSaves stalls."
                      : "Not bundled in this build (community/self-hosted)."}
                  </span>
                </div>
                <Switch
                  aria-label="Backup relay service"
                  disabled={!state?.backupService?.available || busy}
                  checked={Boolean(state?.backupService?.on)}
                  onCheckedChange={(checked) =>
                    void onRun("/api/backup/settings", { on: checked }, `Backup service ${checked ? "enabled" : "disabled"}.`)
                  }
                />
              </div>

              <div className="flex items-center justify-between gap-3 rounded-lg border border-border bg-surface-2 px-3 py-2.5">
                <div>
                  <strong className="block text-foreground">Volunteer pool — transfer keys</strong>
                  <span className="text-muted-foreground">Handshake only; no save files or account IDs sent.</span>
                </div>
                <Switch
                  aria-label="Volunteer pool transfer keys"
                  disabled={!state?.pool?.available || busy}
                  checked={Boolean(state?.pool?.keys)}
                  onCheckedChange={(checked) =>
                    void onRun("/api/pool/settings", { keys: checked }, `Pool transfer keys ${checked ? "enabled" : "disabled"}.`)
                  }
                />
              </div>

              <div className="flex items-center justify-between gap-3 rounded-lg border border-border bg-surface-2 px-3 py-2.5">
                <div>
                  <strong className="block text-foreground">Volunteer pool — save crypto</strong>
                  <span className="text-muted-foreground">Sends encrypted save + PSN ID to a volunteer box in memory only.</span>
                </div>
                <Switch
                  aria-label="Volunteer pool save crypto"
                  disabled={!state?.pool?.available || busy}
                  checked={Boolean(state?.pool?.crypt)}
                  onCheckedChange={(checked) =>
                    void onRun("/api/pool/settings", { crypt: checked }, `Pool save crypto ${checked ? "enabled" : "disabled"}.`)
                  }
                />
              </div>

              <div className="flex items-center justify-between gap-3 rounded-lg border border-border bg-surface-2 px-3 py-2.5">
                <div>
                  <strong className="block text-foreground">Save Garage queue line</strong>
                  <span className="text-muted-foreground">Wait in order instead of racing when busy.</span>
                </div>
                <div className="flex items-center gap-2">
                  {state?.saveLine?.on ? (
                    <Button size="sm" variant="ghost" onClick={() => void onRun("/api/line/skip", {}, "Skipped queue line.")}>
                      Skip
                    </Button>
                  ) : null}
                  <Switch
                    aria-label="Save Garage queue line"
                    disabled={!state?.saveLine?.available || busy}
                    checked={Boolean(state?.saveLine?.on)}
                    onCheckedChange={(checked) =>
                      void onRun("/api/line/settings", { on: checked }, `Queue line ${checked ? "enabled" : "disabled"}.`)
                    }
                  />
                </div>
              </div>

              {state?.reachOut?.available ? (
                <div className="flex items-center justify-between gap-3 rounded-lg border border-border bg-surface-2 px-3 py-2.5">
                  <div>
                    <strong className="block text-foreground">Reach out to PS5 (Windows)</strong>
                    <span className="text-muted-foreground">Announce directly to the PS5 during Data Transfer.</span>
                  </div>
                  <Switch
                    aria-label="Reach out to PS5"
                    disabled={busy}
                    checked={Boolean(state?.reachOut?.on)}
                    onCheckedChange={(checked) =>
                      void onRun("/api/reachout/settings", { on: checked }, `Reach out ${checked ? "enabled" : "disabled"}.`)
                    }
                  />
                </div>
              ) : null}

              {state?.freshRevision !== undefined ? (
                <div className="flex items-center justify-between gap-3 rounded-lg border border-border bg-surface-2 px-3 py-2.5">
                  <div>
                    <strong className="block text-foreground">Renew PS5 save details (experimental)</strong>
                    <span className="text-muted-foreground">
                      Gives edited saves a new revision and commit count for PS Plus cloud compatibility.
                      {state.freshRevision.forced ? " Forced by environment variable." : ""}
                    </span>
                  </div>
                  <Switch
                    aria-label="Renew PS5 save details"
                    disabled={busy || Boolean(state.freshRevision.forced)}
                    checked={Boolean(state.freshRevision.on)}
                    onCheckedChange={(checked) =>
                      void onRun(
                        "/api/freshrevision/settings",
                        { on: checked },
                        `Renew PS5 save details ${checked ? "enabled" : "turned off"}.`,
                      )
                    }
                  />
                </div>
              ) : null}

              <div className="grid gap-2 rounded-lg border border-border bg-surface-2 p-3">
                <strong className="text-foreground">Queue wait limit (minutes)</strong>
                <div className="flex gap-2">
                  <Input
                    type="number"
                    min={0}
                    max={1440}
                    placeholder="No limit"
                    value={queueMinutes}
                    onChange={(event) => setQueueMinutesDraft(event.target.value)}
                    className="h-8 text-xs"
                  />
                  <Button
                    size="sm"
                    variant="secondary"
                    disabled={workerBusy}
                    onClick={() => {
                      const trimmed = queueMinutes.trim();
                      if (!trimmed) void saveQueueWait(null);
                      else void saveQueueWait(Math.max(0, Math.min(1440, Math.round(Number(trimmed) || 0))));
                    }}
                  >
                    Save
                  </Button>
                  <Button size="sm" variant="ghost" disabled={workerBusy} onClick={() => { setQueueMinutesDraft(""); void saveQueueWait(null); }}>
                    No limit
                  </Button>
                </div>
                <span className="text-[11px] text-muted-foreground">0 disables queue waiting. Blank waits until GarlicSaves reopens.</span>
              </div>
            </div>
          </section>
        </aside>
      </div>

      {/* Multiple linked GarlicSaves accounts */}
      <section className="cw-panel" aria-label="Multiple linked GarlicSaves accounts">
        <div className="cw-panel-heading flex flex-wrap items-start justify-between gap-3">
          <div className="flex items-start gap-3">
            <span className="grid size-9 shrink-0 place-items-center rounded-lg border border-border bg-surface-2 text-foreground">
              <Users className="size-4" />
            </span>
            <div>
              <h2>Multiple GarlicSaves accounts</h2>
              <p>
                Link several GarlicSaves accounts in OS secure storage so SaveBench rotates automatically across pairing keys, downloads, decrypts, encrypts, and resigns when one account is rate limited or refused. Relinking the same username updates it in place.
              </p>
            </div>
          </div>
          {linked ? (
            <div className="flex items-center gap-2.5 text-xs">
              <span className="text-muted-foreground">{linked.enabled ? "Rotation enabled" : "Single account"}</span>
              <Switch
                aria-label="Enable multiple linked GarlicSaves accounts"
                checked={linked.enabled}
                disabled={busy || (!linked.enabled && !linked.available)}
                onCheckedChange={(checked) =>
                  void onRun(
                    "/api/garlic/accounts/settings",
                    { enabled: checked },
                    checked ? "Multiple linked accounts enabled." : "Multiple linked accounts disabled.",
                  )
                }
              />
            </div>
          ) : null}
        </div>

        {!linked ? (
          <p className="rounded-lg border border-border bg-surface-2 px-3.5 py-3 text-xs text-muted-foreground">
            Linked account controls are only exposed when accessing SaveBench directly from this computer (loopback).
          </p>
        ) : (
          <div className="grid gap-4">
            {!linked.available || linked.error ? (
              <div className="flex items-start gap-2.5 rounded-lg border border-warn/35 bg-warn/10 px-3.5 py-3 text-xs text-warn">
                <ShieldAlert className="mt-0.5 size-4 shrink-0" />
                <div>
                  <strong>Secure credential storage notice</strong>
                  <p className="mt-0.5 opacity-90">
                    {linked.error ||
                      "Platform secure storage (Keychain / Credential Manager / Secret Service) is unavailable here. Multi-account linking requires it (unavailable on Termux)."}
                  </p>
                </div>
              </div>
            ) : null}

            {linked.items.length > 0 ? (
              <div className="grid gap-2">
                {linked.items.map((item) => (
                  <div
                    key={item.id}
                    className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-border bg-surface-2 px-3.5 py-2.5"
                  >
                    <div className="flex min-w-0 items-center gap-2.5">
                      <span
                        className={`size-2 shrink-0 rounded-full ${
                          item.limited ? "bg-warn" : item.active ? "bg-good" : "bg-muted-foreground/60"
                        }`}
                      />
                      <div className="min-w-0">
                        <div className="flex flex-wrap items-center gap-2">
                          <strong className="truncate text-sm text-foreground">
                            {item.username || `Account ${item.id.slice(0, 6)}`}
                          </strong>
                          {item.active ? <Badge variant="good">Active</Badge> : null}
                          {item.priority === true ? <Badge variant="good">Priority</Badge> : null}
                          {item.refused ? <Badge variant="bad">Refused</Badge> : null}
                          {item.limited ? (
                            <Badge variant="warn">
                              Rate limited{item.retryIn ? ` · ${item.retryIn}s` : ""}
                            </Badge>
                          ) : null}
                        </div>
                        <small className="text-[11px] text-muted-foreground">ID prefix: {item.id.slice(0, 8)}…</small>
                      </div>
                    </div>
                    <div className="flex items-center gap-2">
                      {!item.active ? (
                        <Button
                          size="sm"
                          variant="secondary"
                          disabled={busy || !linked.enabled}
                          onClick={() =>
                            void onRun(
                              "/api/garlic/accounts/active",
                              { id: item.id },
                              `Switched active account to ${item.username || item.id.slice(0, 6)}.`,
                            )
                          }
                        >
                          Use now
                        </Button>
                      ) : null}
                      <Button
                        size="sm"
                        variant="ghost"
                        disabled={busy}
                        aria-label={`Remove ${item.username || item.id.slice(0, 6)}`}
                        onClick={() => setRemoveAccountId(item.id)}
                      >
                        <Trash2 className="size-4 text-danger" />
                      </Button>
                    </div>
                  </div>
                ))}
              </div>
            ) : (
              <p className="rounded-lg border border-dashed border-border px-3.5 py-4 text-center text-xs text-muted-foreground">
                {linked.enabled
                  ? "No linked accounts stored yet. Link an account below to begin automatic rotation."
                  : "Turn on rotation above to migrate your current sign-in and link additional GarlicSaves accounts."}
              </p>
            )}

            {linked.link?.code ? (
              <div className="cw-code-card">
                <span>NEW ACCOUNT SIGN-IN CODE</span>
                <strong>{linked.link.code}</strong>
                {linkUrl ? (
                  <a className="cw-primary-button" href={linkUrl} target="_blank" rel="noopener noreferrer">
                    Approve on GarlicSaves
                    <ExternalLink aria-hidden="true" />
                  </a>
                ) : null}
                {linked.link.expiresIn != null ? (
                  <small>Expires in about {Math.max(1, Math.ceil(linked.link.expiresIn / 60))} min.</small>
                ) : null}
              </div>
            ) : null}
            {linked.link?.status === "cooling" ? (
              <div className="cw-hint">
                GarlicSaves asked to wait before requesting another link code
                {linked.link.waitLeft ? ` · ${Math.max(1, Math.ceil(linked.link.waitLeft))}s left` : ""}.
              </div>
            ) : null}
            {linked.link?.error ? (
              <div className="cw-hint cw-hint-warn">
                Account linking error: {linked.link.error.replaceAll("_", " ")}
                {linked.link.detail ? ` · ${linked.link.detail}` : ""}
                {linked.link.retryIn ? ` · retry in ${linked.link.retryIn}s` : ""}
              </div>
            ) : null}

            <div className="flex flex-wrap items-center gap-2">
              <Button
                variant="default"
                size="sm"
                disabled={busy || !linked.enabled || !linked.available || isLinking || Boolean(linked.link?.retryIn)}
                onClick={() =>
                  void onRun("/api/garlic/accounts/link/start", {}, "Started linking another GarlicSaves account.")
                }
              >
                <Plus className="size-4" />
                {isLinking ? "Waiting for browser approval…" : "Link another account"}
              </Button>
              {isLinking ? (
                <Button
                  variant="ghost"
                  size="sm"
                  disabled={busy}
                  onClick={() => void onRun("/api/garlic/accounts/link/cancel", {}, "Account linking cancelled.")}
                >
                  Cancel linking
                </Button>
              ) : null}
            </div>
          </div>
        )}
      </section>

      {/* Own jailbroken PS5 worker */}
      <section className="cw-panel" aria-label="Own jailbroken PS5 helper">
        <div className="cw-panel-heading flex flex-wrap items-start justify-between gap-3">
          <div className="flex items-start gap-3">
            <span className="grid size-9 shrink-0 place-items-center rounded-lg border border-border bg-surface-2 text-foreground">
              <Cpu className="size-4" />
            </span>
            <div>
              <h2>Own jailbroken PS5 (GarlicTransfer helper)</h2>
              <p>Use your own jailbroken PS5 helper on your LAN for transfer keys and (when keys are present) save crypto.</p>
            </div>
          </div>
          <Badge variant={state?.ownPs5?.on ? "good" : "outline"}>
            {state?.ownPs5?.on ? "Enabled" : "Off"}
          </Badge>
        </div>

        <div className="grid gap-3 md:grid-cols-4">
          <label className="grid gap-1 text-xs md:col-span-2">
            <span className="text-muted-foreground">Helper PS5 address</span>
            <Input
              placeholder="192.168.1.50"
              value={workerHost}
              onChange={(event) => setWorkerHostDraft(event.target.value)}
            />
          </label>
          <label className="grid gap-1 text-xs">
            <span className="text-muted-foreground">Key port</span>
            <Input
              type="number"
              min={1}
              max={65535}
              value={workerKeyPort}
              onChange={(event) => setWorkerKeyPortDraft(event.target.value)}
            />
          </label>
          <label className="grid gap-1 text-xs">
            <span className="text-muted-foreground">Job port</span>
            <Input
              type="number"
              min={1}
              max={65535}
              value={workerJobPort}
              onChange={(event) => setWorkerJobPortDraft(event.target.value)}
            />
          </label>
        </div>

        <div className="flex flex-wrap items-center justify-between gap-3">
          <label className="flex items-center gap-2 text-xs">
            <span className="text-muted-foreground">Priority order</span>
            <Select
              value={workerUse}
              onChange={(event) => setWorkerUseDraft(event.target.value === "first" ? "first" : "busy")}
              className="h-8 text-xs"
            >
              <option value="busy">When GarlicSaves is busy</option>
              <option value="first">Ask my PS5 first</option>
            </Select>
          </label>
          <div className="flex flex-wrap gap-2">
            <Button
              variant="outline"
              size="sm"
              disabled={workerBusy || !workerHost.trim()}
              onClick={() => void testWorker()}
            >
              <RefreshCw className={`size-3.5 ${workerBusy ? "animate-spin" : ""}`} />
              Test connection
            </Button>
            <Button
              variant="default"
              size="sm"
              disabled={workerBusy || !workerHost.trim()}
              onClick={() => void saveWorker(true)}
            >
              Save & enable helper
            </Button>
            {state?.ownPs5?.on ? (
              <Button variant="ghost" size="sm" disabled={workerBusy} onClick={() => void saveWorker(false)}>
                Turn off
              </Button>
            ) : null}
          </div>
        </div>

        {workerTest || state?.ownPs5?.last ? (
          <div className="rounded-lg border border-border bg-surface-2 px-3 py-2 text-xs text-muted-foreground">
            {(() => {
              const info = workerTest || state?.ownPs5?.last;
              if (!info) return null;
              return `Keys port: ${info.keys ? "OK" : `unreachable${info.keysWhy ? ` (${info.keysWhy})` : ""}`} · Jobs port: ${info.jobs ? "OK" : `unreachable${info.jobsWhy ? ` (${info.jobsWhy})` : ""}`}`;
            })()}
          </div>
        ) : null}
      </section>

      <ConfirmDialog
        open={confirmSignOut}
        title="Sign out of GarlicSaves?"
        description="This removes the stored GarlicSaves sign-in from this computer only. Your saves and local backups stay intact."
        confirmLabel="Sign out"
        destructive
        busy={busy}
        onCancel={() => setConfirmSignOut(false)}
        onConfirm={() => {
          setConfirmSignOut(false);
          void onRun("/api/signout", {}, "Signed out of GarlicSaves.");
        }}
      />

      <ConfirmDialog
        open={Boolean(removeAccountId)}
        title="Remove linked account?"
        description="This deletes the account credential from platform secure storage and removes it from rotation."
        confirmLabel="Remove account"
        destructive
        busy={busy}
        onCancel={() => setRemoveAccountId(null)}
        onConfirm={() => {
          const id = removeAccountId;
          setRemoveAccountId(null);
          if (id) void onRun("/api/garlic/accounts/remove", { id }, "Linked account removed.");
        }}
      />
    </div>
  );
}
