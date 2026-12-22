import { useCallback, useEffect, useState, type ReactNode } from "react";
import {
  Activity, Archive, ArrowDownToLine, ArrowUpRight, Check, ChevronRight, CircleHelp,
  CloudDownload, Cpu, ExternalLink, FileArchive, Gauge, History, Info, LifeBuoy,
  RefreshCw, ShieldCheck,
} from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { ConfirmDialog, PromptDialog } from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Separator } from "@/components/ui/separator";
import { useLocale } from "@/lib/locale";
import { cn } from "@/lib/utils";
import ServiceStatistics from "./ServiceStatistics";
import WorkbenchPage from "./workbench/WorkbenchPage";
import "./workspace-pages.css";

export type WorkspaceRoute = "queue" | "stats" | "transfer" | "tools" | "providers" | "velocity" | "help" | "usage" | "credits" | "discord" | "backups";
type WorkspacePagesProps = { route: WorkspaceRoute; onNavigate: (route: string) => void };

type JsonObject = Record<string, unknown>;
type ProviderRecord = { connectionStatus?: string; available?: boolean | null; eligible?: boolean; avgLatencyMs?: number | null; successCount?: number; failureCount?: number; activeJobs?: number; queueDepth?: number | null; detail?: string | null };
type ProviderStatus = { providers?: Record<string, ProviderRecord>; activeProviderLabel?: string; effectiveMode?: string; modeLabel?: string; activeProvider?: string; localQueueCount?: number; recoveryPendingCount?: number; activityLog?: Array<{ at?: string; event?: string; operation?: string; provider?: string; level?: string }>; jobs?: Job[]; counts?: Record<string, number> };
type Job = { id: string; kind?: string; operation?: string; state?: string; status?: string; provider?: string; requestedProvider?: string; createdAt?: string; updatedAt?: string; progress?: { files?: number; total?: number }; error?: { code?: string; detail?: string } | string };
type AppInfo = { brand?: string; coreVersion?: string; savebenchVersion?: string; astraxoPort?: string; garlicTransferVersion?: string; attribution?: string; features?: Record<string, boolean> };
type Readiness = { ok?: boolean; ready?: boolean; checks?: Array<{ id?: string; status?: string; title?: string; detail?: string; fix?: string }> };
type TransferHistory = { available?: boolean; entries?: Array<{ id?: string; kind?: string; outcome?: string; started?: string; finished?: string; title?: string; message?: string; count?: number; bytes?: number }>; totals?: Record<string, number> };
type TransferLibrary = { files?: unknown[]; entries?: unknown[]; items?: unknown[]; count?: number; total?: number };
type BrowserBackup = { id: number; name: string; filename: string; size: number; added: number; blob: Blob };

let libraryDatabase: Promise<IDBDatabase> | null = null;
function openLocalLibrary() {
  if (!window.indexedDB) return Promise.reject(new Error("Browser storage is unavailable."));
  if (!libraryDatabase) {
    libraryDatabase = new Promise<IDBDatabase>((resolve, reject) => {
      const open = window.indexedDB.open("savebench-local-library", 1);
      open.onupgradeneeded = () => {
        if (!open.result.objectStoreNames.contains("files")) open.result.createObjectStore("files", { keyPath: "id", autoIncrement: true });
      };
      open.onsuccess = () => {
        open.result.onversionchange = () => { open.result.close(); libraryDatabase = null; };
        resolve(open.result);
      };
      open.onerror = () => reject(open.error || new Error("Could not open the library."));
      open.onblocked = () => reject(new Error("The backup library is busy in another SaveBench tab."));
    }).catch(reason => { libraryDatabase = null; throw reason; });
  }
  return libraryDatabase;
}

async function libraryTransaction<T>(mode: IDBTransactionMode, operation: (store: IDBObjectStore) => IDBRequest<T>): Promise<T> {
  const db = await openLocalLibrary();
  return new Promise<T>((resolve, reject) => {
    const transaction = db.transaction("files", mode);
    const request = operation(transaction.objectStore("files"));
    transaction.oncomplete = () => resolve(request.result);
    transaction.onerror = transaction.onabort = () => reject(transaction.error || request.error || new Error("Library operation failed."));
  });
}

async function libraryWrite(operation: (store: IDBObjectStore) => void) {
  const db = await openLocalLibrary();
  await new Promise<void>((resolve, reject) => {
    const transaction = db.transaction("files", "readwrite");
    try { operation(transaction.objectStore("files")); }
    catch (reason) { transaction.abort(); reject(reason); return; }
    transaction.oncomplete = () => resolve();
    transaction.onerror = transaction.onabort = () => reject(transaction.error || new Error("Library operation failed."));
  });
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(path, { cache: "no-store", credentials: "same-origin", ...init });
  let body: JsonObject = {};
  try { body = await response.json() as JsonObject; } catch { /* binary and empty responses are handled by the caller */ }
  if (!response.ok) throw new Error(String(body.detail || body.error || `Request failed (${response.status})`));
  return body as T;
}

function jsonPost(body: unknown): RequestInit {
  return { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) };
}

function useResource<T>(path: string) {
  const [data, setData] = useState<T | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const refresh = useCallback(async () => {
    setLoading(true);
    setError("");
    try { setData(await request<T>(path)); }
    catch (reason) { setError(reason instanceof Error ? reason.message : "Local service unavailable"); }
    finally { setLoading(false); }
  }, [path]);
  useEffect(() => {
    const timer = window.setTimeout(() => { void refresh(); }, 0);
    return () => window.clearTimeout(timer);
  }, [refresh]);
  return { data, loading, error, refresh, setData };
}

function Page({ eyebrow, title, description, icon: Icon, actions, children, className }: {
  eyebrow: string; title: string; description: string; icon: typeof Activity; actions?: ReactNode; children: ReactNode; className?: string;
}) {
  const { t } = useLocale();
  return <div className={cn("workspace-page", className)}>
    <header className="workspace-hero">
      <div className="workspace-hero-icon"><Icon aria-hidden="true" /></div>
      <div className="workspace-hero-copy"><span className="workspace-eyebrow">{t(eyebrow)}</span><h1>{t(title)}</h1><p>{t(description)}</p></div>
      {actions ? <div className="workspace-hero-actions">{actions}</div> : null}
    </header>
    {children}
  </div>;
}

function Metric({ label, value, note, icon: Icon }: { label: string; value: string | number; note: string; icon: typeof Activity }) {
  const { t } = useLocale();
  return <Card className="workspace-metric"><CardContent><div className="workspace-metric-top"><span className="workspace-metric-icon"><Icon aria-hidden="true" /></span><span>{t(label)}</span></div><strong>{value}</strong><small>{t(note)}</small></CardContent></Card>;
}

