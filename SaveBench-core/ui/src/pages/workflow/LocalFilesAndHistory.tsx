import { useCallback, useEffect, useState } from "react";
import {
  Archive, CheckCircle2, FileArchive, FolderOpen, HardDrive,
  RefreshCw, Trash2, Upload,
} from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { ConfirmDialog } from "@/components/ui/dialog";
import { Input, Select } from "@/components/ui/input";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { useToast } from "@/components/ui/toast";
import {
  apiBinaryPost,
  apiJson,
  formatBytes,
  formatDate,
  friendlyError,
  type GarageState,
} from "@/lib/garage-api";

type HistoryPayload = {
  sessions?: string[];
  recoveries?: Array<{ id: string; date: string; created?: number }>;
  sent?: string[];
  notDecrypted?: string[];
  console?: string | null;
  elsewhere?: Array<{ id: string; host?: string; date?: string }>;
  elsewhereRecoveries?: Array<{ id: string; host?: string; date?: string }>;
  elsewhereSent?: string[];
  elsewhereNotDecrypted?: string[];
  folder?: string;
};

type EncInspect = {
  name?: string;
  entries?: Array<{ name: string; size?: number; kind?: string }>;
  saves?: Array<{ name: string; size?: number; encrypted?: boolean }>;
  kind?: string;
  size?: number;
};

