import { useCallback, useEffect, useRef, useState } from "react";
import {
  Activity, Archive, ArrowDownToLine, ArrowUpRight, ChevronDown, CircleHelp,
  Cpu, Download, Gamepad2, Gauge, HardDrive, LayoutDashboard, Menu, Monitor,
  PanelLeftClose, PanelLeftOpen, Search, Settings2, ShieldCheck, Sparkles,
  Wrench, X,
} from "lucide-react";
import { readDashboard, type AppInfo, type ProviderSnapshot, type SaveBenchState } from "@/lib/api";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Separator } from "@/components/ui/separator";
import { Sidebar, SidebarContent, SidebarFooter, SidebarGroup, SidebarGroupLabel, SidebarHeader } from "@/components/ui/sidebar";
import { cn } from "@/lib/utils";
import { LANGUAGES, useLocale } from "@/lib/locale";
import CoreWorkflow, { type WorkflowRoute } from "@/pages/CoreWorkflow";
import WorkspacePages, { type WorkspaceRoute } from "@/pages/WorkspacePages";
import MusicPlayer from "@/components/MusicPlayer";
import PreferencesDialog from "@/components/PreferencesDialog";

type Route = "dashboard" | "connect" | "signin" | "pair" | "download" | "edit" | "send" | "tools" | "transfer" | "queue" | "stats" | "providers" | "velocity" | "help" | "usage" | "credits" | "discord" | "backups";
type NavItem = { id: Route; title: string; icon: typeof LayoutDashboard; legacy: boolean };

const mainNav: NavItem[] = [
  { id: "dashboard", title: "Overview", icon: LayoutDashboard, legacy: false },
  { id: "connect", title: "PS5 connection", icon: Gamepad2, legacy: false },
  { id: "pair", title: "Pair console", icon: ShieldCheck, legacy: false },
  { id: "download", title: "Download saves", icon: ArrowDownToLine, legacy: false },
  { id: "edit", title: "Save editor", icon: Wrench, legacy: false },
  { id: "send", title: "Send back", icon: ArrowUpRight, legacy: false },
];
const workspaceNav: NavItem[] = [
  { id: "tools", title: "Workbench", icon: Sparkles, legacy: false },
  { id: "transfer", title: "Transfer hub", icon: Archive, legacy: false },
];
const serviceNav: NavItem[] = [
  { id: "queue", title: "Queue", icon: Activity, legacy: false },
  { id: "stats", title: "Service stats", icon: Gauge, legacy: false },
  { id: "providers", title: "Providers", icon: Cpu, legacy: false },
  { id: "velocity", title: "Velocity", icon: HardDrive, legacy: false },
  { id: "usage", title: "Usage", icon: Gauge, legacy: false },
];
const aboutNav: NavItem[] = [
  { id: "help", title: "Help & guidance", icon: CircleHelp, legacy: false },
  { id: "discord", title: "Discord", icon: Activity, legacy: false },
  { id: "credits", title: "Credits", icon: ShieldCheck, legacy: false },
];
const titles: Record<Route, string> = {
  dashboard: "Save workspace", connect: "PS5 connection", signin: "GarlicSaves", pair: "Pair console",
  download: "Download saves", edit: "Save editor", send: "Send save back", tools: "Workbench",
  transfer: "Transfer hub", queue: "Queue", stats: "Service stats", providers: "Providers", velocity: "Velocity",
  help: "Help & guidance", usage: "Usage", credits: "Credits", discord: "Discord", backups: "Local backups",
};
const routeForHash: Record<string, Route> = {
  "#dashboard": "dashboard",
  "#connect": "connect", "#signin": "signin", "#pair": "pair", "#download": "download", "#edit": "edit", "#send": "send",
  "#queue": "queue", "#stats": "stats", "#transfer": "transfer", "#tools": "tools", "#doctor": "tools", "#saves": "tools",
  "#providers": "providers", "#velocity": "velocity", "#usage": "usage", "#help": "help",
  "#credits": "credits", "#discord": "discord", "#backups": "backups",
};

