import { useCallback, useEffect, useState } from "react";
import {
  Activity, ArrowRight, CheckCircle2, Database, DollarSign, Globe,
  MapPin, PackageCheck, RotateCcw, Save, ShieldCheck, Sliders, Sparkles,
  Trophy, UserRound, Wrench, Car, Crosshair, ListChecks,
} from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { ConfirmDialog, PromptDialog } from "@/components/ui/dialog";
import { Progress } from "@/components/ui/progress";
import { Select } from "@/components/ui/input";
import { useToast } from "@/components/ui/toast";
import { apiJson, formatBytes, formatDate, friendlyError, type GarageState } from "@/lib/garage-api";
import { formatJobLogEntry } from "@/lib/sg-art";
import { BodySlidersSection, NpcSwapSection, WardrobeSection } from "./AppearanceEditors";
import { GarageSection } from "./GarageEditor";
import {
  ConsumablesSection,
  GunsAndAmmoSection,
  MoneySection,
  type StagedEdits,
} from "./MoneyAndCombat";
import {
  AllStatsSection,
  CompletionSection,
  FixProblemSection,
  MissionsSection,
  RawSaveDataSection,
  StatsSection,
  TeleportSection,
  TrophiesSection,
  WorldSection,
} from "./StatsAndWorldEditors";

type EditorTab =
  | "overview" | "money" | "guns" | "consumables" | "wardrobe" | "npc"
  | "body" | "garage" | "stats" | "completion" | "missions" | "world"
  | "teleport" | "allstats" | "raw" | "trophies" | "fix";

const NAV: Array<{ id: EditorTab; label: string; icon: typeof Wrench }> = [
  { id: "overview", label: "Overview", icon: PackageCheck },
  { id: "money", label: "Money", icon: DollarSign },
  { id: "guns", label: "Guns & ammo", icon: Crosshair },
  { id: "consumables", label: "Consumables", icon: Activity },
  { id: "wardrobe", label: "Wardrobe & 3D", icon: UserRound },
  { id: "npc", label: "NPC swap", icon: Sparkles },
  { id: "body", label: "Body sliders", icon: Sliders },
  { id: "garage", label: "Garage & 3D", icon: Car },
  { id: "stats", label: "Stats", icon: Activity },
  { id: "completion", label: "Completion", icon: ListChecks },
  { id: "missions", label: "Missions", icon: CheckCircle2 },
  { id: "world", label: "World", icon: Globe },
  { id: "teleport", label: "Teleport & map", icon: MapPin },
  { id: "allstats", label: "All stats", icon: Activity },
  { id: "raw", label: "Save data", icon: Database },
  { id: "trophies", label: "Trophies", icon: Trophy },
  { id: "fix", label: "Fix a problem", icon: ShieldCheck },
];

const EMPTY_EDITS: StagedEdits = { money: [], ammo: [], stats: [] };