function ErrorNotice({ message, onRetry }: { message: string; onRetry?: () => void }) {
  const { t } = useLocale();
  return <div className="workspace-error" role="status"><span><Info aria-hidden="true" />{message}</span>{onRetry ? <Button size="sm" variant="ghost" onClick={onRetry}>{t("Retry")}</Button> : null}</div>;
}

function Empty({ title, detail, action }: { title: string; detail: string; action?: React.ReactNode }) {
  const { t } = useLocale();
  return <div className="workspace-empty"><span className="workspace-empty-icon"><Archive aria-hidden="true" /></span><strong>{t(title)}</strong><p>{t(detail)}</p>{action}</div>;
}

function formatWhen(value?: string) {
  if (!value) return "Time unavailable";
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? value : new Intl.DateTimeFormat(undefined, { dateStyle: "medium", timeStyle: "short" }).format(date);
}

function providerStatusLabel(value?: string) {
  const labels: Record<string, string> = { available: "Available", ok: "Available", unknown: "Not checked", unavailable: "Unavailable", busy: "Busy", queue_closed: "Queue closed", rate_limited: "Rate limited", cooldown: "Cooling down", auth_error: "Sign in needed", unconfigured: "Not configured", degraded: "Degraded" };
  return value ? labels[value] ?? value.replaceAll("_", " ") : "Unavailable";
}

function statusClass(value?: string) {
  if (["available", "ok"].includes(value || "")) return "good";
  if (["busy", "queue_closed", "rate_limited", "cooldown", "degraded"].includes(value || "")) return "warn";
  return "muted";
}

function QueuePage({ onNavigate }: { onNavigate: (route: string) => void }) {
  const { t } = useLocale();
  const jobs = useResource<{ jobs?: Job[] }>("/api/sb/providers/jobs");
  const status = useResource<ProviderStatus>("/api/sb/providers/status");
  const [working, setWorking] = useState("");
  const [notice, setNotice] = useState("");
  const run = async (id: string, action: () => Promise<unknown>) => {
    setWorking(id); setNotice("");
    try { await action(); await Promise.all([jobs.refresh(), status.refresh()]); setNotice("Queue state refreshed from the local service."); }
    catch (reason) { setNotice(reason instanceof Error ? reason.message : "The queue action could not be completed."); }
    finally { setWorking(""); }
  };
  const rows = jobs.data?.jobs || status.data?.jobs || [];
  const active = rows.filter(job => ["running", "accepted"].includes(job.state || job.status || "")).length;
  const queued = rows.filter(job => ["queued_local", "requested"].includes(job.state || job.status || "")).length;
  return <Page eyebrow="LOCAL SERVICE" title="Queue" description="Follow provider jobs and locally queued work without leaving the save workspace." icon={Activity} className="queue-page" actions={<Button variant="outline" onClick={() => { void Promise.all([jobs.refresh(), status.refresh()]); }}><RefreshCw />{t("Refresh")}</Button>}>
    <div className="workspace-metrics"><Metric label="Running" value={active} note="Accepted or active jobs" icon={Activity} /><Metric label="Queued locally" value={status.data?.localQueueCount ?? queued} note="Waiting for a compatible provider" icon={Archive} /><Metric label="Recovery" value={status.data?.recoveryPendingCount ?? 0} note="Jobs needing reconciliation" icon={History} /></div>
    {(jobs.error || status.error) ? <ErrorNotice message={jobs.error || status.error} onRetry={() => { void Promise.all([jobs.refresh(), status.refresh()]); }} /> : null}
    {notice ? <div className="workspace-feedback" role="status">{notice}</div> : null}
    <Card className="workspace-table-card"><CardHeader><div><CardTitle>{t("Recent jobs")}</CardTitle><CardDescription>{t("Only jobs reported by the local provider manager appear here.")}</CardDescription></div><Badge variant="outline">{rows.length} {t("listed")}</Badge></CardHeader><CardContent>
      {jobs.loading ? <div className="workspace-loading"><span />Reading job queue…</div> : rows.length ? <div className="workspace-job-list">{rows.map(job => {
        const state = job.state || job.status || "unknown";
        const busy = working === job.id;
        return <article className="workspace-job-row" key={job.id}>
          <span className={cn("workspace-job-dot", statusClass(state === "completed" ? "available" : state === "failed" ? "unavailable" : state === "running" ? "busy" : "unknown"))} />
          <div className="workspace-job-name"><strong>{(job.kind || job.operation || "Provider job").replaceAll("_", " ").replaceAll("-", " ")}</strong><small>{job.provider || job.requestedProvider || "Provider not reported"} · {formatWhen(job.updatedAt || job.createdAt)}</small></div>
          <Badge variant={state === "failed" ? "bad" : state === "running" ? "warn" : "outline"}>{state.replaceAll("_", " ")}</Badge>
          {state === "running" || state === "accepted" ? <Button size="sm" variant="ghost" disabled={busy} onClick={() => void run(job.id, () => request(`/api/sb/providers/jobs/${encodeURIComponent(job.id)}/cancel`, jsonPost({})))}>{busy ? t("Working…") : t("Cancel")}</Button> : null}
          {state === "recoveryPending" ? <Button size="sm" variant="secondary" disabled={busy} onClick={() => void run(job.id, () => request(`/api/sb/providers/jobs/${encodeURIComponent(job.id)}/reconcile`, jsonPost({})))}>{busy ? t("Checking…") : t("Reconcile")}</Button> : null}
          {state === "queued_local" ? <Button size="sm" variant="ghost" disabled={busy} onClick={() => void run(job.id, () => request(`/api/sb/providers/queue/${encodeURIComponent(job.id)}`, { method: "DELETE" }))}>{busy ? t("Working…") : t("Remove")}</Button> : null}
        </article>;
      })}</div> : <Empty title="The queue is clear" detail="No provider jobs are currently reported. New save operations will appear here while they run." action={<Button variant="outline" onClick={() => onNavigate("download")}>Start a save workflow <ChevronRight /></Button>} />}
    </CardContent></Card>
    <div className="workspace-callout"><div><strong>{t("Queue dispatch")}</strong><p>{t("Retry local queue dispatch after a provider becomes available.")}</p></div><Button variant="secondary" disabled={Boolean(working)} onClick={() => void run("dispatch", () => request("/api/sb/providers/queue/process", jsonPost({})))}>{t("Process local queue")}</Button></div>
  </Page>;
}