function friendlyStatus(value?: string) {
  const labels: Record<string, string> = {
    available: "Available", unknown: "Not checked", unavailable: "Unavailable", unconfigured: "Not configured",
    busy: "Busy", queue_closed: "Queue closed", cooldown: "Cooling down", rate_limited: "Rate limited",
    auth_error: "Sign in needed", degraded: "Degraded", ok: "Available",
  };
  return value ? labels[value] ?? value.replaceAll("_", " ") : "Unavailable";
}

function formatDate(value?: string) {
  if (!value) return null;
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return value;
  return new Intl.DateTimeFormat(undefined, { dateStyle: "medium", timeStyle: "short" }).format(date);
}

function StatusDot({ tone = "muted" }: { tone?: "good" | "warn" | "bad" | "muted" }) {
  return <span aria-hidden="true" className={cn("size-1.5 rounded-full", tone === "good" && "bg-good", tone === "warn" && "bg-warn", tone === "bad" && "bg-danger", tone === "muted" && "bg-muted-foreground/70")} />;
}

function connectionTone(value: string) {
  return value === "available" || value === "ok" ? "good" : ["busy", "queue_closed", "cooldown", "rate_limited", "degraded"].includes(value) ? "warn" : "muted";
}

function StatusCard({ icon: Icon, eyebrow, title, value, detail, tone = "muted", action, onAction }: {
  icon: typeof Gamepad2; eyebrow: string; title: string; value: string; detail: string; tone?: "good" | "warn" | "bad" | "muted"; action: string; onAction: () => void;
}) {
  return <Card className="stat-card">
    <CardHeader className="stat-head">
      <span className="stat-icon"><Icon aria-hidden="true" /></span>
      <span className="stat-eyebrow">{eyebrow}</span>
      <span className="stat-dot"><StatusDot tone={tone} /></span>
    </CardHeader>
    <CardContent className="stat-content">
      <CardTitle className="stat-title">{title}</CardTitle>
      <p className="stat-value">{value}</p>
      <CardDescription className="stat-detail">{detail}</CardDescription>
      <Button variant="ghost" size="sm" className="stat-action" onClick={onAction}>{action}<ArrowUpRight aria-hidden="true" /></Button>
    </CardContent>
  </Card>;
}