export default function SaveEditor({
  state,
  onRefresh,
  onNavigate,
}: {
  state: GarageState | null;
  onRefresh: () => Promise<GarageState | null>;
  onNavigate: (route: string) => void;
}) {
  const { push } = useToast();
  const [tab, setTab] = useState<EditorTab>("overview");
  const [selectedSlot, setSelectedSlot] = useState("");
  const [detail, setDetail] = useState<Record<string, unknown> | null>(null);
  const [loading, setLoading] = useState(false);
  const [edits, setEdits] = useState<StagedEdits>(EMPTY_EDITS);
  const [applying, setApplying] = useState(false);
  const [refreshToken, setRefreshToken] = useState(0);
  const [confirmRestore, setConfirmRestore] = useState<"slot" | "all" | null>(null);
  const [noteOpen, setNoteOpen] = useState(false);
  const [error, setError] = useState("");

  const slots = state?.slots || [];
  const activeSlotObj = slots.find((s) => s.file === selectedSlot) || slots[0];
  const slotFile = activeSlotObj?.file || "";
  const isDecryptPending = Boolean(activeSlotObj?.decrypt);

  const loadSlotDetail = useCallback(async (file: string) => {
    if (!file) return;
    setLoading(true);
    setError("");
    try {
      const res = await apiJson<Record<string, unknown>>(`/api/slot?file=${encodeURIComponent(file)}`);
      setDetail(res);
    } catch (reason) {
      setError(friendlyError(reason).text);
      setDetail(null);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    const timer = window.setTimeout(() => {
      if (slotFile && !isDecryptPending) void loadSlotDetail(slotFile);
      else setDetail(null);
    }, 0);
    return () => window.clearTimeout(timer);
  }, [slotFile, isDecryptPending, loadSlotDetail, state?.selectionId]);

  const stagedCount =
    edits.money.length +
    edits.ammo.length +
    edits.stats.length +
    (Array.isArray(edits.raw) ? edits.raw.length : 0) +
    (edits.guns && Object.keys(edits.guns).length ? 1 : 0) +
    (edits.consumables && Object.keys(edits.consumables).length ? 1 : 0) +
    (edits.missingAmmo && Object.keys(edits.missingAmmo).length ? 1 : 0) +
    (edits.completion && Object.keys(edits.completion).length ? 1 : 0) +
    (edits.world && Object.keys(edits.world).length ? 1 : 0) +
    (edits.items && Object.keys(edits.items).length ? 1 : 0) +
    (edits.removeItems && Object.keys(edits.removeItems).length ? 1 : 0) +
    (edits.outfits && Object.keys(edits.outfits).length ? 1 : 0) +
    (edits.outfitEditor && Object.keys(edits.outfitEditor).length ? 1 : 0) +
    (edits.barber && Object.keys(edits.barber).length ? 1 : 0) +
    (edits.nails && Object.keys(edits.nails).length ? 1 : 0) +
    (edits.tattoos && Object.keys(edits.tattoos).length ? 1 : 0) +
    (edits.charLooks && Object.keys(edits.charLooks).length ? 1 : 0) +
    (edits.lookPiercings ? 1 : 0) +
    (edits.eyeColour ? 1 : 0) +
    (edits.npcWear ? 1 : 0) +
    (edits.fursuit ? 1 : 0) +
    (edits.restoreSafehouse ? 1 : 0) +
    (edits.garage && Object.keys(edits.garage).length ? 1 : 0) +
    (edits.fixInventory ? 1 : 0) +
    (edits.fixVariants ? 1 : 0);

  const applyEdits = async () => {
    if (!slotFile || stagedCount === 0) return;
    setApplying(true);
    setError("");
    try {
      await apiJson("/api/patch", {
        body: {
          slot: slotFile,
          selectionId: state?.selectionId,
          ...edits,
        },
      });
      // Poll until the background patch job actually completes so errors aren't swallowed
      // and Body Sliders / Wardrobe / Garage immediately reload the newly written save.
      let finishedState: GarageState | null = null;
      for (let i = 0; i < 80; i += 1) {
        await new Promise((r) => window.setTimeout(r, 250));
        const polled = await apiJson<GarageState>("/api/state").catch(() => null);
        if (polled?.job?.status && polled.job.status !== "running") {
          finishedState = polled;
          break;
        }
      }
      if (finishedState?.job?.status === "error") {
        const err = finishedState.job.error;
        const msg = typeof err === "string" ? err : err?.detail || err?.code || "Save edit failed.";
        setError(`Could not save edits: ${msg}`);
        push(`Save edit failed: ${msg}`, "error");
        await onRefresh();
        return;
      }
      setEdits(EMPTY_EDITS);
      setRefreshToken((n) => n + 1);
      await onRefresh();
      await loadSlotDetail(slotFile);
      push("Edits saved to your local working copy.", "success");
    } catch (reason) {
      const msg = friendlyError(reason).text;
      setError(msg);
      push(msg, "error");
    } finally {
      setApplying(false);
    }
  };

  const restore = async (scope: "slot" | "all") => {
    try {
      await apiJson("/api/restore", {
        body: {
          selectionId: state?.selectionId,
          ...(scope === "slot" && slotFile ? { slot: slotFile } : {}),
        },
      });
      setEdits(EMPTY_EDITS);
      await onRefresh();
      if (slotFile) await loadSlotDetail(slotFile);
      push(scope === "slot" ? "Restored original save slot." : "Restored all original saves.", "success");
    } catch (reason) {
      push(friendlyError(reason).text, "error");
    }
  };

  if (!state?.hasSession && !state?.localEdit) {
    return (
      <section className="cw-panel">
        <div className="cw-empty-console">
          <span className="cw-empty-icon"><PackageCheck aria-hidden="true" /></span>
          <strong>No open save session</strong>
          <span>Download a save from your PS5 or open a local save file on this computer to start editing.</span>
        </div>
        <div className="cw-actions">
          <Button variant="default" onClick={() => onNavigate("download")}>
            Download or open local file <ArrowRight className="size-4" />
          </Button>
          <Button variant="outline" onClick={() => onNavigate("tools")}>
            Open Workbench tools
          </Button>
        </div>
      </section>
    );
  }

  return (
    <div className="grid gap-4">
      {/* Slot bar */}
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-border bg-card px-4 py-3 text-xs">
        <div className="flex flex-wrap items-center gap-3">
          <strong className="text-foreground">Slot:</strong>
          <Select value={slotFile} onChange={(e) => { setSelectedSlot(e.target.value); setEdits(EMPTY_EDITS); }} className="h-8 text-xs">
            {slots.map((slot) => (
              <option key={slot.file} value={slot.file}>
                {slot.subtitle || slot.file}
                {slot.modified ? " · Edited" : ""}
                {slot.decrypt ? ` · ${slot.decrypt}` : ""}
              </option>
            ))}
          </Select>
          {activeSlotObj?.modified ? <Badge variant="warn">Edited</Badge> : <Badge variant="good">Original</Badge>}
          {activeSlotObj?.sizeLimit ? (
            <div className="flex items-center gap-2">
              <Progress
                value={activeSlotObj.size || 0}
                max={activeSlotObj.sizeLimit}
                tone={(activeSlotObj.size || 0) > activeSlotObj.sizeLimit ? "bad" : "good"}
                className="w-24"
              />
              <span className="text-[11px] text-muted-foreground">
                {formatBytes(activeSlotObj.size)} / {formatBytes(activeSlotObj.sizeLimit)}
              </span>
            </div>
          ) : null}
        </div>
        <div className="flex flex-wrap gap-2">
          <Button size="sm" variant="ghost" onClick={() => setNoteOpen(true)}>Note</Button>
          <Button size="sm" variant="outline" onClick={() => setConfirmRestore("slot")}>
            <RotateCcw className="size-3.5" /> Restore slot
          </Button>
          <Button size="sm" variant="secondary" onClick={() => onNavigate("send")}>
            Send back <ArrowRight className="size-3.5" />
          </Button>
        </div>
      </div>

      {/* Staged edits bar (pinned right below slot header so nothing ever overlaps Apply/Discard) */}
      {stagedCount > 0 ? (
        <div className="sticky top-2 z-30 flex flex-wrap items-center justify-between gap-3 rounded-xl border border-good/50 bg-card/95 px-4 py-3 text-xs shadow-2xl backdrop-blur">
          <div className="flex items-center gap-2.5 text-foreground">
            {applying ? <span className="sb-transfer-pulse inline-block size-2.5 rounded-full bg-good" /> : null}
            <span>
              <strong>{stagedCount}</strong> staged {stagedCount === 1 ? "change" : "changes"} for <code>{slotFile}</code>
            </span>
          </div>
          <div className="flex flex-wrap gap-2">
            <Button size="sm" variant="outline" disabled={applying} onClick={() => setEdits(EMPTY_EDITS)}>
              Discard staged
            </Button>
            <Button size="sm" variant="default" disabled={applying} onClick={() => void applyEdits()}>
              <Save className="size-3.5" /> {applying ? "Saving edits…" : "Apply edits to save"}
            </Button>
          </div>
        </div>
      ) : null}

      {state?.job?.kind === "patch" && state.job.log?.length ? (
        <details className="rounded-lg border border-border bg-surface-2 px-3 py-2 text-xs">
          <summary className="cursor-pointer font-medium text-foreground">
            Last save-edit log ({state.job.status})
          </summary>
          <pre className="mt-2 max-h-40 overflow-auto rounded bg-background p-2.5 font-mono text-[11px] leading-relaxed text-muted-foreground">
            {state.job.log.slice(-20).map(formatJobLogEntry).join("\n")}
          </pre>
        </details>
      ) : null}

      {isDecryptPending ? (
        <section className="cw-panel text-xs">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <strong className="text-sm text-foreground">This save slot is not decrypted yet ({activeSlotObj?.decrypt})</strong>
              <p className="mt-1 text-muted-foreground">
                {activeSlotObj?.decryptError?.detail || "Decrypt this slot on demand to inspect and edit its contents."}
              </p>
            </div>
            <Button
              size="sm"
              onClick={async () => {
                try {
                  await apiJson("/api/decrypt-slot", {
                    body: {
                      file: slotFile,
                      selectionId: state?.selectionId,
                      retry: activeSlotObj?.decrypt === "failed",
                    },
                  });
                  await onRefresh();
                  push("Started decrypting slot.", "info");
                } catch (reason) {
                  push(friendlyError(reason).text, "error");
                }
              }}
            >
              {activeSlotObj?.decrypt === "failed" ? "Retry decrypt" : "Decrypt slot now"}
            </Button>
          </div>
        </section>
      ) : (
        <div className="grid gap-4 lg:grid-cols-[220px_minmax(0,1fr)]">
          <nav aria-label="Save editor categories" className="grid content-start gap-1 rounded-xl border border-border bg-card p-2">
            {NAV.map(({ id, label, icon: Icon }) => (
              <button
                key={id}
                type="button"
                onClick={() => setTab(id)}
                className={`flex items-center gap-2.5 rounded-lg px-3 py-2 text-left text-xs transition-colors ${
                  tab === id
                    ? "border border-border bg-surface-3 font-medium text-foreground"
                    : "border border-transparent text-muted-foreground hover:bg-surface-2 hover:text-foreground"
                }`}
              >
                <Icon className="size-4 shrink-0" />
                <span>{label}</span>
              </button>
            ))}
          </nav>

          <Card className="min-w-0">
            <CardHeader>
              <CardTitle>{NAV.find((n) => n.id === tab)?.label || "Editor"}</CardTitle>
              <CardDescription>
                {activeSlotObj?.subtitle || slotFile}
                {activeSlotObj?.savedAt ? ` · Saved ${formatDate(activeSlotObj.savedAt)}` : ""}
              </CardDescription>
            </CardHeader>
            <CardContent className="grid gap-4">
              {error ? (
                <div className="rounded-lg border border-danger/35 bg-danger/10 px-3 py-2 text-xs text-danger">{error}</div>
              ) : null}

              {loading && ["overview", "money", "guns", "consumables"].includes(tab) ? (
                <p className="text-xs text-muted-foreground">Reading save slot…</p>
              ) : null}

              {tab === "overview" ? (
                <div className="grid gap-4 text-xs">
                  <div className="cw-edit-summary">
                    <div><span>SLOTS</span><strong>{slots.length}</strong></div>
                    <div><span>EDITED</span><strong>{slots.filter((s) => s.modified).length}</strong></div>
                    <div><span>BACKUP</span><strong>{state.backupReady === true ? "Verified" : state.backupReady === false ? "Check" : "—"}</strong></div>
                  </div>
                  <div className="grid gap-2">
                    {slots.map((s) => (
                      <button
                        key={s.file}
                        type="button"
                        onClick={() => setSelectedSlot(s.file)}
                        className={`flex items-center justify-between gap-3 rounded-lg border px-3.5 py-2.5 text-left ${
                          s.file === slotFile ? "border-ring bg-surface-3" : "border-border bg-surface-2 hover:bg-surface-3/70"
                        }`}
                      >
                        <div>
                          <strong className="text-foreground">{s.subtitle || s.file}</strong>
                          <p className="text-[11px] text-muted-foreground">{s.file} · {formatBytes(s.size)}</p>
                        </div>
                        <Badge variant={s.modified ? "warn" : s.decrypt ? "outline" : "good"}>
                          {s.modified ? "Edited" : s.decrypt || "Safe"}
                        </Badge>
                      </button>
                    ))}
                  </div>
                  <div className="flex flex-wrap gap-2">
                    <Button size="sm" variant="outline" onClick={() => setConfirmRestore("all")}>Restore all originals</Button>
                    <Button size="sm" variant="secondary" onClick={() => onNavigate("tools")}>Open Astra XO Workbench</Button>
                  </div>
                </div>
              ) : null}

              {tab === "money" ? <MoneySection slot={activeSlotObj} detail={detail} edits={edits} onStage={setEdits} /> : null}
              {tab === "guns" ? <GunsAndAmmoSection detail={detail} edits={edits} onStage={setEdits} /> : null}
              {tab === "consumables" ? <ConsumablesSection detail={detail} edits={edits} onStage={setEdits} /> : null}
              {tab === "wardrobe" ? <WardrobeSection key={`w-${slotFile}-${refreshToken}`} slot={slotFile} edits={edits} onStage={setEdits} /> : null}
              {tab === "npc" ? <NpcSwapSection key={`n-${slotFile}-${refreshToken}`} slot={slotFile} edits={edits} onStage={setEdits} /> : null}
              {tab === "body" ? <BodySlidersSection key={`b-${slotFile}-${refreshToken}`} slot={slotFile} edits={edits} onStage={setEdits} /> : null}
              {tab === "garage" ? <GarageSection key={`g-${slotFile}-${refreshToken}`} slot={slotFile} edits={edits} onStage={setEdits} /> : null}
              {tab === "stats" ? <StatsSection detail={detail} edits={edits} onStage={setEdits} /> : null}
              {tab === "allstats" ? <AllStatsSection key={`as-${slotFile}-${refreshToken}`} slot={slotFile} edits={edits} onStage={setEdits} /> : null}
              {tab === "completion" ? <CompletionSection key={`c-${slotFile}-${refreshToken}`} slot={slotFile} edits={edits} onStage={setEdits} /> : null}
              {tab === "missions" ? <MissionsSection key={`m-${slotFile}-${refreshToken}`} slot={slotFile} /> : null}
              {tab === "world" ? <WorldSection key={`wo-${slotFile}-${refreshToken}`} slot={slotFile} edits={edits} onStage={setEdits} /> : null}
              {tab === "teleport" ? <TeleportSection key={`tp-${slotFile}-${refreshToken}`} slot={slotFile} edits={edits} onStage={setEdits} /> : null}
              {tab === "raw" ? <RawSaveDataSection key={`r-${slotFile}-${refreshToken}`} slot={slotFile} edits={edits} onStage={setEdits} /> : null}
              {tab === "trophies" ? <TrophiesSection key={`t-${slotFile}-${refreshToken}`} slot={slotFile} /> : null}
              {tab === "fix" ? <FixProblemSection state={state} slot={slotFile} edits={edits} onStage={setEdits} onNavigate={onNavigate} onRefresh={onRefresh} /> : null}
            </CardContent>
          </Card>
        </div>
      )}

      <ConfirmDialog
        open={Boolean(confirmRestore)}
        title={confirmRestore === "all" ? "Restore all original saves?" : "Restore this save slot?"}
        description="This reverts edits back to the downloaded original backup copy."
        confirmLabel="Restore original"
        destructive
        onCancel={() => setConfirmRestore(null)}
        onConfirm={() => {
          const scope = confirmRestore;
          setConfirmRestore(null);
          if (scope) void restore(scope);
        }}
      />

      <PromptDialog
        open={noteOpen}
        title="Custom save label"
        label="Name"
        initialValue={activeSlotObj?.note?.name || activeSlotObj?.subtitle || ""}
        onCancel={() => setNoteOpen(false)}
        onConfirm={async (name) => {
          setNoteOpen(false);
          try {
            await apiJson("/api/slot-note", { body: { key: slotFile, name, note: activeSlotObj?.note?.note || "" } });
            await onRefresh();
            push("Saved custom label.", "success");
          } catch (reason) {
            push(friendlyError(reason).text, "error");
          }
        }}
      />
    </div>
  );
}