function StatsPage() {
  const { t } = useLocale();
  const resource = useResource<ProviderStatus>("/api/sb/providers/status");
  const counts = resource.data?.counts || {};
  const items = [
    { name: "GarlicSaves", ok: Number(counts.garlicSuccess || 0), fail: Number(counts.garlicFailures || 0) },
    { name: "Velocity", ok: Number(counts.velocitySuccess || 0), fail: Number(counts.velocityFailures || 0) },
  ];
  return <Page eyebrow="SERVICE TELEMETRY" title="Stats" description="Counters and recent service activity returned by this SaveBench instance." icon={Gauge} className="stats-page" actions={<Button variant="outline" onClick={() => void resource.refresh()}><RefreshCw />{t("Update")}</Button>}>
    <ServiceStatistics />
    {resource.error ? <ErrorNotice message={resource.error} onRetry={() => void resource.refresh()} /> : null}
    <div className="workspace-metrics"><Metric label="Successful jobs" value={Number(counts.garlicSuccess || 0) + Number(counts.velocitySuccess || 0)} note="Provider reported" icon={Check} /><Metric label="Failed jobs" value={Number(counts.garlicFailures || 0) + Number(counts.velocityFailures || 0)} note="Provider reported" icon={Info} /><Metric label="Failovers" value={Number(counts.failovers || 0)} note="Recorded locally" icon={ArrowUpRight} /></div>
    <div className="workspace-two-col"><Card><CardHeader><CardTitle>{t("Provider totals")}</CardTitle><CardDescription>{resource.loading ? t("Loading local counters…") : items.some(item => item.ok + item.fail) ? t("Counts reported by the provider manager.") : t("No provider job counters have been recorded yet.")}</CardDescription></CardHeader><CardContent className="workspace-provider-stats">{items.map(item => { const providerTotal = item.ok + item.fail; return <div className="workspace-provider-stat" key={item.name}><div className="workspace-provider-stat-head"><strong>{item.name}</strong><span>{item.ok} {t("success")} · {item.fail} {t("failed")}</span></div><div className="workspace-bar"><i style={{ width: `${providerTotal ? (item.ok / providerTotal) * 100 : 0}%` }} /></div></div>; })}</CardContent></Card>
      <Card><CardHeader><CardTitle>{t("Recent activity")}</CardTitle><CardDescription>{t("Redacted provider events from the local service.")}</CardDescription></CardHeader><CardContent>{resource.data?.activityLog?.length ? <div className="workspace-activity-list">{resource.data.activityLog.slice(0, 6).map((event, index) => <div className="workspace-activity-row" key={`${event.at || "event"}-${index}`}><span className={cn("workspace-job-dot", statusClass(event.level === "error" ? "unavailable" : event.level === "warn" ? "busy" : "available"))} /><div><strong>{(event.event || "Provider event").replaceAll("_", " ")}</strong><small>{event.provider || "Service"} · {formatWhen(event.at)}</small></div></div>)}</div> : <Empty title="No recent events" detail="Activity appears here when providers process work or change state." />}</CardContent></Card></div>
  </Page>;
}

type SettingsPayload = { settings?: { mode?: string; primary?: string; velocityTransferKeys?: boolean; velocityCryptEnabled?: boolean; queueWhenUnavailable?: boolean; respectPriorityGuard?: boolean } };
function ProvidersPage() {
  const { t } = useLocale();
  const settings = useResource<SettingsPayload>("/api/sb/providers/settings");
  const status = useResource<ProviderStatus>("/api/sb/providers/status");
  const [saving, setSaving] = useState(false);
  const [message, setMessage] = useState("");
  const update = async (change: Partial<NonNullable<SettingsPayload["settings"]>>) => {
    if (!settings.data?.settings) return;
    setSaving(true); setMessage("");
    try {
      const payload = { ...settings.data.settings, ...change };
      const result = await request<{ settings: SettingsPayload["settings"]; status?: ProviderStatus }>("/api/sb/providers/settings", jsonPost(payload));
      settings.setData({ settings: result.settings });
      if (result.status) status.setData(result.status);
      setMessage("Provider preferences saved.");
    } catch (reason) { setMessage(reason instanceof Error ? reason.message : "Could not save provider preferences."); }
    finally { setSaving(false); }
  };
  const probe = async () => {
    setSaving(true); setMessage("");
    try { const result = await request<{ status?: ProviderStatus }>("/api/sb/providers/probe", jsonPost({})); if (result.status) status.setData(result.status); else await status.refresh(); setMessage("Provider check complete."); }
    catch (reason) { setMessage(reason instanceof Error ? reason.message : "Provider check failed."); }
    finally { setSaving(false); }
  };
  const clear = async () => {
    setSaving(true); setMessage("");
    try { const result = await request<{ status?: ProviderStatus }>("/api/sb/providers/cooldowns/clear", jsonPost({})); if (result.status) status.setData(result.status); else await status.refresh(); setMessage("Transient provider cooldowns cleared."); }
    catch (reason) { setMessage(reason instanceof Error ? reason.message : "Could not clear cooldowns."); }
    finally { setSaving(false); }
  };
  const prefs = settings.data?.settings;
  return <Page eyebrow="SERVICE CONTROL" title="Providers" description="Choose how existing SaveBench providers handle transfer keys and save crypt jobs." icon={Cpu} className="providers-page" actions={<Button variant="outline" disabled={saving} onClick={() => void probe()}><RefreshCw />{t("Probe providers")}</Button>}>
    {(settings.error || status.error) ? <ErrorNotice message={settings.error || status.error} onRetry={() => { void Promise.all([settings.refresh(), status.refresh()]); }} /> : null}
    {message ? <div className="workspace-feedback" role="status">{message}</div> : null}
    <div className="workspace-two-col providers-layout"><Card><CardHeader><CardTitle>{t("Routing policy")}</CardTitle><CardDescription>{t("GarlicSaves stays primary in Automatic mode; Velocity handles the configured fallback.")}</CardDescription></CardHeader><CardContent className="workspace-settings-form">
      <label className="workspace-select-row"><span><strong>{t("Mode")}</strong><small>{t("Choose which providers may receive work.")}</small></span><select disabled={!prefs || saving} value={prefs?.mode || "auto"} onChange={event => void update({ mode: event.target.value })}><option value="auto">{t("Automatic")}</option><option value="garlic_only">{t("GarlicSaves only")}</option><option value="velocity_only">{t("Velocity only")}</option></select></label>
      <label className="workspace-select-row"><span><strong>Primary provider</strong><small>Used first when Automatic mode starts a job.</small></span><select disabled={!prefs || saving || prefs?.mode !== "auto"} value={prefs?.primary || "garlic"} onChange={event => void update({ primary: event.target.value })}><option value="garlic">GarlicSaves</option><option value="velocity">Velocity</option></select></label>
      <label className="workspace-toggle-row"><span><strong>Velocity save crypt fallback</strong><small>Allow Velocity after GarlicSaves is busy or unavailable.</small></span><input type="checkbox" disabled={!prefs || saving} checked={prefs?.velocityCryptEnabled ?? true} onChange={event => void update({ velocityCryptEnabled: event.target.checked })} /></label>
      <label className="workspace-toggle-row"><span><strong>Velocity transfer keys</strong><small>Use Velocity for pairing, download, and upload handshakes. Save files stay out of this flow.</small></span><input type="checkbox" disabled={!prefs || saving} checked={prefs?.velocityTransferKeys ?? true} onChange={event => void update({ velocityTransferKeys: event.target.checked })} /></label>
      <label className="workspace-toggle-row"><span><strong>Queue while unavailable</strong><small>Keep compatible work locally when providers cannot accept it.</small></span><input type="checkbox" disabled={!prefs || saving} checked={prefs?.queueWhenUnavailable ?? true} onChange={event => void update({ queueWhenUnavailable: event.target.checked })} /></label>
      <label className="workspace-toggle-row"><span><strong>Respect Priority accounts</strong><small>Confirmed GarlicSaves Priority accounts remain on GarlicSaves.</small></span><input type="checkbox" disabled={!prefs || saving} checked={prefs?.respectPriorityGuard ?? true} onChange={event => void update({ respectPriorityGuard: event.target.checked })} /></label>
    </CardContent></Card><Card><CardHeader><CardTitle>{t("Provider health")}</CardTitle><CardDescription>{t("Live state from the provider manager.")}</CardDescription></CardHeader><CardContent className="workspace-provider-list">{Object.entries(status.data?.providers || {}).length ? Object.entries(status.data?.providers || {}).map(([name, provider]) => <div className="workspace-provider-row" key={name}><span className={cn("workspace-status-dot", statusClass(provider.connectionStatus))} /><div><strong>{name === "garlic" ? "GarlicSaves" : name === "velocity" ? "Velocity" : name}</strong><small>{provider.avgLatencyMs != null ? `${Math.round(provider.avgLatencyMs)} ms ${t("average latency")}` : t("No latency reported")}</small></div><Badge variant={statusClass(provider.connectionStatus) === "good" ? "good" : statusClass(provider.connectionStatus) === "warn" ? "warn" : "outline"}>{t(providerStatusLabel(provider.connectionStatus))}</Badge></div>) : <Empty title="Provider status unavailable" detail={status.loading ? "Reading local provider state…" : "Refresh to try again."} />}
      <Separator /><div className="workspace-provider-foot"><span>{t("Effective mode")} <strong>{t(status.data?.modeLabel || status.data?.effectiveMode || "Unavailable")}</strong></span><Button variant="ghost" size="sm" disabled={saving} onClick={() => void clear()}>{t("Clear transient cooldowns")}</Button></div></CardContent></Card></div>
  </Page>;
}