function Dashboard({ state, providers, info, onNavigate, onFind, onDisplay, onBackups }: {
  state: SaveBenchState | null; providers: ProviderSnapshot | null; info: AppInfo | null;
  onNavigate: (route: Route) => void; onFind: () => void; onDisplay: () => void; onBackups: () => void;
}) {
  const consoleName = state?.console ? "PS5 connected" : "Not connected";
  const paired = Boolean(state?.paired);
  const slots = state?.slots?.length || 0;
  const backupValue = state?.backupReady === true ? "Verified" : state?.backupReady === false ? "Check needed" : state?.hasSession ? "Checking" : "No save open";
  const activeProvider = providers?.activeProviderLabel || providers?.activeProvider || "Unavailable";
  const providerRecords = providers?.providers;
  const providerActivity = providers?.activityLog?.slice(0, 4) ?? [];
  const currentJob = state?.job?.status === "running" ? state.job : null;
  const queueCount = providers?.localQueueCount;
  const transferReady = Boolean(state?.console && state?.paired && state?.hasSession);
  const activity = providerActivity.map((entry, index) => ({
    key: `${entry.at || "event"}-${index}`,
    event: entry.event?.replaceAll("_", " ") || "Provider update",
    metadata: [entry.operation, entry.provider, entry.category].filter(Boolean).join(" · ") || "Service activity",
    at: formatDate(entry.at), level: entry.level,
  }));

  return <div className="dashboard-page">
    <section className="welcome-row">
      <div>
        <div className="eyebrow"><span className="eyebrow-mark" /> SAVE WORKSPACE <span className="eyebrow-divider">/</span> LOCAL SESSION</div>
        <h1>Good to see you, BiniFn.</h1>
        <p>Manage your PS5 saves, tools, and transfer services in one place — SaveBench by BiniFn.</p>
      </div>
      <div className="welcome-actions">
        <Button variant="outline" onClick={onFind}><Search />Find a feature <kbd>⌘ K</kbd></Button>
        <Button variant="secondary" onClick={onDisplay}><Settings2 />Preferences</Button>
        <Button variant="ghost" size="sm" onClick={() => onNavigate("credits")}><span>Credits by BiniFn</span><ArrowUpRight aria-hidden="true" className="size-3.5" /></Button>
      </div>
    </section>

    <div className="section-heading">
      <div><h2>Console & save status</h2><p>Live status from this SaveBench session.</p></div>
      <span className="updated-label"><StatusDot tone={transferReady ? "good" : "muted"} />{transferReady ? "Transfer workflow ready" : state ? "Local service available · setup needed" : "Waiting for local service"}</span>
    </div>
    <section className="stat-grid" aria-label="Console and save status">
      <StatusCard icon={Gamepad2} eyebrow="CONSOLE" title="PS5 connection" value={consoleName} detail={state?.console ? "Console session available" : "Choose a console or enter its address"} tone={state?.console ? "good" : "muted"} action={state?.console ? "View connection" : "Connect PS5"} onAction={() => onNavigate("connect")} />
      <StatusCard icon={ShieldCheck} eyebrow="PAIRING" title="Pairing status" value={paired ? "Paired" : state?.console ? "Not paired" : "Waiting for console"} detail={state?.pairingStatus ? `Session status: ${state.pairingStatus}` : "Pairing is required before downloading"} tone={paired ? "good" : "muted"} action={paired ? "Review pairing" : "Pair console"} onAction={() => onNavigate(paired ? "pair" : "pair")} />
      <StatusCard icon={Download} eyebrow="CURRENT SAVE" title="Save library" value={state?.hasSession ? `${slots} ${slots === 1 ? "save" : "saves"} available` : state?.localEdit ? "Local save open" : "No save open"} detail={state?.readyToUpload ? "Edited save is ready to send back" : state?.hasSession ? "Open a save to inspect or edit" : "Download from PS5 or open a local file"} tone={state?.hasSession || state?.localEdit ? "good" : "muted"} action={state?.hasSession ? "Open editor" : "Open saves"} onAction={() => onNavigate(state?.hasSession || state?.localEdit ? "edit" : "download")} />
      <StatusCard icon={Archive} eyebrow="BACKUP" title="Backup status" value={backupValue} detail={state?.snapshot?.date ? `Latest snapshot ${state.snapshot.date}` : state?.hasSession ? "Save backup status from this session" : "A backup is created with save operations"} tone={state?.backupReady === true ? "good" : state?.backupReady === false ? "warn" : "muted"} action="View backups" onAction={onBackups} />
    </section>

    <div className="lower-grid">
      <Card className="activity-card">
        <CardHeader className="panel-heading">
          <div><CardTitle>Activity & jobs</CardTitle><CardDescription>Live jobs and recent provider events.</CardDescription></div>
          {currentJob ? <Badge variant="warn"><span className="pulse" />Job in progress</Badge> : <Badge>{queueCount == null ? "Queue status unavailable" : `${queueCount} queued locally`}</Badge>}
        </CardHeader>
        <CardContent className="activity-content">
          {currentJob ? <div className="job-now">
            <span className="job-icon"><Activity aria-hidden="true" /></span>
            <div className="job-copy"><strong>{currentJob.kind?.replaceAll("-", " ") || "Save job"}</strong><span>{currentJob.stage?.replaceAll("_", " ") || "Working"}{currentJob.progress?.total ? ` · ${currentJob.progress.files ?? 0} of ${currentJob.progress.total} files` : ""}</span></div>
            <Badge variant="warn">Running</Badge>
          </div> : null}
          {activity.length > 0 ? <div className="activity-list">
            {activity.map((item) => <div className="activity-item" key={item.key}>
              <span className="activity-indicator"><StatusDot tone={item.level === "error" ? "bad" : item.level === "warn" ? "warn" : "good"} /></span>
              <div className="activity-item-copy"><strong>{item.event}</strong><span>{item.metadata}</span></div>
              <time>{item.at || "Recent"}</time>
            </div>)}
          </div> : !currentJob ? <div className="empty-state"><span className="empty-icon"><Activity aria-hidden="true" /></span><strong>No recent activity</strong><span>Jobs and provider events will appear here when the service reports them.</span></div> : null}
          <div className="activity-footer"><Button variant="ghost" size="sm" onClick={() => onNavigate("queue")}>Open queue <ArrowUpRight /></Button><span>Data from this local service only</span></div>
        </CardContent>
      </Card>

      <Card className="services-card">
        <CardHeader className="panel-heading">
          <div><CardTitle>Provider health</CardTitle><CardDescription>Current service status</CardDescription></div>
          <Button variant="ghost" size="icon" aria-label="View providers" onClick={() => onNavigate("providers")}><ArrowUpRight /></Button>
        </CardHeader>
        <CardContent className="providers-content">
          <div className="provider-mode"><span className="provider-label">ACTIVE MODE</span><Badge variant="outline">{providers?.modeLabel || providers?.effectiveMode || "Unavailable"}</Badge></div>
          {providerRecords ? Object.entries(providerRecords).map(([name, provider]) => <div className="provider-row" key={name}>
            <span className="provider-row-icon"><Cpu aria-hidden="true" /></span>
            <span className="provider-row-copy"><strong>{name === "garlic" ? "GarlicSaves" : name === "velocity" ? "Velocity" : name}</strong><small>{provider.avgLatencyMs != null ? `${Math.round(provider.avgLatencyMs)} ms average` : provider.eligible ? "Eligible for jobs" : "No latency reported"}</small></span>
            <span className="provider-status"><StatusDot tone={connectionTone(provider.connectionStatus || "unknown")} />{friendlyStatus(provider.connectionStatus)}</span>
          </div>) : <div className="mini-empty">Provider health is unavailable right now.</div>}
          <Separator className="provider-separator" />
          <div className="active-service"><div><span className="provider-label">SELECTED PROVIDER</span><strong>{activeProvider}</strong></div><Button variant="secondary" size="sm" onClick={() => onNavigate("providers")}>Manage</Button></div>
          <p className="privacy-note"><ShieldCheck aria-hidden="true" />Provider status only. Save contents stay in their existing workflows.</p>
        </CardContent>
      </Card>
    </div>

    <section className="quick-actions" aria-labelledby="quick-title">
      <div className="quick-title"><div><span className="eyebrow">SHORTCUTS</span><h2 id="quick-title">Quick actions</h2></div><span>Continue where you need to go</span></div>
      <div className="quick-list">
        <button className="quick-action" onClick={() => onNavigate("connect")}><span className="quick-icon"><Gamepad2 /></span><span><strong>Connect PS5</strong><small>Find your console</small></span><ArrowUpRight /></button>
        <button className="quick-action" onClick={() => onNavigate("download")}><span className="quick-icon"><Download /></span><span><strong>Download saves</strong><small>Open a save session</small></span><ArrowUpRight /></button>
        <button className="quick-action" onClick={() => onNavigate("edit")}><span className="quick-icon"><Wrench /></span><span><strong>Open save editor</strong><small>Continue editing</small></span><ArrowUpRight /></button>
        <button className="quick-action" onClick={() => onNavigate("transfer")}><span className="quick-icon"><Archive /></span><span><strong>Transfer hub</strong><small>Prepare a transfer</small></span><ArrowUpRight /></button>
        <button className="quick-action" onClick={onBackups}><span className="quick-icon"><HardDrive /></span><span><strong>Local backups</strong><small>Browse saved copies</small></span><ArrowUpRight /></button>
      </div>
    </section>
    <footer className="dashboard-footer"><span>{info?.brand || "SaveBench"} by BiniFn <span aria-hidden="true">·</span> {info?.savebenchVersion ? `v${info.savebenchVersion}` : "Local PS5 save workspace"}</span><span>Runs on this device <span aria-hidden="true">·</span> No telemetry</span></footer>
  </div>;
}