export function LocalFilesAndHistory({
  state,
  onRefresh,
  onNavigate,
}: {
  state: GarageState | null;
  onRefresh: () => Promise<GarageState | null>;
  onNavigate: (route: string) => void;
}) {
  const { push } = useToast();
  const [history, setHistory] = useState<HistoryPayload | null>(null);
  const [loading, setLoading] = useState(false);
  const [busy, setBusy] = useState("");
  const [error, setError] = useState("");
  const [deleteTarget, setDeleteTarget] = useState<string | null>(null);
  const [encResult, setEncResult] = useState<EncInspect | null>(null);
  const [encSlot, setEncSlot] = useState("");
  const [platformResult, setPlatformResult] = useState<Record<string, unknown> | null>(null);
  const [xboxStatus, setXboxStatus] = useState<Record<string, unknown> | null>(null);
  const [xboxResult, setXboxResult] = useState<Record<string, unknown> | null>(null);
  const [vodkaStatus, setVodkaStatus] = useState<{ folder?: string; saves?: Array<{ id: string; name?: string; slot?: string }> } | null>(null);
  const [vodkaFolder, setVodkaFolder] = useState("");

  const loadHistory = useCallback(async () => {
    setLoading(true);
    try {
      const [hist, xb, vd] = await Promise.allSettled([
        apiJson<HistoryPayload>("/api/local-history"),
        apiJson<Record<string, unknown>>("/api/xbox/status"),
        apiJson<{ folder?: string; saves?: Array<{ id: string; name?: string; slot?: string }> }>("/api/vodka/status"),
      ]);
      if (hist.status === "fulfilled") setHistory(hist.value);
      if (xb.status === "fulfilled") setXboxStatus(xb.value);
      if (vd.status === "fulfilled") {
        setVodkaStatus(vd.value);
        if (vd.value.folder) setVodkaFolder(vd.value.folder);
      }
    } catch {
      /* individual sections report gracefully */
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    const timer = window.setTimeout(() => {
      void loadHistory();
    }, 0);
    return () => window.clearTimeout(timer);
  }, [loadHistory, state?.selectionId]);

  const runAction = async (label: string, fn: () => Promise<void>) => {
    setBusy(label);
    setError("");
    try {
      await fn();
      await Promise.all([onRefresh(), loadHistory()]);
    } catch (reason) {
      const msg = friendlyError(reason);
      setError(msg.text);
      push(msg.text, "error");
    } finally {
      setBusy("");
    }
  };

  const openDecryptedFile = (file: File) =>
    runAction("local-open", async () => {
      await apiBinaryPost(`/api/local-open?name=${encodeURIComponent(file.name)}`, file);
      push(`Opened ${file.name} in the save editor.`, "success");
      onNavigate("edit");
    });

  const inspectEncrypted = (file: File) =>
    runAction("enc-inspect", async () => {
      const result = await apiBinaryPost<EncInspect>(
        `/api/local-enc/inspect?name=${encodeURIComponent(file.name)}`,
        file,
      );
      setEncResult(result);
      const first = result.saves?.[0]?.name || result.entries?.[0]?.name || "";
      setEncSlot(first);
      push("Inspected encrypted save archive locally.", "success");
    });

  const inspectPlatform = (file: File) =>
    runAction("platform-inspect", async () => {
      const result = await apiBinaryPost<Record<string, unknown>>(
        `/api/platform/inspect?name=${encodeURIComponent(file.name)}`,
        file,
      );
      setPlatformResult(result);
      push("Inspected cross-platform save file.", "success");
    });

  const inspectXbox = (file: File) =>
    runAction("xbox-inspect", async () => {
      const result = await apiBinaryPost<Record<string, unknown>>(
        `/api/xbox/inspect?name=${encodeURIComponent(file.name)}`,
        file,
      );
      setXboxResult(result);
      push("Inspected Xbox save container.", "success");
    });

  const sessions = history?.sessions || [];
  const sentSet = new Set(history?.sent || []);
  const pendingSet = new Set(history?.notDecrypted || []);

  return (
    <section className="cw-panel" aria-label="Local downloads, history, and save files">
      <div className="cw-panel-heading flex flex-wrap items-start justify-between gap-3">
        <div>
          <h2>Local library & files on this computer</h2>
          <p>Reopen past downloads, retry undecrypted saves, or open decrypted/encrypted/Xbox/VODKA files directly.</p>
        </div>
        <div className="flex flex-wrap gap-2">
          <Button
            variant="ghost"
            size="sm"
            disabled={Boolean(busy)}
            onClick={() => void runAction("folder", () => apiJson("/api/local-open-folder", { body: {} }))}
          >
            <FolderOpen className="size-4" />
            Open folder
          </Button>
          <Button variant="outline" size="sm" disabled={loading} onClick={() => void loadHistory()}>
            <RefreshCw className={`size-3.5 ${loading ? "animate-spin" : ""}`} />
            Refresh
          </Button>
        </div>
      </div>

      {error ? <div className="cw-hint cw-hint-warn">{error}</div> : null}

      <Tabs defaultValue="history" className="grid gap-4">
        <TabsList>
          <TabsTrigger value="history">Downloads ({sessions.length})</TabsTrigger>
          <TabsTrigger value="decrypted">Decrypted save</TabsTrigger>
          <TabsTrigger value="encrypted">Encrypted PS5</TabsTrigger>
          <TabsTrigger value="cross">Xbox / Platform / VODKA</TabsTrigger>
        </TabsList>

        <TabsContent value="history" className="grid gap-3">
          {sessions.length === 0 && !(history?.elsewhere?.length) ? (
            <div className="rounded-lg border border-dashed border-border px-4 py-6 text-center text-xs text-muted-foreground">
              No downloaded PS5 sessions found in your local saves folder yet.
            </div>
          ) : (
            <div className="grid gap-2">
              {sessions.map((id) => (
                <div
                  key={id}
                  className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-border bg-surface-2 px-3.5 py-2.5"
                >
                  <div className="min-w-0">
                    <div className="flex flex-wrap items-center gap-2">
                      <strong className="text-sm text-foreground">{id}</strong>
                      {sentSet.has(id) ? <Badge variant="good">Sent back</Badge> : null}
                      {pendingSet.has(id) ? <Badge variant="warn">Not decrypted</Badge> : null}
                    </div>
                    <small className="text-[11px] text-muted-foreground">
                      {state?.snapshot?.date === id ? "Currently open session" : "Local download backup"}
                    </small>
                  </div>
                  <div className="flex flex-wrap gap-2">
                    {pendingSet.has(id) ? (
                      <Button
                        size="sm"
                        variant="secondary"
                        disabled={Boolean(busy)}
                        onClick={() =>
                          void runAction(`redec-${id}`, async () => {
                            await apiJson("/api/retry-decrypt", { body: { backup: id } });
                            push("Started decrypting local download.", "info");
                          })
                        }
                      >
                        Retry decrypt
                      </Button>
                    ) : null}
                    <Button
                      size="sm"
                      variant="default"
                      disabled={Boolean(busy)}
                      onClick={() =>
                        void runAction(`open-${id}`, async () => {
                          await apiJson("/api/open-history", { body: { session: id } });
                          push(`Opened session ${id}.`, "success");
                          onNavigate("edit");
                        })
                      }
                    >
                      Open
                    </Button>
                    <Button
                      size="sm"
                      variant="ghost"
                      aria-label={`Delete ${id}`}
                      disabled={Boolean(busy)}
                      onClick={() => setDeleteTarget(id)}
                    >
                      <Trash2 className="size-4 text-danger" />
                    </Button>
                  </div>
                </div>
              ))}

              {(history?.recoveries || []).map((rec) => (
                <div
                  key={rec.id}
                  className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-border bg-surface-2/70 px-3.5 py-2"
                >
                  <div className="text-xs">
                    <strong className="text-foreground">Recovery copy · {rec.date}</strong>
                    <span className="ml-2 text-muted-foreground">{rec.created ? formatDate(rec.created) : rec.id}</span>
                  </div>
                  <Button
                    size="sm"
                    variant="secondary"
                    disabled={Boolean(busy)}
                    onClick={() =>
                      void runAction(`open-${rec.id}`, async () => {
                        await apiJson("/api/open-history", { body: { session: rec.id } });
                        push("Opened recovery copy.", "success");
                        onNavigate("edit");
                      })
                    }
                  >
                    Open copy
                  </Button>
                </div>
              ))}

              {history?.elsewhere?.length ? (
                <div className="mt-2 grid gap-2 border-t border-border pt-3">
                  <span className="text-[11px] font-semibold uppercase tracking-wider text-muted-foreground">
                    Other consoles on this computer
                  </span>
                  {history.elsewhere.map((entry) => (
                    <div
                      key={entry.id}
                      className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-border bg-surface-2 px-3.5 py-2 text-xs"
                    >
                      <div>
                        <strong className="text-foreground">{entry.date || entry.id}</strong>
                        <span className="ml-2 text-muted-foreground">{entry.host || "Other PS5"}</span>
                      </div>
                      <Button
                        size="sm"
                        variant="outline"
                        disabled={Boolean(busy)}
                        onClick={() =>
                          void runAction(`open-${entry.id}`, async () => {
                            await apiJson("/api/open-history", { body: { session: entry.id } });
                            push("Opened download from another console.", "success");
                            onNavigate("edit");
                          })
                        }
                      >
                        Open
                      </Button>
                    </div>
                  ))}
                </div>
              ) : null}
            </div>
          )}

          {state?.hasSession ? (
            <div className="flex flex-wrap justify-between gap-2 border-t border-border pt-3">
              <Button
                size="sm"
                variant="outline"
                disabled={Boolean(busy)}
                onClick={() =>
                  void runAction("stash", async () => {
                    await apiJson("/api/stash-edits", { body: {} });
                    push("Saved a copy of your edits.", "success");
                  })
                }
              >
                <Archive className="size-4" />
                Stash edits copy
              </Button>
              <Button
                size="sm"
                variant="ghost"
                disabled={Boolean(busy)}
                onClick={() =>
                  void runAction("close", async () => {
                    await apiJson("/api/local-close", { body: {} });
                    push("Closed the open save session.", "info");
                  })
                }
              >
                Close current session
              </Button>
            </div>
          ) : null}
        </TabsContent>

        <TabsContent value="decrypted" className="grid gap-3">
          <div className="rounded-lg border border-dashed border-border bg-surface-2 p-5 text-center">
            <Upload className="mx-auto size-6 text-muted-foreground" />
            <p className="mt-2 text-sm font-medium text-foreground">Open a decrypted save file</p>
            <p className="mt-1 text-xs text-muted-foreground">
              Supports decrypted GTA VI story save files (`SAVEDATASARC000n`, `memory.dat`, or exported `.bin` / `.sav`).
            </p>
            <label className="mt-3 inline-flex cursor-pointer items-center gap-2 rounded-md border border-border bg-card px-4 py-2 text-xs font-medium text-foreground hover:bg-accent">
              <HardDrive className="size-4" />
              {busy === "local-open" ? "Opening…" : "Choose decrypted file"}
              <input
                type="file"
                className="sr-only"
                disabled={Boolean(busy)}
                onChange={(event) => {
                  const f = event.target.files?.[0];
                  event.target.value = "";
                  if (f) void openDecryptedFile(f);
                }}
              />
            </label>
          </div>
        </TabsContent>

        <TabsContent value="encrypted" className="grid gap-3">
          <div className="rounded-lg border border-dashed border-border bg-surface-2 p-5 text-center">
            <FileArchive className="mx-auto size-6 text-muted-foreground" />
            <p className="mt-2 text-sm font-medium text-foreground">Inspect & decrypt an encrypted PS5 image or ZIP</p>
            <p className="mt-1 text-xs text-muted-foreground">
              Reads contents locally first; decryption uses your configured provider chain (GarlicSaves / Velocity / Own PS5).
            </p>
            <label className="mt-3 inline-flex cursor-pointer items-center gap-2 rounded-md border border-border bg-card px-4 py-2 text-xs font-medium text-foreground hover:bg-accent">
              <Upload className="size-4" />
              {busy === "enc-inspect" ? "Inspecting…" : "Choose encrypted image / ZIP"}
              <input
                type="file"
                className="sr-only"
                disabled={Boolean(busy)}
                onChange={(event) => {
                  const f = event.target.files?.[0];
                  event.target.value = "";
                  if (f) void inspectEncrypted(f);
                }}
              />
            </label>
          </div>

          {encResult ? (
            <div className="grid gap-3 rounded-lg border border-border bg-surface-2 p-4 text-xs">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <strong className="text-foreground">{encResult.name || "Encrypted archive"}</strong>
                <Badge variant="outline">{formatBytes(encResult.size)}</Badge>
              </div>
              {(encResult.saves || encResult.entries || []).length > 0 ? (
                <div className="flex flex-wrap items-center gap-2">
                  <Select value={encSlot} onChange={(e) => setEncSlot(e.target.value)} className="h-8 flex-1 text-xs">
                    {(encResult.saves || encResult.entries || []).map((entry) => (
                      <option key={entry.name} value={entry.name}>
                        {entry.name} ({formatBytes(entry.size)})
                      </option>
                    ))}
                  </Select>
                  <Button
                    size="sm"
                    disabled={Boolean(busy) || !encSlot}
                    onClick={() =>
                      void runAction("enc-open", async () => {
                        await apiJson("/api/local-enc/open", { body: { name: encSlot } });
                        push("Started decrypting encrypted save image.", "info");
                      })
                    }
                  >
                    Decrypt & open
                  </Button>
                </div>
              ) : null}
              <div className="flex flex-wrap gap-2">
                <Button
                  size="sm"
                  variant="secondary"
                  disabled={Boolean(busy)}
                  onClick={() =>
                    void runAction("enc-export", async () => {
                      await apiJson("/api/local-enc/export", { body: {} });
                      push("Started re-encrypting edited save.", "info");
                    })
                  }
                >
                  Re-encrypt edited save
                </Button>
                <a
                  href="/api/local-enc/download"
                  className="inline-flex h-8 items-center gap-1.5 rounded-md border border-border bg-card px-3 text-xs font-medium text-foreground hover:bg-accent"
                >
                  Download encrypted export
                </a>
              </div>
            </div>
          ) : null}
        </TabsContent>

        <TabsContent value="cross" className="grid gap-4 md:grid-cols-3">
          <div className="grid gap-2.5 rounded-lg border border-border bg-surface-2 p-4 text-xs">
            <strong className="text-sm text-foreground">Xbox saves</strong>
            <p className="text-muted-foreground">
              Status: {xboxStatus ? (xboxStatus.keys ? "Keys loaded" : "No keys file") : "Checking…"}
            </p>
            <label className="inline-flex cursor-pointer items-center justify-center gap-2 rounded-md border border-border bg-card px-3 py-2 font-medium text-foreground hover:bg-accent">
              <Upload className="size-3.5" />
              Inspect Xbox save
              <input
                type="file"
                className="sr-only"
                disabled={Boolean(busy)}
                onChange={(e) => {
                  const f = e.target.files?.[0];
                  e.target.value = "";
                  if (f) void inspectXbox(f);
                }}
              />
            </label>
            {xboxResult ? (
              <div className="grid gap-1.5 rounded border border-border bg-card p-2 text-[11px]">
                <span className="flex items-center gap-1 text-good"><CheckCircle2 className="size-3" /> Inspected</span>
                <pre className="max-h-28 overflow-auto text-[10px] text-muted-foreground">
                  {JSON.stringify(xboxResult, null, 2)}
                </pre>
              </div>
            ) : null}
          </div>

          <div className="grid gap-2.5 rounded-lg border border-border bg-surface-2 p-4 text-xs">
            <strong className="text-sm text-foreground">Cross-platform</strong>
            <p className="text-muted-foreground">Inspect or convert a PS5 / Xbox save file or ZIP.</p>
            <label className="inline-flex cursor-pointer items-center justify-center gap-2 rounded-md border border-border bg-card px-3 py-2 font-medium text-foreground hover:bg-accent">
              <Upload className="size-3.5" />
              Inspect file / ZIP
              <input
                type="file"
                className="sr-only"
                disabled={Boolean(busy)}
                onChange={(e) => {
                  const f = e.target.files?.[0];
                  e.target.value = "";
                  if (f) void inspectPlatform(f);
                }}
              />
            </label>
            {platformResult ? (
              <pre className="max-h-28 overflow-auto rounded border border-border bg-card p-2 text-[10px] text-muted-foreground">
                {JSON.stringify(platformResult, null, 2)}
              </pre>
            ) : null}
          </div>

          <div className="grid gap-2.5 rounded-lg border border-border bg-surface-2 p-4 text-xs">
            <strong className="text-sm text-foreground">VODKA saves</strong>
            <p className="text-muted-foreground">Point to a local VODKA saves folder to open or write slots.</p>
            <div className="flex gap-1.5">
              <Input
                value={vodkaFolder}
                onChange={(e) => setVodkaFolder(e.target.value)}
                placeholder="Folder path…"
                className="h-8 text-xs"
              />
              <Button
                size="sm"
                variant="secondary"
                disabled={Boolean(busy)}
                onClick={() =>
                  void runAction("vodka", async () => {
                    await apiJson("/api/vodka/folder", { body: { folder: vodkaFolder.trim() || null } });
                    push("Updated VODKA folder.", "success");
                  })
                }
              >
                Set
              </Button>
            </div>
            {(vodkaStatus?.saves || []).map((save) => (
              <div key={save.id} className="flex items-center justify-between gap-2 rounded border border-border bg-card px-2 py-1.5">
                <span className="truncate">{save.name || save.slot || save.id}</span>
                <Button
                  size="sm"
                  variant="ghost"
                  onClick={() =>
                    void runAction("vodka-open", async () => {
                      await apiJson("/api/vodka/open", { body: { id: save.id } });
                      onNavigate("edit");
                    })
                  }
                >
                  Open
                </Button>
              </div>
            ))}
          </div>
        </TabsContent>
      </Tabs>

      <ConfirmDialog
        open={Boolean(deleteTarget)}
        title="Delete local download?"
        description={`This permanently removes local download "${deleteTarget || ""}" from this computer.`}
        confirmLabel="Delete download"
        destructive
        busy={Boolean(busy)}
        onCancel={() => setDeleteTarget(null)}
        onConfirm={() => {
          const target = deleteTarget;
          setDeleteTarget(null);
          if (target) {
            void runAction("delete", async () => {
              await apiJson("/api/local-delete", { body: { session: target } });
              push("Local download deleted.", "info");
            });
          }
        }}
      />
    </section>
  );
}