function VelocityPage({ onNavigate }: { onNavigate: (route: string) => void }) {
  const { t } = useLocale();
  const status = useResource<JsonObject>("/api/sb/velocity/status");
  const pairing = useResource<JsonObject>("/api/sb/velocity/pairing");
  const consoles = useResource<{ consoles?: unknown[] }>("/api/sb/velocity/consoles");
  const engine = useResource<JsonObject>("/api/sb/velocity/engine");
  const stateLabel = String(status.data?.status || status.data?.state || status.data?.connectionStatus || "Not checked");
  const pairObj = pairing.data?.pairing && typeof pairing.data.pairing === "object" ? pairing.data.pairing as JsonObject : pairing.data || {};
  return <Page eyebrow="VELOCITY SERVICE" title="Velocity" description="Console discovery and save processing status, reported directly by the local Velocity integration." icon={Cpu} className="velocity-page" actions={<Button variant="outline" onClick={() => { void Promise.all([status.refresh(), pairing.refresh(), consoles.refresh(), engine.refresh()]); }}><RefreshCw />{t("Refresh status")}</Button>}>
    {(status.error || pairing.error || consoles.error || engine.error) ? <ErrorNotice message={status.error || pairing.error || consoles.error || engine.error} onRetry={() => { void Promise.all([status.refresh(), pairing.refresh(), consoles.refresh(), engine.refresh()]); }} /> : null}
    <div className="velocity-overview"><div className="velocity-big-status"><span className={cn("workspace-status-dot", statusClass(stateLabel.toLowerCase()))} /><div><span className="workspace-eyebrow">{t("ENGINE STATUS")}</span><strong>{t(providerStatusLabel(stateLabel.toLowerCase()))}</strong><small>{t("Velocity provides transfer-key support and a save-crypt fallback.")}</small></div></div><div className="velocity-side-metrics"><div><span>{t("Known console records")}</span><strong>{consoles.data?.consoles?.length ?? "—"}</strong><small>{t("Names and addresses are not shown here.")}</small></div><div><span>{t("Pairing session")}</span><strong>{t(String(pairObj.status || pairObj.state || (pairObj.active ? "Active" : "Not active")))}</strong><small>{t("State from the pairing controller")}</small></div></div></div>
    <div className="workspace-two-col"><Card><CardHeader><CardTitle>{t("Integration roles")}</CardTitle><CardDescription>{t("Provider separation remains enforced by the existing backend.")}</CardDescription></CardHeader><CardContent className="velocity-role-list"><div><span className="velocity-role-icon"><ShieldCheck /></span><div><strong>{t("PS5 transfer keys")}</strong><p>{t("Pairing, download, and upload handshakes use Velocity without sending save contents.")}</p></div><Badge variant="outline">{t("Handshake only")}</Badge></div><div><span className="velocity-role-icon"><Archive /></span><div><strong>{t("Save decrypt / encrypt / resign")}</strong><p>{t("Velocity can act as the configured fallback when GarlicSaves is busy or unavailable.")}</p></div><Badge variant="outline">{t("Fallback path")}</Badge></div></CardContent></Card><Card><CardHeader><CardTitle>{t("Engine details")}</CardTitle><CardDescription>{t("Local integration status only; no console identifiers are displayed.")}</CardDescription></CardHeader><CardContent className="velocity-detail-list">{engine.data ? Object.entries(engine.data).filter(([key]) => !/host|address|account|token|key|console|psn/i.test(key)).slice(0, 6).map(([key, value]) => <div key={key}><span>{t(key.replaceAll("_", " "))}</span><strong>{typeof value === "object" ? t("Reported") : t(String(value ?? "Unavailable"))}</strong></div>) : <p>{engine.loading ? t("Reading engine status…") : t("Engine status has not been returned.")}</p>}<Button variant="secondary" onClick={() => onNavigate("providers")}>{t("Provider routing")} <ChevronRight /></Button></CardContent></Card></div>
  </Page>;
}