function SidebarNav({ route, onNavigate }: { route: Route; onNavigate: (route: Route) => void }) {
  const { t } = useLocale();
  const groups: [string, NavItem[]][] = [["Workspace", mainNav], ["Library & tools", workspaceNav], ["Services", serviceNav], ["About", aboutNav]];
  return <SidebarContent>
    {groups.map(([label, items]) => <SidebarGroup key={label}>
      <SidebarGroupLabel>{t(label)}</SidebarGroupLabel>
      <nav aria-label={label} className="sidebar-nav">
        {items.map(({ id, title, icon: Icon }) => <button key={id} type="button" className={cn("nav-item", route === id && "is-active")} aria-current={route === id ? "page" : undefined} onClick={() => onNavigate(id)}>
          <Icon aria-hidden="true" /><span>{t(title)}</span>{id === "connect" ? <span className="nav-status"><StatusDot /></span> : null}
        </button>)}
      </nav>
    </SidebarGroup>)}
  </SidebarContent>;
}

function SearchDialog({ open, onClose, onNavigate }: { open: boolean; onClose: () => void; onNavigate: (route: Route) => void }) {
  const ref = useRef<HTMLDialogElement>(null);
  const inputRef = useRef<HTMLInputElement>(null);
  const [query, setQuery] = useState("");
  const { t } = useLocale();
  const items = [
    ...mainNav, ...workspaceNav, ...serviceNav, ...aboutNav,
    { id: "backups" as Route, title: "Local backups", icon: HardDrive, legacy: false },
    { id: "signin" as Route, title: "Sign in to GarlicSaves", icon: ShieldCheck, legacy: false },
  ];
  const filtered = items.filter((item) => t(item.title).toLocaleLowerCase().includes(query.trim().toLocaleLowerCase()));
  useEffect(() => {
    const dialog = ref.current;
    if (!dialog) return;
    if (open && !dialog.open) dialog.showModal();
    if (!open && dialog.open) dialog.close();
    if (open) window.setTimeout(() => inputRef.current?.focus(), 0);
  }, [open]);
  return <dialog ref={ref} className="command-dialog" aria-label={t("Find a feature")} onClose={onClose} onCancel={(event) => { event.preventDefault(); onClose(); }}>
    <div className="command-search"><Search aria-hidden="true" /><input ref={inputRef} value={query} onChange={(event) => setQuery(event.target.value)} placeholder={t("Search SaveBench features")} aria-label={t("Search SaveBench features")} /><kbd>ESC</kbd></div>
    <div className="command-results" role="listbox" aria-label={t("Features")}>
      {filtered.map(({ id, title, icon: Icon }) => <button type="button" role="option" aria-selected="false" key={`${id}-${title}`} onClick={() => { onNavigate(id); setQuery(""); onClose(); }}><Icon aria-hidden="true" /><span>{t(title)}</span><ArrowUpRight aria-hidden="true" /></button>)}
      {!filtered.length ? <p className="command-empty">{t("No matching feature")}</p> : null}
    </div>
    <footer><span>{t("Navigate to a workspace")}</span><span><kbd>↑</kbd><kbd>↓</kbd> {t("Select with Enter")}</span></footer>
  </dialog>;
}

