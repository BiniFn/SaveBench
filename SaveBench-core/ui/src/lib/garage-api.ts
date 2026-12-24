export type ApiFailure = Error & { code?: string; detail?: string; status?: number };

export type ConsoleInfo = {
  host?: string;
  name?: string;
  hostId?: string;
  firmware?: string;
  sameSubnet?: boolean;
};

export type LinkedAccountItem = {
  id: string;
  username: string;
  active: boolean;
  limited: boolean;
  retryIn: number | null;
  refused?: boolean;
  priority?: boolean | null;
};

export type LinkedAccountState = {
  enabled: boolean;
  available: boolean;
  error: string | null;
  activeId: string | null;
  items: LinkedAccountItem[];
  link: {
    status: string;
    code: string | null;
    link: string | null;
    expiresIn: number | null;
    waitLeft: number | null;
    retryIn?: number | null;
    error: string | null;
    detail: string | null;
  };
};

export type GarlicState = {
  signedIn?: boolean;
  username?: string | null;
  stored?: boolean;
  devKey?: boolean;
  refused?: boolean;
  priority?: boolean | null;
  prioritySource?: string | null;
  priorityAt?: number | null;
  accountCheck?: string | null;
  inUse?: boolean;
  here?: boolean;
  configNote?: string | null;
  signin?: {
    status?: string;
    code?: string | null;
    link?: string | null;
    expiresIn?: number | null;
    waitLeft?: number | null;
    retryIn?: number | null;
    error?: string | null;
    detail?: string | null;
    cause?: string | null;
    http?: number | null;
  };
  linkedAccounts?: LinkedAccountState;
};

export type SaveSlot = {
  file: string;
  inner?: string;
  subtitle?: string;
  modified?: boolean;
  recovered?: boolean;
  size?: number;
  sizeLimit?: number | null;
  savedAt?: string | null;
  editedAt?: string | null;
  decrypt?: "waiting" | "queued" | "running" | "failed" | string;
  decryptError?: { code?: string; detail?: string; until?: number };
  decryptInfo?: {
    stage?: string | null;
    position?: number | null;
    pool?: boolean;
    try?: number;
    tries?: number;
    garlic?: boolean;
    waited?: number;
    waiting?: number;
  };
  items?: Array<{ kind?: string; value?: number; max?: number; maxStacks?: number; tier?: string; tiers?: Array<{ tier: string; max: number }>; spendable?: number; stuck?: number; extraRows?: number; empty?: boolean; experimental?: boolean; boxes?: number; chunkSize?: number; maxEntries?: number; entries?: number; inv?: number; idx?: number }>;
  ammo?: Array<{ inv?: number; idx?: number; type?: string; label?: string; value?: number; full?: number | null; max?: number }>;
  changes?: Array<{ kind?: string; from?: unknown; to?: unknown }>;
  applied?: Record<string, unknown> | null;
  note?: { name?: string; note?: string };
};

export type CryptoJobEntry = {
  op?: string;
  service?: string;
  by?: string;
  status?: string;
  position?: number | null;
  eta?: number | null;
  elapsed?: number;
  back?: boolean;
  backWhy?: string;
  wait?: { why?: string; waiting?: number };
};

export type GarageJob = {
  id?: number;
  kind?: string;
  status?: string;
  stage?: string;
  needPower?: boolean;
  progress?: { files?: number; total?: number } | null;
  error?: { code?: string; detail?: string; pid?: number } | string | null;
  hint?: string | null;
  stopWhy?: { why?: string; signedIn?: string | null; sendTo?: string } | null;
  wait?: number | null;
  log?: Array<string | { t?: number; m?: string }>;
  backup?: string[];
  backupBy?: string | null;
  worker?: string[];
  crypto?: Record<string, CryptoJobEntry>;
  accounts?: Array<{ id: string; name: string }>;
};

export type GarageState = {
  console?: ConsoleInfo | null;
  paired?: boolean;
  pairingStatus?: string;
  rememberPairing?: boolean;
  network?: { ok?: boolean; proxy?: boolean } | null;
  reuseSummary?: { localGroup?: boolean; sourceDate?: string; decrypted?: number; total?: number } | null;
  hasSession?: boolean;
  titleCopy?: { title?: string; region?: string | null; several?: boolean } | null;
  readyToUpload?: boolean;
  selectionId?: string;
  localEdit?: boolean;
  localFrom?: { host?: string; session?: string } | null;
  draftSession?: string | null;
  snapshot?: { date?: string; sent?: boolean; older?: boolean } | null;
  keptSend?: { id?: string; date?: string; edited?: boolean; sent?: boolean } | null;
  backupReady?: boolean | null;
  backupWhy?: string | null;
  freshRevision?: { on?: boolean; forced?: boolean };
  slots?: SaveSlot[];
  skipped?: Array<{ file?: string; subtitle?: string; why?: string; savedAt?: string | null }>;
  removed?: Array<{ file?: string; subtitle?: string; savedAt?: string | null }>;
  users?: Array<{ id: string; name: string }>;
  fileCount?: number;
  version?: string;
  savebenchVersion?: string;
  canQuit?: boolean;
  sendPrep?: { pending?: number; copies?: string[]; ready?: boolean } | null;
  uploadIpv4?: boolean;
  job?: GarageJob;
  garlic?: GarlicState;
  garlicHealth?: { state?: string; kind?: string; seconds?: number; minutes?: number } | null;
  backupService?: { available?: boolean; on?: boolean };
  ownPs5?: {
    on?: boolean;
    host?: string | null;
    keyPort?: number;
    jobPort?: number;
    use?: "first" | "busy" | string;
    crypto?: boolean | null;
    alone?: boolean;
    last?: { ok?: boolean; jobs?: boolean; keys?: boolean; jobsWhy?: string | null; keysWhy?: string | null; ago?: number } | null;
  };
  pool?: { available?: boolean; keys?: boolean; crypt?: boolean };
  queueWait?: { on?: boolean; minutes?: number | null; default?: number | null };
  awake?: boolean;
  saveLine?: { on?: boolean; available?: boolean; forced?: boolean; needsQueueWait?: boolean };
  reachOut?: { available?: boolean; on?: boolean; after?: number };
  failover?: Record<string, unknown>;
  update?: Record<string, unknown>;
};