function TransferPage() {
  const { t } = useLocale();
  const ready = useResource<Readiness>("/api/sb/transfer/readiness");
  const history = useResource<TransferHistory>("/api/sb/transfer/history");
  const library = useResource<TransferLibrary>("/api/sb/transfer/library?platform=all&size=all&sort=newest");
  const [file, setFile] = useState<File | null>(null);
  const [preflight, setPreflight] = useState<JsonObject | null>(null);
  const [busy, setBusy] = useState("");
  const [message, setMessage] = useState("");
  const [titleQuery, setTitleQuery] = useState("");
  const [titleResult, setTitleResult] = useState<unknown>(null);
  const [errorQuery, setErrorQuery] = useState("");
  const [errorResult, setErrorResult] = useState<unknown>(null);
  const [lanResult, setLanResult] = useState<unknown>(null);
  const fileCount = library.data?.count ?? library.data?.total ?? library.data?.files?.length ?? library.data?.entries?.length ?? library.data?.items?.length ?? 0;
  const runTransferLookup = async (name: string, url: string, init?: RequestInit, onData?: (d: unknown) => void) => {
    setBusy(name); setMessage("");
    try {
      const result = await request<JsonObject>(url, init);
      onData?.(result);
      setMessage(`${name} complete.`);
    } catch (reason) {
      setMessage(reason instanceof Error ? reason.message : `${name} failed.`);
    } finally { setBusy(""); }
  };
  const runPreflight = async () => {
    if (!file) return;
    setBusy("preflight"); setMessage(""); setPreflight(null);
    try {
      const url = `/api/sb/transfer/preflight?filename=${encodeURIComponent(file.name)}`;
      const response = await fetch(url, { method: "POST", headers: { "Content-Type": "application/octet-stream" }, body: file, cache: "no-store", credentials: "same-origin" });
      const result = await response.json() as JsonObject;
      if (!response.ok) throw new Error(String(result.error || result.detail || `Request failed (${response.status})`));
      setPreflight(result); setMessage(t("ZIP preflight completed locally. The file was not sent to an external service."));
    } catch (reason) { setMessage(reason instanceof Error ? reason.message : "ZIP preflight failed."); }
    finally { setBusy(""); }
  };
  const launch = async () => {
    setBusy("launch"); setMessage("");
    try {
      const result = await request<JsonObject>("/api/garlictransfer/launch", jsonPost({}));
      setMessage(String(result.message || t("GarlicTransfer launch request sent.")));
    } catch (reason) { setMessage(reason instanceof Error ? reason.message : "The desktop companion could not be launched here."); }
    finally { setBusy(""); }
  };
  const historyEntries = history.data?.entries || [];
  return <Page eyebrow="LOCAL TRANSFER" title="Transfer Hub" description="Prepare a local ZIP, check prerequisites, and review the GarlicTransfer handoff." icon={Archive} className="transfer-page" actions={<Button variant="outline" onClick={() => { void Promise.all([ready.refresh(), history.refresh(), library.refresh()]); }}><RefreshCw />{t("Refresh hub")}</Button>}>
    {(ready.error || history.error || library.error) ? <ErrorNotice message={ready.error || history.error || library.error} onRetry={() => { void Promise.all([ready.refresh(), history.refresh(), library.refresh()]); }} /> : null}
    {message ? <div className="workspace-feedback" role="status">{message}</div> : null}
    <div className="workspace-metrics"><Metric label="Readiness checks" value={ready.data?.checks?.length ?? "—"} note={ready.data?.ready === true || ready.data?.ok === true ? "All reported prerequisites pass" : "Review the checks below"} icon={Check} /><Metric label="Local library" value={fileCount} note="Items reported by the local transfer index" icon={FileArchive} /><Metric label="Recent transfers" value={history.data?.totals?.total ?? historyEntries.length} note="Entries reported by GarlicTransfer" icon={History} /></div>
    <div className="workspace-two-col transfer-layout"><Card><CardHeader><CardTitle>Readiness</CardTitle><CardDescription>Local desktop, companion, storage, and port checks.</CardDescription></CardHeader><CardContent>{ready.data?.checks?.length ? <div className="readiness-list">{ready.data.checks.map((check, index) => <div className="readiness-row" key={check.id || `${check.title}-${index}`}><span className={cn("workspace-status-dot", check.status === "ok" ? "good" : check.status === "fail" ? "bad" : "warn")} /><div><strong>{check.title || "Readiness check"}</strong><small>{check.detail || "No detail reported."}{check.fix ? ` ${check.fix}` : ""}</small></div><Badge variant={check.status === "ok" ? "good" : check.status === "fail" ? "bad" : "warn"}>{check.status || "unknown"}</Badge></div>)}</div> : <Empty title={ready.loading ? "Checking local transfer setup" : "Readiness is unavailable"} detail="Refresh to request a new readiness result from this server." />}</CardContent></Card>
      <Card><CardHeader><CardTitle>{t("ZIP preflight")}</CardTitle><CardDescription>{t("Inspect a local archive before handing it to the desktop companion.")}</CardDescription></CardHeader><CardContent className="preflight-form"><label className="workspace-file-input"><FileArchive aria-hidden="true" /><span>{file ? file.name : t("Choose a save ZIP")}</span><input type="file" accept=".zip,application/zip" onChange={event => setFile(event.target.files?.[0] || null)} /></label><Button variant="default" disabled={!file || Boolean(busy)} onClick={() => void runPreflight()}>{busy === "preflight" ? t("Checking ZIP…") : t("Run local preflight")}</Button>{preflight ? <div className="preflight-result"><strong>{preflight.ok === true ? t("Archive passed checks") : t("Review the preflight results")}</strong><span>{String(preflight.platform || t("Unknown platform"))} · {String(preflight.titleId || t("Title not detected"))} · {String(preflight.fileCount || 0)} {t("files")}</span>{Array.isArray(preflight.warnings) && preflight.warnings.length ? <small>{t("Warnings")}: {preflight.warnings.length}</small> : null}{Array.isArray(preflight.errors) && preflight.errors.length ? <small>{t("Errors")}: {preflight.errors.length}</small> : null}</div> : null}<p className="workspace-note">{t("The ZIP is processed by the local SaveBench service. It is not uploaded to a new service. Account metadata and internal file paths are not displayed here.")}</p></CardContent></Card></div>
    <div className="workspace-two-col transfer-bottom"><Card><CardHeader><CardTitle>Transfer history</CardTitle><CardDescription>Recent outcomes with retry guidance.</CardDescription></CardHeader><CardContent>{historyEntries.length ? <div className="workspace-activity-list">{historyEntries.slice(0, 6).map((entry, index) => <div className="workspace-activity-row" key={entry.id || `${entry.started}-${index}`}><span className={cn("workspace-job-dot", entry.outcome === "error" ? "muted" : entry.outcome === "done" ? "good" : "warn")} /><div><strong>{entry.kind || "Transfer"} · {entry.outcome || "reported"}</strong><small>{formatWhen(entry.finished || entry.started)}{entry.count != null ? ` · ${entry.count} item${entry.count === 1 ? "" : "s"}` : ""}</small></div></div>)}</div> : <Empty title={history.loading ? "Reading history" : "No transfer history"} detail="Completed and failed companion transfers will appear here when history is available." />}</CardContent></Card><Card><CardHeader><CardTitle>Desktop companion</CardTitle><CardDescription>GarlicTransfer performs PS4/PS5 Data Transfer work on supported desktop systems.</CardDescription></CardHeader><CardContent className="companion-card"><div><CloudDownload aria-hidden="true" /><span><strong>GarlicTransfer</strong><small>Keep SaveBench running while the companion uses its local handoff.</small></span></div><div className="flex flex-wrap gap-2"><Button variant="secondary" disabled={Boolean(busy)} onClick={() => void launch()}>{busy === "launch" ? "Starting…" : "Open GarlicTransfer"}<ExternalLink /></Button><Button variant="outline" disabled={Boolean(busy)} onClick={() => void runTransferLookup("LAN discovery", "/api/sb/transfer/discover", jsonPost({}), setLanResult)}>Scan LAN</Button><Button variant="ghost" disabled={Boolean(busy)} onClick={() => void runTransferLookup("Redacted diagnostics", "/api/sb/transfer/diagnostics/export", jsonPost({}), (d) => { const blob = new Blob([JSON.stringify(d, null, 2)], { type: "application/json" }); const url = URL.createObjectURL(blob); const a = document.createElement("a"); a.href = url; a.download = "savebench-diagnostics-redacted.json"; a.click(); window.setTimeout(() => URL.revokeObjectURL(url), 4000); })}>Export diagnostics</Button></div>{lanResult ? <pre className="max-h-32 overflow-auto rounded border border-border bg-surface-2 p-2 text-[11px] text-muted-foreground">{JSON.stringify(lanResult, null, 2)}</pre> : null}<p className="workspace-note">Termux and other phone environments use SaveBench’s local ZIP import/export workflow instead of the Electron companion.</p></CardContent></Card></div>
    <div className="workspace-two-col">
      <Card><CardHeader><CardTitle>PS4 / PS5 Title lookup</CardTitle><CardDescription>Search the offline SaveBench title database by ID or name.</CardDescription></CardHeader><CardContent className="grid gap-3"><div className="flex gap-2"><Input placeholder="e.g. PPSA01547 or GTA" value={titleQuery} onChange={e => setTitleQuery(e.target.value)} /><Button variant="secondary" disabled={Boolean(busy) || !titleQuery.trim()} onClick={() => void runTransferLookup("Title lookup", `/api/sb/transfer/titles?q=${encodeURIComponent(titleQuery.trim())}`, undefined, setTitleResult)}>Search</Button></div>{titleResult ? <pre className="max-h-48 overflow-auto rounded border border-border bg-surface-2 p-2 text-[11px] text-muted-foreground">{JSON.stringify(titleResult, null, 2)}</pre> : null}</CardContent></Card>
      <Card><CardHeader><CardTitle>PS5 Error code explainer</CardTitle><CardDescription>Look up offline explanations for PS5 Data Transfer error codes.</CardDescription></CardHeader><CardContent className="grid gap-3"><div className="flex gap-2"><Input placeholder="e.g. NW-102216-2 or CE-" value={errorQuery} onChange={e => setErrorQuery(e.target.value)} /><Button variant="secondary" disabled={Boolean(busy) || !errorQuery.trim()} onClick={() => void runTransferLookup("Error lookup", `/api/sb/transfer/errors?q=${encodeURIComponent(errorQuery.trim())}`, undefined, setErrorResult)}>Explain</Button></div>{errorResult ? <pre className="max-h-48 overflow-auto rounded border border-border bg-surface-2 p-2 text-[11px] text-muted-foreground">{JSON.stringify(errorResult, null, 2)}</pre> : null}</CardContent></Card>
    </div>
  </Page>;
}