export default function App() {
  const { language, setLanguage, t } = useLocale();
  const [route, setRoute] = useState<Route>(() => routeForHash[window.location.hash] ||
    (window.location.hash.startsWith("#wdx=") ? "tools" : "dashboard"));
  const [state, setState] = useState<SaveBenchState | null>(null);
  const [info, setInfo] = useState<AppInfo | null>(null);
  const [providers, setProviders] = useState<ProviderSnapshot | null>(null);
  const [error, setError] = useState(false);
  const [mobileOpen, setMobileOpen] = useState(false);
  const [collapsed, setCollapsed] = useState(false);
  const [searchOpen, setSearchOpen] = useState(false);
  const [preferencesOpen, setPreferencesOpen] = useState(false);

  useEffect(() => {
    let mounted = true;
    let controller: AbortController | null = null;
    let timer = 0;
    const update = async () => {
      controller?.abort();
      controller = new AbortController();
      const result = await readDashboard(controller.signal);
      if (!mounted) return;
      if (result.state) setState(result.state);
      if (result.info) setInfo(result.info);
      if (result.providers) setProviders(result.providers);
      setError(result.errors.length > 0);
      timer = window.setTimeout(update, 4000);
    };
    void update();
    return () => { mounted = false; controller?.abort(); window.clearTimeout(timer); };
  }, []);

  const navigate = useCallback((next: Route) => {
    setRoute(next);
    setMobileOpen(false);
    const hash = next === "dashboard" ? "" : `#${next}`;
    const location = `${window.location.pathname}${window.location.search}${hash}`;
    if (`${window.location.pathname}${window.location.search}${window.location.hash}` !== location) window.history.pushState(null, "", location);
  }, []);
  const navigateFromPage = useCallback((destination: string) => {
    const special = destination === "doctor" || destination === "saves";
    const mapped = special ? "tools" : destination;
    if (Object.hasOwn(titles, mapped)) {
      navigate(mapped as Route);
      if (special) window.history.replaceState(null, "", `${window.location.pathname}${window.location.search}#${destination}`);
    }
  }, [navigate]);

  useEffect(() => {
    const onLocation = () => {
      const hash = window.location.hash;
      setRoute(hash === "#doctor" || hash === "#saves" || hash.startsWith("#wdx=") ? "tools" : routeForHash[hash] || "dashboard");
    };
    window.addEventListener("hashchange", onLocation);
    window.addEventListener("popstate", onLocation);
    return () => { window.removeEventListener("hashchange", onLocation); window.removeEventListener("popstate", onLocation); };
  }, []);

  useEffect(() => {
    const onShortcut = (event: KeyboardEvent) => {
      const target = event.target as HTMLElement | null;
      const typing = target?.matches("input, textarea, select, [contenteditable='true']") || target?.isContentEditable;
      const find = (event.key === "/" && !event.metaKey && !event.ctrlKey && !event.altKey) ||
        (event.key.toLowerCase() === "k" && (event.metaKey || event.ctrlKey));
      if (find && !typing) { event.preventDefault(); setSearchOpen(true); }
    };
    window.addEventListener("keydown", onShortcut);
    return () => window.removeEventListener("keydown", onShortcut);
  }, []);

  const pageTitle = t(titles[route]);
  const coreRoute = ["connect", "signin", "pair", "download", "edit", "send"].includes(route);
  const sidebar = <Sidebar className={cn("app-sidebar", collapsed && "is-collapsed")}>
    <SidebarHeader className="brand-block">
      <button className="brand-lockup" type="button" onClick={() => navigate("dashboard")} aria-label={t("SaveBench home")}>
        <img src="/savebench-mark.png" alt="" width="42" height="42" />
        <span className="brand-text"><strong>SaveBench</strong> by BiniFn<small>PS5 SAVE WORKSPACE</small></span>
      </button>
      <Button variant="ghost" size="icon" className="sidebar-collapse" aria-label={collapsed ? t("Expand sidebar") : t("Collapse sidebar")} onClick={() => setCollapsed((value) => !value)}>{collapsed ? <PanelLeftOpen /> : <PanelLeftClose />}</Button>
    </SidebarHeader>
    <div className="quick-create-wrap"><Button variant="default" size="lg" className="quick-create" onClick={() => navigate("connect")}><span className="quick-plus">+</span><span>{t("Quick action")}</span><ChevronDown aria-hidden="true" /></Button></div>
    <SidebarNav route={route} onNavigate={navigate} />
    <SidebarFooter className="sidebar-bottom">
      <button className="sidebar-tool" type="button" onClick={() => navigate("help")}><CircleHelp aria-hidden="true" /><span>{t("Help & guidance")}</span></button>
      <button className="sidebar-tool" type="button" onClick={() => navigate("backups")}><HardDrive aria-hidden="true" /><span>{t("Local backups")}</span></button>
      <Separator className="sidebar-divider" />
      {!collapsed ? <MusicPlayer /> : null}
      <button className="profile-button" type="button" onClick={() => navigate("providers")}>
        <span className="profile-avatar"><Monitor aria-hidden="true" /></span>
        <span className="profile-copy"><strong>{state?.console ? t("PS5 connected") : t("Local workspace")}</strong><small>{state?.garlic?.signedIn ? t("GarlicSaves connected") : t("This device")}</small></span>
        <ChevronDown aria-hidden="true" className="profile-chevron" />
      </button>
    </SidebarFooter>
  </Sidebar>;

  return <div className={cn("application", collapsed && "sidebar-collapsed")}>
    <div className={cn("desktop-sidebar", collapsed && "desktop-sidebar-collapsed")}>{sidebar}</div>
    {mobileOpen ? <div className="mobile-sidebar-backdrop" onClick={() => setMobileOpen(false)}><div className="mobile-sidebar" onClick={(event) => event.stopPropagation()}>{sidebar}<Button variant="ghost" size="icon" className="mobile-close" aria-label={t("Close navigation")} onClick={() => setMobileOpen(false)}><X /></Button></div></div> : null}
    <main className="app-main">
      <header className="topbar">
        <div className="topbar-left">
          <Button variant="ghost" size="icon" className="mobile-menu" aria-label={t("Open navigation")} onClick={() => setMobileOpen(true)}><Menu /></Button>
          <Button variant="ghost" size="icon" className="desktop-expand" aria-label={collapsed ? t("Expand sidebar") : t("Collapse sidebar")} onClick={() => setCollapsed((value) => !value)}>{collapsed ? <PanelLeftOpen /> : <PanelLeftClose />}</Button>
          <Separator vertical className="topbar-separator" />
          <div className="breadcrumb"><span>{t("Workspace")}</span><span className="breadcrumb-slash">/</span><strong>{pageTitle}</strong></div>
        </div>
        <div className="topbar-actions">
          <span className="local-indicator"><StatusDot tone="good" />{t("LOCAL")}</span>
          <Separator vertical className="topbar-separator" />
          <Button variant="ghost" size="icon" aria-label={t("Find a feature")} title={t("Find a feature (⌘K or /)")} onClick={() => setSearchOpen(true)}><Search /></Button>
          <Button variant="ghost" size="icon" aria-label={t("Display preferences")} title={t("Display preferences")} onClick={() => setPreferencesOpen(true)}><Settings2 /></Button>
          <label className="language-control" aria-label={t("Language")}><span>{t("LANG")}</span><select value={language} onChange={(event) => { void setLanguage(event.target.value); }} aria-label={t("Language")}>
            {LANGUAGES.map(([code, label]) => <option key={code} value={code}>{label}</option>)}
          </select></label>
        </div>
      </header>
      {error ? <div className="connection-banner" role="status"><span><StatusDot tone="warn" />{t("Some live status could not be read. Showing the latest available values.")}</span><Button size="sm" variant="ghost" onClick={() => window.location.reload()}>{t("Reload")}</Button></div> : null}
      <div className="content-area">
        {route === "dashboard" ? <Dashboard state={state} providers={providers} info={info} onNavigate={navigate} onFind={() => setSearchOpen(true)} onDisplay={() => setPreferencesOpen(true)} onBackups={() => navigate("backups")} /> : null}
        {coreRoute ? <CoreWorkflow route={route as WorkflowRoute} onNavigate={navigateFromPage} /> : null}
        {!coreRoute && route !== "dashboard" ? <WorkspacePages route={route as WorkspaceRoute} onNavigate={navigateFromPage} /> : null}
      </div>
    </main>
    <SearchDialog open={searchOpen} onClose={() => setSearchOpen(false)} onNavigate={navigate} />
    <PreferencesDialog open={preferencesOpen} onClose={() => setPreferencesOpen(false)} />
  </div>;
}