export async function apiJson<T>(
  path: string,
  options?: { method?: string; body?: unknown; signal?: AbortSignal },
): Promise<T> {
  const method = options?.method ?? (options?.body !== undefined ? "POST" : "GET");
  const hasBody = options?.body !== undefined && method !== "GET";
  const response = await fetch(path, {
    method,
    credentials: "same-origin",
    cache: "no-store",
    signal: options?.signal,
    headers: hasBody ? { "Content-Type": "application/json" } : undefined,
    body: hasBody ? JSON.stringify(options?.body) : undefined,
  });
  const payload: unknown = await response.json().catch(() => null);
  if (!response.ok) {
    const data =
      payload && typeof payload === "object"
        ? (payload as { error?: unknown; detail?: unknown; message?: unknown })
        : {};
    const code = typeof data.error === "string" ? data.error : `http_${response.status}`;
    const detail =
      typeof data.detail === "string"
        ? data.detail
        : typeof data.message === "string"
          ? data.message
          : "";
    const failure = new Error(detail || code || `Request failed (${response.status})`) as ApiFailure;
    failure.code = code;
    failure.detail = detail;
    failure.status = response.status;
    throw failure;
  }
  return payload as T;
}

export async function apiBinaryPost<T>(
  path: string,
  file: Blob | File,
  extraHeaders?: Record<string, string>,
): Promise<T> {
  const response = await fetch(path, {
    method: "POST",
    credentials: "same-origin",
    cache: "no-store",
    headers: { "Content-Type": "application/octet-stream", ...extraHeaders },
    body: file,
  });
  const payload: unknown = await response.json().catch(() => null);
  if (!response.ok) {
    const data =
      payload && typeof payload === "object"
        ? (payload as { error?: unknown; detail?: unknown })
        : {};
    const code = typeof data.error === "string" ? data.error : `http_${response.status}`;
    const detail = typeof data.detail === "string" ? data.detail : "";
    const failure = new Error(detail || code || `Request failed (${response.status})`) as ApiFailure;
    failure.code = code;
    failure.detail = detail;
    failure.status = response.status;
    throw failure;
  }
  return payload as T;
}

export function friendlyError(error: unknown): { code: string; text: string } {
  const failure = error as ApiFailure;
  const known: Record<string, string> = {
    console_not_found: "SaveBench could not reach that PS5. Check power, LAN connection, and IP address.",
    no_console: "Select a PS5 first.",
    not_signed_in: "Sign in to GarlicSaves (or configure your own PS5 worker) before starting this step.",
    no_session: "Download a save or open a local save first.",
    no_slot: "That save slot is not available in the open session.",
    bad_slot: "Decrypt this save first before reading or editing it.",
    nothing_to_upload: "There are no saved edits waiting to send.",
    busy: "Another operation is already using the service. Wait for it to finish or cancel it.",
    key_service_busy: "The transfer-key service is busy right now. Try again shortly.",
    secure_store_unavailable: "Secure OS credential storage is unavailable here (for example on Termux/Linux without Secret Service).",
    beta_disabled: "Enable multiple linked accounts first before linking another account.",
    bad_account: "That linked account could not be found.",
    not_saved: "SaveBench could not update your settings safely.",
    save_autosave_too_big: "This edit exceeds the 2,080,000-byte Autosave limit. Reduce items or edit a manual save.",
    item_limit: "This edit exceeds the inventory item cap.",
    no_save_loaded: "Open or select a decrypted GTA VI save first.",
    target_required: "Choose a target snapshot from My Saves first.",
  };
  const code = typeof failure?.code === "string" ? failure.code : "request_failed";
  return {
    code,
    text: known[code] || failure?.detail || failure?.message || "SaveBench could not complete that request.",
  };
}

export function formatBytes(bytes?: number | null) {
  if (typeof bytes !== "number" || !Number.isFinite(bytes)) return "—";
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1048576) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / 1048576).toFixed(2)} MB`;
}

export function formatDate(value?: string | number | null) {
  if (value === null || value === undefined || value === "") return "—";
  const date = typeof value === "number" ? new Date(value < 1e12 ? value * 1000 : value) : new Date(value);
  if (Number.isNaN(date.getTime())) return String(value);
  return new Intl.DateTimeFormat(undefined, { dateStyle: "medium", timeStyle: "short" }).format(date);
}