function UsagePage() {
  const { t } = useLocale();
  const state = useResource<JsonObject>("/api/state");
  const providers = useResource<ProviderStatus>("/api/sb/providers/status");
  const jobCount = (providers.data?.jobs || []).length;
  return <Page eyebrow="LOCAL FIRST" title="Usage" description="How SaveBench handles this session, data, and provider work." icon={ShieldCheck} className="usage-page" actions={<Button variant="outline" onClick={() => { void Promise.all([state.refresh(), providers.refresh()]); }}><RefreshCw />Refresh</Button>}>
    {(state.error || providers.error) ? <ErrorNotice message={state.error || providers.error} onRetry={() => { void Promise.all([state.refresh(), providers.refresh()]); }} /> : null}
    <div className="usage-intro"><span className="usage-shield"><ShieldCheck /></span><div><h2>{t("Save data stays in the existing local workflow")}</h2><p>{t("SaveBench uses the local Python service and the provider rules already configured for the job. The page does not send save contents to a new service.")}</p></div></div>
    <div className="usage-grid"><Card><CardHeader><CardTitle>{t("Current runtime")}</CardTitle><CardDescription>{t("Reported by this local session")}</CardDescription></CardHeader><CardContent className="usage-list"><div><span>{t("Service")}</span><strong>{state.data ? t("Available") : state.loading ? t("Checking…") : t("Unavailable")}</strong></div><div><span>{t("SaveBench version")}</span><strong>{String(state.data?.savebenchVersion || t("Unavailable"))}</strong></div><div><span>{t("Core version")}</span><strong>{String(state.data?.version || t("Unavailable"))}</strong></div><div><span>{t("Tracked provider jobs")}</span><strong>{providers.data?.jobs?.length ?? (providers.loading ? t("Checking…") : jobCount)}</strong></div></CardContent></Card><Card><CardHeader><CardTitle>{t("Provider behavior")}</CardTitle><CardDescription>{t("Routing and status are controlled locally.")}</CardDescription></CardHeader><CardContent><ul className="usage-bullets"><li>{t("Automatic mode keeps GarlicSaves primary and can use Velocity as a busy/unavailable fallback.")}</li><li>{t("PS5 transfer keys are handled separately from save files.")}</li><li>{t("Provider retries, queue state, and failover are visible from the Providers and Queue tabs.")}</li></ul><Button variant="secondary" onClick={() => window.location.hash = "#providers"}>{t("Review providers")} <ChevronRight /></Button></CardContent></Card></div>
    <div className="workspace-note-panel"><Info /><p>Some integrations depend on desktop capabilities. On Android, the Electron GarlicTransfer companion and secure linked-account storage are unavailable; use local ZIP import/export and the documented Velocity fallback.</p></div>
  </Page>;
}

