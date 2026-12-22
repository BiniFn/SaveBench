import { useCallback, useEffect, useState } from "react";
import {
  Archive, CheckCircle2, ChevronRight, Code2, Eye, Flame, Gamepad2,
  HeartPulse, Layers, QrCode, RefreshCw, Search, ShieldCheck, Sparkles,
  Trash2, Users, Wrench,
} from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { ConfirmDialog, PromptDialog } from "@/components/ui/dialog";
import { Input, Select, Textarea } from "@/components/ui/input";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { useToast } from "@/components/ui/toast";
import { apiJson, formatBytes, formatDate, friendlyError, type GarageState } from "@/lib/garage-api";
import { useLocale } from "@/lib/locale";
import { CommunityPanel } from "./CommunityPanel";

type AstraFeature = { id: string; name: string; tier?: string; needsSave?: boolean; description?: string };
type MySaveItem = { id: string; name: string; sizeBytes?: number; createdAt?: number; updatedAt?: number; note?: string };
type GameMode = { id: string; name: string; description: string };

const TOOL_ICON: Record<string, typeof Wrench> = {
  doctor: HeartPulse,
  inspect: Eye,
  mysaves: Archive,
  community: Users,
  explore: Sparkles,
  murals: ShieldCheck,
  medals: Flame,
  "complete-more": CheckCircle2,
  timemachine: RefreshCw,
  gamemodes: Gamepad2,
  scene: Layers,
  "learn-vehicle": Search,
  maskwheel: Sparkles,
  "npc-ids": Code2,
  share: QrCode,
  "outfit-room": Wrench,
  "car-extras": Layers,
};

function JsonView({ data, maxHeight = "360px" }: { data: unknown; maxHeight?: string }) {
  return (
    <pre
      className="overflow-auto rounded-lg border border-border bg-surface-2 p-3 font-mono text-[11px] leading-relaxed text-foreground/90"
      style={{ maxHeight }}
    >
      {typeof data === "string" ? data : JSON.stringify(data, null, 2)}
    </pre>
  );
}

