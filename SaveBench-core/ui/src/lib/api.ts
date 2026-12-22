export type SaveBenchState = {
  console?: { name?: string; host?: string; hostId?: string } | null;
  paired?: boolean;
  pairingStatus?: string;
  hasSession?: boolean;
  localEdit?: boolean;
  readyToUpload?: boolean;
  backupReady?: boolean | null;
  snapshot?: { date?: string; sent?: boolean; older?: boolean } | null;
  slots?: Array<{ file?: string; subtitle?: string; modified?: boolean }>;
  job?: {
    kind?: string;
    status?: string;
    stage?: string;
    progress?: { files?: number; total?: number } | null;
    error?: { code?: string; detail?: string } | string | null;
    elapsed?: number | null;
  };
  garlic?: { signedIn?: boolean; username?: string };
  version?: string;
  savebenchVersion?: string;
};

export type ProviderState = {
  connectionStatus?: string;
  available?: boolean;
  eligible?: boolean;
  avgLatencyMs?: number | null;
};

export type ProviderSnapshot = {
  effectiveMode?: string;
  modeLabel?: string;
  activeProvider?: string;
  activeProviderLabel?: string;
  providers?: Record<string, ProviderState>;
  localQueueCount?: number;
  recoveryPendingCount?: number;
  activityLog?: Array<{
    at?: string;
    event?: string;
    level?: string;
    provider?: string;
    operation?: string;
    category?: string;
    fromProvider?: string;
    toProvider?: string;
  }>;
};

export type AppInfo = {
  brand?: string;
  coreVersion?: string;
  savebenchVersion?: string;
  features?: Record<string, boolean>;
};

async function getJson<T>(url: string, signal?: AbortSignal): Promise<T> {
  const response = await fetch(url, { cache: "no-store", credentials: "same-origin", signal });
  if (!response.ok) throw new Error(`Request failed (${response.status})`);
  return (await response.json()) as T;
}

export async function readDashboard(signal?: AbortSignal) {
  const [state, info, providers] = await Promise.allSettled([
    getJson<SaveBenchState>("/api/state", signal),
    getJson<AppInfo>("/api/sb/info", signal),
    getJson<ProviderSnapshot>("/api/sb/providers/status", signal),
  ]);
  return {
    state: state.status === "fulfilled" ? state.value : null,
    info: info.status === "fulfilled" ? info.value : null,
    providers: providers.status === "fulfilled" ? providers.value : null,
    errors: [state, info, providers].flatMap((result) => result.status === "rejected" ? [result.reason] : []),
  };
}