function HelpPage({ onNavigate }: { onNavigate: (route: string) => void }) {
  const { t } = useLocale();
  const info = useResource<AppInfo>("/api/sb/info");
  return <Page eyebrow="GUIDANCE" title="Help & guidance" description="Get the right next step for a local save workflow." icon={CircleHelp} className="help-page" actions={<Button variant="outline" onClick={() => void info.refresh()}><RefreshCw />{t("Refresh status")}</Button>}>
    {info.error ? <ErrorNotice message={info.error} onRetry={() => void info.refresh()} /> : null}
    <div className="help-path-grid"><button type="button" onClick={() => onNavigate("connect")}><span><Cpu /></span><strong>{t("Connect a PS5")}</strong><small>{t("Find the console or enter its address, then pair it.")}</small><ChevronRight /></button><button type="button" onClick={() => onNavigate("download")}><span><ArrowDownToLine /></span><strong>{t("Download a save")}</strong><small>{t("Open an existing PS5 save session.")}</small><ChevronRight /></button><button type="button" onClick={() => onNavigate("transfer")}><span><Archive /></span><strong>{t("Prepare a transfer")}</strong><small>{t("Run readiness and ZIP checks before the desktop handoff.")}</small><ChevronRight /></button></div>
    <div className="workspace-two-col"><Card><CardHeader><CardTitle>{t("Connection checks")}</CardTitle><CardDescription>{t("Start with these when the console is not found.")}</CardDescription></CardHeader><CardContent className="help-checks"><div><span>01</span><p>{t("Keep the PS5 and computer on the same home network. Avoid guest Wi-Fi, VPNs, and isolated networks during pairing.")}</p></div><div><span>02</span><p>{t("Allow SaveBench through the desktop firewall and grant local network access when the operating system asks.")}</p></div><div><span>03</span><p>{t("On a computer with several network adapters, the pairing reply now follows the interface that received the console request.")}</p></div></CardContent></Card><Card><CardHeader><CardTitle>{t("Support details")}</CardTitle><CardDescription>{t("Keep personal files and identifiers out of public reports.")}</CardDescription></CardHeader><CardContent><p className="help-copy">{t("Use the existing Help and Diagnostics workflows to copy or export redacted diagnostics. Do not attach save files, passwords, account IDs, or console addresses to public posts.")}</p><Button variant="secondary" onClick={() => onNavigate("discord")}>{t("Community support")} <ChevronRight /></Button></CardContent></Card></div>
    <footer className="workspace-version-line">{info.data?.brand || "SaveBench"} · Core {info.data?.coreVersion || "—"} · SaveBench {info.data?.savebenchVersion || "—"}</footer>
  </Page>;
}

function CreditsPage() {
  const { t } = useLocale();
  const info = useResource<AppInfo>("/api/sb/info");
  const credits = [
    { name: "Save Garage", role: "Core save workflow and editor", url: "https://github.com/NotHGM/save-garage" },
    { name: "Astra XO", role: "Workbench feature port", url: "https://github.com/jazzbuzz/astraxo-gta6-save-editor" },
    { name: "GarlicTransfer", role: "Desktop PS5 transfer companion", url: "https://github.com/earthonion/GarlicTransfer" },
    { name: "Lucide", role: "Interface icons", url: "https://lucide.dev" },
  ];
  return <Page eyebrow="PROJECT INFORMATION" title="Credits" description="Project components and their upstream sources." icon={Info} className="credits-page" actions={<Button variant="outline" onClick={() => void info.refresh()}><RefreshCw />{t("Refresh")}</Button>}>
    {info.error ? <ErrorNotice message={info.error} onRetry={() => void info.refresh()} /> : null}
    <div className="credits-heading"><img src="/savebench-mark.png" alt="" width="54" height="54" /><div><span className="workspace-eyebrow">{info.data?.brand || "SAVEBENCH"}</span><h2>{t("Built on community work")}</h2><p>{t("SaveBench is an unofficial modified Save Garage project. It is not made or supported by its upstream authors.")}</p></div></div>
    <div className="credits-grid">{credits.map(item => <Card key={item.name}><CardContent><span className="credit-kicker">{t("UPSTREAM PROJECT")}</span><h3>{item.name}</h3><p>{t(item.role)}</p><a href={item.url} target="_blank" rel="noopener noreferrer">{t("Visit project")} <ExternalLink /></a></CardContent></Card>)}</div>

    <div className="credits-grid">
      <div className="credits-heading"><div><span className="workspace-eyebrow">{t("MY LINKS")}</span><h2>{t("All my socials and channels")}</h2><p>{t("Taplink: all links in one place")}</p></div></div>
      {[
        { name: "Taplink (all links)", url: "https://taplink.cc/binifn" },
        { name: "Guns.lol", url: "https://guns.lol/binifn" },
        { name: "Patreon", url: "https://www.patreon.com/binifn" },
        { name: "Bini's Wacky Novels", url: "https://bininovels.vercel.app/" },
        { name: "Anime YouTube", url: "https://www.youtube.com/@binirx" },
        { name: "Coding YouTube", url: "https://www.youtube.com/@binirbx" },
        { name: "GitHub", url: "https://github.com/BiniFn" },
        { name: "Main YouTube", url: "https://www.youtube.com/@BiniFn_Yt" },
      ].map(item => <Card key={item.name}><CardContent><span className="credit-kicker">{t("LINK")}</span><h3>{item.name}</h3><a href={item.url} target="_blank" rel="noopener noreferrer">{t("Open link")} <ExternalLink /></a></CardContent></Card>)}
    </div>

    <div className="workspace-note-panel"><Info /><p>Keep the project’s LICENSE, NOTICE, Astra XO notice, and source credits with redistributions. See the bundled project notices for full terms and attribution.</p></div>
  </Page>;
}