export default function WorkbenchPage({ onNavigate }: { onNavigate: (route: string) => void }) {
  const { t } = useLocale();
  const { push } = useToast();
  const [features, setFeatures] = useState<AstraFeature[]>([]);
  const [source, setSource] = useState("Astra XO");
  const [state, setState] = useState<GarageState | null>(null);
  const [selectedSlot, setSelectedSlot] = useState("");
  const [activeId, setActiveId] = useState<string>(() => {
    const h = window.location.hash;
    if (h === "#doctor") return "doctor";
    if (h === "#saves") return "mysaves";
    return "doctor";
  });
  const [busy, setBusy] = useState(false);
  const [result, setResult] = useState<unknown>(null);
  const [error, setError] = useState("");

  // Tool-specific inputs
  const [mySaves, setMySaves] = useState<MySaveItem[]>([]);
  const [snapName, setSnapName] = useState("");
  const [snapNote, setSnapNote] = useState("");
  const [renameTarget, setRenameTarget] = useState<MySaveItem | null>(null);
  const [deleteTarget, setDeleteTarget] = useState<MySaveItem | null>(null);

  const [modes, setModes] = useState<GameMode[]>([]);
  const [tmTarget, setTmTarget] = useState("");
  const [tmWant, setTmWant] = useState<Record<string, boolean>>({
    money: true, weapons: true, vehicles: true, wardrobe: true, tattoos: true,
  });
  const [plate, setPlate] = useState("");
  const [npcText, setNpcText] = useState("");
  const [shareText, setShareText] = useState("");
  const [qrText, setQrText] = useState("");
  const [qrEcl, setQrEcl] = useState("M");
  const [qrSvg, setQrSvg] = useState("");
  const [sceneSeason, setSceneSeason] = useState("");
  const [sceneDay, setSceneDay] = useState("");
  const [sceneMonth, setSceneMonth] = useState("");
  const [sceneJson, setSceneJson] = useState('{"pins": [], "objects": [], "cars": []}');
  const [maskJson, setMaskJson] = useState("{}");
  const [extrasTab, setExtrasTab] = useState("wraps");
  const [extrasData, setExtrasData] = useState<Record<string, unknown>>({});
  const [extrasQuery, setExtrasQuery] = useState("");

  const refreshMeta = useCallback(async () => {
    try {
      const [cat, st, ms, gm] = await Promise.allSettled([
        apiJson<{ source?: string; features?: AstraFeature[] }>("/api/sb/astraxo/features"),
        apiJson<GarageState>("/api/state"),
        apiJson<{ items?: MySaveItem[] }>("/api/sb/astraxo/mysaves/list"),
        apiJson<{ modes?: GameMode[] }>("/api/sb/astraxo/gamemodes/list"),
      ]);
      if (cat.status === "fulfilled") {
        setFeatures(cat.value.features || []);
        if (cat.value.source) setSource(cat.value.source);
      }
      if (st.status === "fulfilled") {
        setState(st.value);
        const readySlots = (st.value.slots || []).filter((s) => !s.decrypt);
        setSelectedSlot((prev) =>
          prev && readySlots.some((s) => s.file === prev) ? prev : readySlots[0]?.file || "",
        );
      }
      if (ms.status === "fulfilled") setMySaves(ms.value.items || []);
      if (gm.status === "fulfilled") setModes(gm.value.modes || []);
    } catch {
      /* individual tools surface errors */
    }
  }, []);

  useEffect(() => {
    const timer = window.setTimeout(() => {
      void refreshMeta();
    }, 0);
    return () => window.clearTimeout(timer);
  }, [refreshMeta]);

  const selectTool = (id: string) => {
    setActiveId(id);
    setResult(null);
    setError("");
  };

  const callTool = async <T = unknown>(
    path: string,
    body?: Record<string, unknown>,
    okMsg?: string,
  ): Promise<T | null> => {
    setBusy(true);
    setError("");
    try {
      const payload = body ? { ...body } : undefined;
      const res = await apiJson<T>(path, { body: payload });
      setResult(res);
      if (okMsg) push(okMsg, "success");
      return res;
    } catch (reason) {
      const msg = friendlyError(reason).text;
      setError(msg);
      push(msg, "error");
      return null;
    } finally {
      setBusy(false);
    }
  };

  const slotBody = (extra?: Record<string, unknown>) => ({
    slot: selectedSlot,
    targetSlot: selectedSlot,
    selectionId: state?.selectionId,
    ...extra,
  });

  const loadCarExtras = useCallback(async (tab: string, q: string) => {
    try {
      const suffix = q.trim() ? `?q=${encodeURIComponent(q.trim())}` : "";
      const res = await apiJson<unknown>(`/api/sb/astraxo/car-extras/${tab}${suffix}`);
      setExtrasData((prev) => ({ ...prev, [tab]: res }));
    } catch (reason) {
      setError(friendlyError(reason).text);
    }
  }, []);

  useEffect(() => {
    if (activeId !== "car-extras") return;
    const timer = window.setTimeout(() => {
      void loadCarExtras(extrasTab, extrasQuery);
    }, 0);
    return () => window.clearTimeout(timer);
  }, [activeId, extrasTab, extrasQuery, loadCarExtras]);

  const readySlots = (state?.slots || []).filter((s) => !s.decrypt);
  const activeFeature = features.find((f) => f.id === activeId);

  return (
    <div className="workspace-page workbench-page">
      <header className="workspace-hero">
        <div className="workspace-hero-icon">
          <Sparkles aria-hidden="true" />
        </div>
        <div className="workspace-hero-copy">
          <span className="workspace-eyebrow">ASTRA XO WORKBENCH</span>
          <h1>{t("Workbench")}</h1>
          <p>
            Interactive tools powered directly by {source}. Pick a save slot once and run any scan, repair, generator, or lookup in place.
          </p>
        </div>
        <div className="workspace-hero-actions">
          <Button variant="outline" onClick={() => void refreshMeta()}>
            <RefreshCw className="size-4" />
            Refresh
          </Button>
          <Button variant="secondary" onClick={() => onNavigate("edit")}>
            Save editor
            <ChevronRight className="size-4" />
          </Button>
        </div>
      </header>

      {/* Active slot picker */}
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-border bg-card px-4 py-3 text-xs">
        <div className="flex flex-wrap items-center gap-3">
          <strong className="text-foreground">Active save slot:</strong>
          {readySlots.length > 0 ? (
            <Select
              value={selectedSlot}
              onChange={(e) => setSelectedSlot(e.target.value)}
              className="h-8 text-xs"
            >
              {readySlots.map((slot) => (
                <option key={slot.file} value={slot.file}>
                  {slot.subtitle || slot.file} ({slot.file})
                </option>
              ))}
            </Select>
          ) : (
            <span className="text-muted-foreground">
              No decrypted save open yet — offline tools (My Saves, Community, NPC IDs, Share/QR, Tables) work right away.
            </span>
          )}
        </div>
        <Badge variant={selectedSlot ? "good" : "outline"}>
          {selectedSlot ? "Save ready" : "Offline tools mode"}
        </Badge>
      </div>

      {/* Tool picker + interactive panel */}
      <div className="grid gap-4 lg:grid-cols-[270px_minmax(0,1fr)]">
        <nav aria-label="Workbench tools" className="grid content-start gap-1 rounded-xl border border-border bg-card p-2">
          {features.map((feat) => {
            const Icon = TOOL_ICON[feat.id] || Wrench;
            const active = feat.id === activeId;
            return (
              <button
                key={feat.id}
                type="button"
                onClick={() => selectTool(feat.id)}
                className={`flex items-center gap-2.5 rounded-lg px-3 py-2 text-left text-xs transition-colors ${
                  active
                    ? "border border-border bg-surface-3 font-medium text-foreground"
                    : "border border-transparent text-muted-foreground hover:bg-surface-2 hover:text-foreground"
                }`}
              >
                <Icon className="size-4 shrink-0" />
                <span className="min-w-0 flex-1 truncate">{feat.name}</span>
                {feat.needsSave && !selectedSlot ? (
                  <span className="size-1.5 rounded-full bg-muted-foreground/50" title="Needs open save" />
                ) : null}
              </button>
            );
          })}
          <button
            type="button"
            onClick={() => onNavigate("edit")}
            className="mt-1 flex items-center gap-2.5 rounded-lg border border-dashed border-border px-3 py-2 text-left text-xs text-muted-foreground hover:bg-surface-2 hover:text-foreground"
          >
            <Sparkles className="size-4 shrink-0" />
            <span className="min-w-0 flex-1 truncate">Body codes & 3D figure</span>
            <ChevronRight className="size-3.5" />
          </button>
        </nav>

        <Card className="min-w-0">
          <CardHeader>
            <div className="flex flex-wrap items-start justify-between gap-2">
              <div>
                <CardTitle>{activeFeature?.name || "Workbench tool"}</CardTitle>
                <CardDescription className="mt-1">{activeFeature?.description || "Select a tool on the left."}</CardDescription>
              </div>
              {activeFeature ? (
                <Badge variant={activeFeature.tier === "experimental" ? "warn" : activeFeature.tier === "community" ? "outline" : "good"}>
                  {activeFeature.tier || "tool"}
                </Badge>
              ) : null}
            </div>
          </CardHeader>

          <CardContent className="grid gap-4">
            {error ? (
              <div className="rounded-lg border border-danger/35 bg-danger/10 px-3.5 py-2.5 text-xs text-danger">
                {error}
              </div>
            ) : null}

            {activeFeature?.needsSave && !selectedSlot ? (
              <div className="rounded-lg border border-border bg-surface-2 p-4 text-xs text-muted-foreground">
                This tool inspects or edits a decrypted GTA VI save. Download a save or open a local save first.
                <div className="mt-3">
                  <Button size="sm" variant="secondary" onClick={() => onNavigate("download")}>
                    Go to Download & Local Files
                  </Button>
                </div>
              </div>
            ) : null}

            {/* 1. Save & Vehicle Doctor */}
            {activeId === "doctor" ? (
              <div className="grid gap-3">
                <div className="flex flex-wrap gap-2">
                  <Button disabled={busy || !selectedSlot} onClick={() => void callTool("/api/sb/astraxo/doctor/scan", slotBody(), "Doctor scan complete.")}>
                    <HeartPulse className="size-4" /> Scan save health
                  </Button>
                  <Button variant="secondary" disabled={busy || !selectedSlot} onClick={() => void callTool("/api/sb/astraxo/doctor/fix", slotBody(), "Applied all safe doctor repairs.")}>
                    Repair all found issues
                  </Button>
                </div>
                {result ? <JsonView data={result} /> : null}
              </div>
            ) : null}

            {/* 2. Inspect Save */}
            {activeId === "inspect" ? (
              <div className="grid gap-3">
                <Button className="w-fit" disabled={busy || !selectedSlot} onClick={() => void callTool("/api/sb/astraxo/inspect", slotBody(), "Save inspection complete.")}>
                  <Eye className="size-4" /> Inspect selected save
                </Button>
                {result ? <JsonView data={result} /> : null}
              </div>
            ) : null}

            {/* 3. My Saves Library */}
            {activeId === "mysaves" ? (
              <div className="grid gap-4 text-xs">
                <div className="grid gap-2 rounded-lg border border-border bg-surface-2 p-3.5 md:grid-cols-[1fr_1fr_auto]">
                  <Input placeholder="Snapshot name" value={snapName} onChange={(e) => setSnapName(e.target.value)} />
                  <Input placeholder="Optional note" value={snapNote} onChange={(e) => setSnapNote(e.target.value)} />
                  <Button
                    disabled={busy || !selectedSlot}
                    onClick={async () => {
                      const res = await callTool("/api/sb/astraxo/mysaves/save", {
                        slot: selectedSlot,
                        name: snapName.trim() || selectedSlot,
                        note: snapNote.trim(),
                      }, "Snapshot saved to My Saves.");
                      if (res) {
                        setSnapName("");
                        setSnapNote("");
                        await refreshMeta();
                      }
                    }}
                  >
                    Save snapshot
                  </Button>
                </div>
                {mySaves.length === 0 ? (
                  <p className="rounded-lg border border-dashed border-border px-4 py-6 text-center text-muted-foreground">
                    No snapshots saved yet. Save a snapshot of your open slot above.
                  </p>
                ) : (
                  <div className="grid gap-2">
                    {mySaves.map((item) => (
                      <div key={item.id} className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-border bg-surface-2 px-3.5 py-2.5">
                        <div>
                          <strong className="text-sm text-foreground">{item.name}</strong>
                          <p className="text-[11px] text-muted-foreground">
                            {formatBytes(item.sizeBytes)} · {formatDate(item.updatedAt || item.createdAt)}
                            {item.note ? ` · ${item.note}` : ""}
                          </p>
                        </div>
                        <div className="flex flex-wrap gap-1.5">
                          <Button
                            size="sm"
                            variant="secondary"
                            disabled={busy || !selectedSlot}
                            onClick={() => void callTool("/api/sb/astraxo/mysaves/load", slotBody({ id: item.id }), `Loaded "${item.name}" into slot.`)}
                          >
                            Load into slot
                          </Button>
                          <Button size="sm" variant="ghost" onClick={() => setRenameTarget(item)}>Rename</Button>
                          <Button size="sm" variant="ghost" aria-label={`Delete ${item.name}`} onClick={() => setDeleteTarget(item)}>
                            <Trash2 className="size-3.5 text-danger" />
                          </Button>
                        </div>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            ) : null}

            {/* 4. Community Saves */}
            {activeId === "community" ? <CommunityPanel state={state} selectedSlot={selectedSlot} /> : null}

            {/* 5. Exploration Pack */}
            {activeId === "explore" ? (
              <div className="grid gap-3">
                <div className="flex flex-wrap gap-2">
                  <Button variant="outline" disabled={busy || !selectedSlot} onClick={() => void callTool("/api/sb/astraxo/explore/info", slotBody())}>Read exploration status</Button>
                  <Button disabled={busy || !selectedSlot} onClick={() => void callTool("/api/sb/astraxo/explore/apply", slotBody({ ids: ["explore"] }), "Applied exploration pack.")}>Apply exploration pack</Button>
                </div>
                {result ? <JsonView data={result} /> : null}
              </div>
            ) : null}

            {/* 6. 1010 Mural Guard */}
            {activeId === "murals" ? (
              <div className="grid gap-3">
                <div className="flex flex-wrap gap-2">
                  <Button variant="outline" disabled={busy || !selectedSlot} onClick={() => void callTool("/api/sb/astraxo/murals/check", slotBody())}>Check mural guard</Button>
                  <Button disabled={busy || !selectedSlot} onClick={() => void callTool("/api/sb/astraxo/murals/apply", slotBody(), "Verified mural guard protection.")}>Verify protection</Button>
                </div>
                {result ? <JsonView data={result} /> : null}
              </div>
            ) : null}

            {/* 7. Shooting Range Gold Medals */}
            {activeId === "medals" ? (
              <div className="grid gap-3">
                <div className="flex flex-wrap gap-2">
                  <Button variant="outline" disabled={busy || !selectedSlot} onClick={() => void callTool("/api/sb/astraxo/medals/info", slotBody())}>Read medals</Button>
                  <Button disabled={busy || !selectedSlot} onClick={() => void callTool("/api/sb/astraxo/medals/apply", slotBody({ records: true }), "Applied 42 shooting range gold medals.")}>Apply gold medals</Button>
                </div>
                {result ? <JsonView data={result} /> : null}
              </div>
            ) : null}

            {/* 8. Complete More */}
            {activeId === "complete-more" ? (
              <div className="grid gap-3">
                <div className="flex flex-wrap gap-2">
                  <Button variant="outline" disabled={busy || !selectedSlot} onClick={() => void callTool("/api/sb/astraxo/complete-more/info", slotBody())}>Read completion extras</Button>
                  <Button disabled={busy || !selectedSlot} onClick={() => void callTool("/api/sb/astraxo/complete-more/apply", slotBody({ races: true, medals: true }), "Applied extra completions.")}>Apply all extra completions</Button>
                </div>
                {result ? <JsonView data={result} /> : null}
              </div>
            ) : null}

            {/* 9. Time Machine / NG+ */}
            {activeId === "timemachine" ? (
              <div className="grid gap-3 text-xs">
                <div className="flex flex-wrap items-center gap-2">
                  <Button variant="outline" disabled={busy || !selectedSlot} onClick={() => void callTool("/api/sb/astraxo/timemachine/info", slotBody())}>Inspect donor save</Button>
                  <Select value={tmTarget} onChange={(e) => setTmTarget(e.target.value)} className="h-8 flex-1 text-xs">
                    <option value="">Select target snapshot (from My Saves)</option>
                    {mySaves.map((s) => <option key={s.id} value={s.id}>{s.name}</option>)}
                  </Select>
                </div>
                <div className="flex flex-wrap gap-3 rounded-lg border border-border bg-surface-2 p-3">
                  {Object.keys(tmWant).map((k) => (
                    <label key={k} className="flex items-center gap-1.5 capitalize">
                      <input type="checkbox" checked={tmWant[k]} onChange={(e) => setTmWant({ ...tmWant, [k]: e.target.checked })} />
                      {k}
                    </label>
                  ))}
                </div>
                <Button
                  className="w-fit"
                  disabled={busy || !selectedSlot || !tmTarget}
                  onClick={() => void callTool("/api/sb/astraxo/timemachine/apply", slotBody({ target: tmTarget, want: Object.keys(tmWant).filter((k) => tmWant[k]) }), "Carried donor progression onto target save.")}
                >
                  Run Time Machine carry-over
                </Button>
                {result ? <JsonView data={result} /> : null}
              </div>
            ) : null}

            {/* 10. Game Modes */}
            {activeId === "gamemodes" ? (
              <div className="grid gap-3 md:grid-cols-2">
                {modes.map((mode) => (
                  <div key={mode.id} className="flex flex-col justify-between gap-3 rounded-lg border border-border bg-surface-2 p-3.5 text-xs">
                    <div>
                      <strong className="text-sm text-foreground">{mode.name}</strong>
                      <p className="mt-1 text-muted-foreground">{mode.description}</p>
                    </div>
                    <Button
                      size="sm"
                      disabled={busy || !selectedSlot}
                      onClick={() => void callTool("/api/sb/astraxo/gamemodes/apply", slotBody({ mode: mode.id }), `Applied ${mode.name} preset.`)}
                    >
                      Apply preset
                    </Button>
                  </div>
                ))}
                {result ? <div className="md:col-span-2"><JsonView data={result} /></div> : null}
              </div>
            ) : null}

            {/* 11. Scene Builder */}
            {activeId === "scene" ? (
              <div className="grid gap-3 text-xs">
                <Button className="w-fit" variant="outline" disabled={busy || !selectedSlot} onClick={() => void callTool("/api/sb/astraxo/scene/info", slotBody())}>Read current scene</Button>
                <div className="grid gap-2 md:grid-cols-3">
                  <Input placeholder="Season (e.g. summer)" value={sceneSeason} onChange={(e) => setSceneSeason(e.target.value)} />
                  <Input placeholder="Month (1-12)" value={sceneMonth} onChange={(e) => setSceneMonth(e.target.value)} />
                  <Input placeholder="Day (1-31)" value={sceneDay} onChange={(e) => setSceneDay(e.target.value)} />
                </div>
                <Textarea className="font-mono text-[11px]" value={sceneJson} onChange={(e) => setSceneJson(e.target.value)} />
                <Button
                  className="w-fit"
                  disabled={busy || !selectedSlot}
                  onClick={() => {
                    try {
                      const parsed = JSON.parse(sceneJson) as Record<string, unknown>;
                      void callTool("/api/sb/astraxo/scene/apply", slotBody({
                        ...parsed,
                        ...(sceneSeason.trim() ? { season: sceneSeason.trim() } : {}),
                        ...(sceneMonth.trim() ? { month: Number(sceneMonth) } : {}),
                        ...(sceneDay.trim() ? { day: Number(sceneDay) } : {}),
                      }), "Applied scene changes.");
                    } catch {
                      setError("Scene JSON is not valid JSON.");
                    }
                  }}
                >
                  Apply scene edits
                </Button>
                {result ? <JsonView data={result} /> : null}
              </div>
            ) : null}

            {/* 12. Learn a Car by Plate */}
            {activeId === "learn-vehicle" ? (
              <div className="grid gap-3 text-xs">
                <div className="flex flex-wrap gap-2">
                  <Input placeholder="License plate (blank lists records)" value={plate} onChange={(e) => setPlate(e.target.value)} className="flex-1" />
                  <Button disabled={busy || !selectedSlot} onClick={() => void callTool("/api/sb/astraxo/learn-vehicle", slotBody({ plate: plate.trim() }), plate.trim() ? "Extracted vehicle record." : "Listed vehicle records.")}>
                    {plate.trim() ? "Learn by plate" : "List records"}
                  </Button>
                </div>
                {result ? <JsonView data={result} /> : null}
              </div>
            ) : null}

            {/* 13. Mask Wheel */}
            {activeId === "maskwheel" ? (
              <div className="grid gap-3 text-xs">
                <Button className="w-fit" variant="outline" disabled={busy || !selectedSlot} onClick={async () => {
                  const res = await callTool<{ maskwheel?: unknown }>("/api/sb/astraxo/maskwheel/info", slotBody());
                  if (res?.maskwheel) setMaskJson(JSON.stringify(res.maskwheel, null, 2));
                }}>Read mask wheel</Button>
                <Textarea className="font-mono text-[11px]" value={maskJson} onChange={(e) => setMaskJson(e.target.value)} />
                <Button className="w-fit" disabled={busy || !selectedSlot} onClick={() => {
                  try {
                    void callTool("/api/sb/astraxo/maskwheel/apply", slotBody({ wants: JSON.parse(maskJson) }), "Updated mask wheel.");
                  } catch {
                    setError("Mask wheel JSON is not valid.");
                  }
                }}>Apply mask wheel</Button>
                {result ? <JsonView data={result} /> : null}
              </div>
            ) : null}

            {/* 14. NPC IDs Parser */}
            {activeId === "npc-ids" ? (
              <div className="grid gap-3 text-xs">
                <Textarea
                  placeholder="Paste Kerosene saved_npcs.ini or PS5 NPC hash lines here…"
                  value={npcText}
                  onChange={(e) => setNpcText(e.target.value)}
                  className="min-h-[140px] font-mono text-[11px]"
                />
                <Button className="w-fit" disabled={busy || !npcText.trim()} onClick={() => void callTool("/api/sb/astraxo/npc-ids/parse", { text: npcText }, "Parsed NPC IDs.")}>
                  Parse NPC IDs
                </Button>
                {result ? <JsonView data={result} /> : null}
              </div>
            ) : null}

            {/* 15. Share Scanner & Pure-Python QR */}
            {activeId === "share" ? (
              <div className="grid gap-4 text-xs md:grid-cols-2">
                <div className="grid content-start gap-2">
                  <strong className="text-foreground">Scan SG / AX share codes</strong>
                  <Textarea
                    placeholder="Paste Discord message or share codes…"
                    value={shareText}
                    onChange={(e) => setShareText(e.target.value)}
                  />
                  <Button className="w-fit" disabled={busy || !shareText.trim()} onClick={() => void callTool("/api/sb/astraxo/share/scan", { text: shareText, ...(selectedSlot ? { slot: selectedSlot } : {}) }, "Scan complete.")}>
                    Scan codes
                  </Button>
                </div>
                <div className="grid content-start gap-2">
                  <strong className="text-foreground">Generate pure-Python QR</strong>
                  <Input placeholder="Text or share code (≤ 1800 chars)" value={qrText} onChange={(e) => setQrText(e.target.value)} />
                  <div className="flex gap-2">
                    <Select value={qrEcl} onChange={(e) => setQrEcl(e.target.value)} className="h-9 text-xs">
                      <option value="L">ECC L</option>
                      <option value="M">ECC M</option>
                      <option value="Q">ECC Q</option>
                      <option value="H">ECC H</option>
                    </Select>
                    <Button
                      disabled={busy || !qrText.trim()}
                      onClick={async () => {
                        const res = await callTool<{ svg?: string }>("/api/sb/astraxo/share/qr", { text: qrText.trim(), ecl: qrEcl }, "QR code generated.");
                        if (res?.svg) setQrSvg(res.svg);
                      }}
                    >
                      Generate QR
                    </Button>
                  </div>
                  {qrSvg ? (
                    <img
                      alt="Generated QR code"
                      className="size-44 rounded-lg border border-border bg-white p-1"
                      src={`data:image/svg+xml;utf8,${encodeURIComponent(qrSvg)}`}
                    />
                  ) : null}
                </div>
                {result ? <div className="md:col-span-2"><JsonView data={result} /></div> : null}
              </div>
            ) : null}

            {/* 16. Outfit Room Headroom */}
            {activeId === "outfit-room" ? (
              <div className="grid gap-3">
                <Button className="w-fit" disabled={busy || !selectedSlot} onClick={() => void callTool("/api/sb/astraxo/outfit-room", slotBody({ edit: {} }), "Checked outfit room headroom.")}>
                  Check wardrobe headroom
                </Button>
                {result ? <JsonView data={result} /> : null}
              </div>
            ) : null}

            {/* 17. Car Extras Tables */}
            {activeId === "car-extras" ? (
              <div className="grid gap-3 text-xs">
                <div className="flex flex-wrap gap-2">
                  <Input placeholder="Filter table rows…" value={extrasQuery} onChange={(e) => setExtrasQuery(e.target.value)} className="h-8 flex-1 text-xs" />
                  <Button size="sm" variant="outline" onClick={() => void loadCarExtras(extrasTab, extrasQuery)}>Refresh</Button>
                </div>
                <Tabs value={extrasTab} onValueChange={setExtrasTab} className="grid gap-3">
                  <TabsList>
                    <TabsTrigger value="wraps">Wraps</TabsTrigger>
                    <TabsTrigger value="stance">Stance</TabsTrigger>
                    <TabsTrigger value="geometry">Geometry</TabsTrigger>
                    <TabsTrigger value="wear-proof">Wear proofs</TabsTrigger>
                  </TabsList>
                  <TabsContent value={extrasTab}>
                    <JsonView data={extrasData[extrasTab] || { loading: true }} maxHeight="420px" />
                  </TabsContent>
                </Tabs>
              </div>
            ) : null}
          </CardContent>
        </Card>
      </div>

      <PromptDialog
        open={Boolean(renameTarget)}
        title="Rename snapshot"
        label="Snapshot name"
        initialValue={renameTarget?.name || ""}
        onCancel={() => setRenameTarget(null)}
        onConfirm={(name) => {
          const target = renameTarget;
          setRenameTarget(null);
          if (target) {
            void callTool("/api/sb/astraxo/mysaves/rename", { id: target.id, name }, "Snapshot renamed.").then(() => refreshMeta());
          }
        }}
      />

      <ConfirmDialog
        open={Boolean(deleteTarget)}
        title="Delete snapshot?"
        description={`Remove "${deleteTarget?.name || ""}" from My Saves?`}
        confirmLabel="Delete"
        destructive
        onCancel={() => setDeleteTarget(null)}
        onConfirm={() => {
          const target = deleteTarget;
          setDeleteTarget(null);
          if (target) {
            void callTool("/api/sb/astraxo/mysaves/delete", { id: target.id }, "Snapshot deleted.").then(() => refreshMeta());
          }
        }}
      />
    </div>
  );
}