function BackupsPage() {
  const { t } = useLocale();
  const [records, setRecords] = useState<BrowserBackup[]>([]);
  const [query, setQuery] = useState("");
  const [sort, setSort] = useState("recent");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [renameRecord, setRenameRecord] = useState<BrowserBackup | null>(null);
  const [deleteRecord, setDeleteRecord] = useState<BrowserBackup | null>(null);
  const refresh = useCallback(async () => {
    setLoading(true); setError("");
    try { setRecords(await libraryTransaction<BrowserBackup[]>("readonly", store => store.getAll())); }
    catch (reason) { setError(reason instanceof Error ? reason.message : t("The backup library could not be read.")); }
    finally { setLoading(false); }
  }, [t]);
  useEffect(() => {
    const timer = window.setTimeout(() => { void refresh(); }, 0);
    return () => window.clearTimeout(timer);
  }, [refresh]);
  const visible = records.filter(record => `${record.name} ${record.filename}`.toLocaleLowerCase().includes(query.trim().toLocaleLowerCase())).sort((left, right) => {
    if (sort === "name") return left.name.localeCompare(right.name);
    if (sort === "size") return right.size - left.size;
    return right.added - left.added;
  });
  const sizeLabel = (bytes: number) => bytes < 1024 ? `${bytes} B` : bytes < 1048576 ? `${(bytes / 1024).toFixed(1)} KB` : `${(bytes / 1048576).toFixed(1)} MB`;
  const importFiles = async (files: File[]) => {
    if (!files.length) return;
    setBusy(true); setError("");
    try {
      await libraryWrite(store => files.forEach(file => store.add({ name: file.name, filename: file.name, size: file.size, added: Date.now(), blob: file })));
      await refresh();
    } catch (reason) { setError(reason instanceof Error ? reason.message : t("The files could not be imported.")); }
    finally { setBusy(false); }
  };
  const download = (record: BrowserBackup) => {
    const url = URL.createObjectURL(record.blob);
    const link = document.createElement("a");
    link.href = url; link.download = record.filename; document.body.append(link); link.click(); link.remove();
    window.setTimeout(() => URL.revokeObjectURL(url), 4000);
  };
  const rename = (record: BrowserBackup) => {
    setRenameRecord(record);
  };
  const performRename = async (record: BrowserBackup, name: string) => {
    setBusy(true); setError("");
    try { await libraryWrite(store => store.put({ ...record, name: name.trim().slice(0, 120) })); await refresh(); }
    catch (reason) { setError(reason instanceof Error ? reason.message : t("The backup could not be renamed.")); }
    finally { setBusy(false); }
  };
  const remove = (record: BrowserBackup) => {
    setDeleteRecord(record);
  };
  const performRemove = async (record: BrowserBackup) => {
    setBusy(true); setError("");
    try { await libraryWrite(store => store.delete(record.id)); await refresh(); }
    catch (reason) { setError(reason instanceof Error ? reason.message : t("The backup could not be deleted.")); }
    finally { setBusy(false); }
  };
  return <Page eyebrow="LOCAL STORAGE" title="Local backups" description="Import, organize, and download files kept in this browser’s private SaveBench library." icon={Archive} className="backups-page" actions={<Button variant="outline" disabled={busy} onClick={() => void refresh()}><RefreshCw />{t("Refresh")}</Button>}>
    <div className="backups-summary"><span className="backups-summary-icon"><Archive /></span><div><span className="workspace-eyebrow">{t("BROWSER LIBRARY")}</span><strong>{records.length}</strong><small>{t("files stored in this browser")}</small></div><label className="workspace-link-button backup-import"><ArrowUpRight />{busy ? t("Importing…") : t("Import files")}<input type="file" multiple disabled={busy} onChange={event => { void importFiles(Array.from(event.target.files || [])); event.target.value = ""; }} /></label></div>
    {error ? <ErrorNotice message={error} onRetry={() => void refresh()} /> : null}
    <Card className="backup-library-card"><CardHeader><div><CardTitle>{t("Backup library")}</CardTitle><CardDescription>{t("Search, sort, rename, download, or remove copies saved by this browser.")}</CardDescription></div><Badge variant="outline">{visible.length} / {records.length}</Badge></CardHeader><CardContent>
      <div className="backup-filters"><label><span>{t("Search")}</span><input type="search" value={query} onChange={event => setQuery(event.target.value)} placeholder={t("Find a backup")} /></label><label><span>{t("Sort")}</span><select value={sort} onChange={event => setSort(event.target.value)}><option value="recent">{t("Most recent")}</option><option value="name">{t("Name")}</option><option value="size">{t("Size")}</option></select></label></div>
      {loading ? <div className="workspace-loading"><span />{t("Reading browser backups…")}</div> : visible.length ? <div className="backup-record-list">{visible.map(record => <article className="backup-record" key={record.id}><span className="backup-record-icon"><FileArchive /></span><div className="backup-record-meta"><strong>{record.name}</strong><small>{record.filename} · {sizeLabel(record.size)} · {new Date(record.added).toLocaleDateString()}</small></div><Button variant="secondary" size="sm" disabled={busy} onClick={() => download(record)}>{t("Download")}</Button><Button variant="ghost" size="sm" disabled={busy} onClick={() => void rename(record)}>{t("Rename")}</Button><Button variant="ghost" size="sm" disabled={busy} onClick={() => void remove(record)}>{t("Delete")}</Button></article>)}</div> : <Empty title={records.length ? "No backups match your search" : "No browser backups yet"} detail="Import files to keep copies in this browser, then download them whenever needed." />}
      <p className="workspace-note">{t("Browser storage may be cleared by your browser. Download important backups to keep a separate copy.")}</p>
    </CardContent></Card>
    <PromptDialog
      open={Boolean(renameRecord)}
      title={t("Rename backup")}
      label={t("Backup name")}
      initialValue={renameRecord?.name || ""}
      onCancel={() => setRenameRecord(null)}
      onConfirm={(name) => {
        const target = renameRecord;
        setRenameRecord(null);
        if (target) void performRename(target, name);
      }}
    />
    <ConfirmDialog
      open={Boolean(deleteRecord)}
      title={t("Delete browser backup?")}
      description={deleteRecord ? `Remove "${deleteRecord.name}" from this browser's local library?` : ""}
      confirmLabel={t("Delete")}
      destructive
      busy={busy}
      onCancel={() => setDeleteRecord(null)}
      onConfirm={() => {
        const target = deleteRecord;
        setDeleteRecord(null);
        if (target) void performRemove(target);
      }}
    />
  </Page>;
}

function DiscordPage() {
  const { t } = useLocale();
  return <Page eyebrow="COMMUNITY" title="Discord" description="Community discussion and project support." icon={LifeBuoy} className="discord-page">
    <div className="discord-panel"><div className="discord-orbit"><Activity aria-hidden="true" /></div><div><span className="workspace-eyebrow">SAVE GARAGE COMMUNITY</span><h2>{t("Talk with the community")}</h2><p>{t("Open the community invite in a separate tab. SaveBench does not read or send your Discord account information.")}</p><a className="workspace-link-button" href="https://discord.gg/savegarage" target="_blank" rel="noopener noreferrer">{t("Open Discord invite")} <ExternalLink /></a></div></div>
    <div className="workspace-note-panel"><Info /><p>When asking for help, share a redacted diagnostic export if needed. Never post a save file, password, private key, account ID, or console address.</p></div>
  </Page>;
}

export default function WorkspacePages({ route, onNavigate }: WorkspacePagesProps) {
  switch (route) {
    case "queue": return <QueuePage onNavigate={onNavigate} />;
    case "stats": return <StatsPage />;
    case "providers": return <ProvidersPage />;
    case "velocity": return <VelocityPage onNavigate={onNavigate} />;
    case "transfer": return <TransferPage />;
    case "tools": return <WorkbenchPage onNavigate={onNavigate} />;
    case "usage": return <UsagePage />;
    case "help": return <HelpPage onNavigate={onNavigate} />;
    case "credits": return <CreditsPage />;
    case "discord": return <DiscordPage />;
    case "backups": return <BackupsPage />;
  }
}
