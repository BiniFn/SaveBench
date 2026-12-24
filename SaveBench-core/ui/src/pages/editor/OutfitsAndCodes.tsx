import { useEffect, useMemo, useRef, useState } from "react";
import {
  AlertTriangle,
  Check,
  CheckCircle2,
  Copy,
  Download,
  Plus,
  Search,
  Sparkles,
  Trash2,
  Upload,
} from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input, Select, Textarea } from "@/components/ui/input";
import { useToast } from "@/components/ui/toast";
import { apiJson, friendlyError } from "@/lib/garage-api";
import type { StagedEdits } from "./MoneyAndCombat";

type OutfitGarment = { id: string; state: string; catalog?: boolean; owned?: boolean | null; n?: string | null };
type SavedOutfitPreset = {
  id: string;
  name?: string | null;
  variant?: string | null;
  number?: number;
  label: string;
  flag?: number;
  slot?: string;
  src?: string;
  story?: boolean;
  title?: string;
  group?: string;
  chapter?: string | number;
  tested?: boolean;
  notes?: string[];
  state?: "add" | "has" | "slot_in_use" | null;
  at?: string | null;
  trunkPieces?: string[];
  vestPieces?: string[];
  headPieces?: string[];
  leftOut?: string[];
  photoLocked?: boolean;
  garments?: OutfitGarment[];
};
type OutfitSlotSummary = {
  slot: string;
  number: number;
  empty?: boolean;
  has?: string | null;
  listed?: boolean;
  leftover?: boolean;
  worn?: boolean;
  unknown?: boolean;
  pieces?: number;
  label?: string | null;
  labelName?: string | null;
  flag?: number;
  kits?: Array<{ id: string; state: string }>;
};
type OutfitsCharState = {
  key: string;
  name: string;
  problem?: string | null;
  problemDetail?: string | null;
  free?: number | null;
  empty?: number | null;
  inUse?: number | null;
  over?: boolean | null;
  leftovers?: number | null;
  outfitSlots?: OutfitSlotSummary[] | null;
  outfits?: SavedOutfitPreset[];
};
type EditorComponent = {
  id: string;
  state: string;
  name?: string | null;
  label?: string | null;
  slotName?: string | null;
  owned?: boolean | null;
};
type EditorSlot = {
  slot: string;
  empty?: boolean;
  leftover?: boolean;
  unknown?: boolean;
  listed?: boolean;
  pieces?: number;
  label?: string;
  labelName?: string | null;
  flag?: number;
  kits?: EditorComponent[];
};
type EditorChar = {
  key: string;
  problem?: string | null;
  current?: { slot?: string; kits?: EditorComponent[] } | null;
  slots?: EditorSlot[];
  labels?: Array<{ hash: string; name?: string | null }>;
};
type OutfitEditorPayload = {
  characters?: EditorChar[];
  maxKits?: number;
  generic?: string;
};
type SharedOutfit = {
  character: "lucia" | "jason";
  label: string;
  flag: number;
  kits: Array<[string, string]>;
  name?: string;
  pieces?: Record<string, string>;
};
type CheckResult = {
  problems?: Array<{ code?: string; kind?: string; detail?: string; field?: string }>;
  preview?: unknown;
  pieces?: unknown;
  refused?: string;
  detail?: string;
  field?: string;
};

type SGOutfitShareApi = {
  encode: (who: string, kits: Array<[string, string]>, label: string, flag?: number) => string;
  encodeSG1: (who: string, kits: Array<[string, string]>, label: string, flag?: number) => string;
  decode: (text: string) => SharedOutfit;
  buildFile: (outfits: SharedOutfit[]) => string;
  parseFile: (text: string) => SharedOutfit[];
  fileName: (base: string) => string;
  fit: (o: SharedOutfit, labels: string[], slotFlag?: number) => [SharedOutfit, Array<{ what: string; from: string | number; to: string | number }>];
  fromLink?: (text: string) => string | null;
};

function getOutfitShare(): SGOutfitShareApi | null {
  const w = window as unknown as { SGOutfitShare?: SGOutfitShareApi };
  return w.SGOutfitShare || null;
}

function downloadTextFile(filename: string, content: string, mime = "application/json") {
  const blob = new Blob([content], { type: mime });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  a.remove();
  URL.revokeObjectURL(url);
}

const GENERIC_LABEL = "cbe62f7c";

type CharacterOutfitsEdit = {
  add?: string[];
  clear?: string[];
  place?: Record<string, string>;
};

export function OutfitsAndCodesPanel({
  slot,
  character,
  outfitsData,
  edits,
  onStage,
}: {
  slot: string;
  character: "lucia" | "jason";
  outfitsData?: { characters?: OutfitsCharState[]; problem?: string | null } | null;
  edits: StagedEdits;
  onStage: (next: StagedEdits) => void;
}) {
  const { push } = useToast();
  const fileRef = useRef<HTMLInputElement>(null);
  const [view, setView] = useState<"presets" | "slots" | "import">("presets");
  const [editorData, setEditorData] = useState<OutfitEditorPayload | null>(null);
  const [editorError, setEditorError] = useState("");
  const [search, setSearch] = useState("");
  const [presetFilter, setPresetFilter] = useState<"all" | "tested" | "ready" | "story" | "addable">("all");
  const [expandedSlot, setExpandedSlot] = useState<string | null>(null);
  const [lastCode, setLastCode] = useState<{ label: string; code: string } | null>(null);

  // Import state
  const [importText, setImportText] = useState("");
  const [importedList, setImportedList] = useState<SharedOutfit[]>([]);
  const [selectedImportIdx, setSelectedImportIdx] = useState(0);
  const [targetSlot, setTargetSlot] = useState("");
  const [allowUnwritten, setAllowUnwritten] = useState(false);
  const [allowUntested, setAllowUntested] = useState(false);
  const [ackUnverified, setAckUnverified] = useState(false);
  const [allowSlotClash, setAllowSlotClash] = useState(false);
  const [checkResult, setCheckResult] = useState<CheckResult | null>(null);
  const [importBusy, setImportBusy] = useState(false);
  const [importError, setImportError] = useState("");

  useEffect(() => {
    let alive = true;
    apiJson<OutfitEditorPayload>(`/api/outfit-editor?file=${encodeURIComponent(slot)}`)
      .then((res) => { if (alive) { setEditorData(res); setEditorError(""); } })
      .catch((r) => { if (alive) setEditorError(friendlyError(r).text); });
    return () => { alive = false; };
  }, [slot]);

  const charOutfits = outfitsData?.characters?.find((c) => c.key === character);
  const charEditor = editorData?.characters?.find((c) => c.key === character);
  const presets = useMemo(() => charOutfits?.outfits || [], [charOutfits]);
  const slotSummaries = useMemo(() => charOutfits?.outfitSlots || [], [charOutfits]);
  const editorSlots = useMemo(() => charEditor?.slots || [], [charEditor]);
  const knownLabels = useMemo(() => (charEditor?.labels || []).map((l) => l.hash), [charEditor]);

  const rawOutfitsEdit = (edits.outfits || {}) as Record<string, CharacterOutfitsEdit | string[]>;
  const charOutfitsEdit: CharacterOutfitsEdit = useMemo(() => {
    const raw = rawOutfitsEdit[character];
    if (!raw) return {};
    if (Array.isArray(raw)) return { add: raw };
    return raw;
  }, [rawOutfitsEdit, character]);

  const stagedAdds = charOutfitsEdit.add || [];
  const stagedClears = charOutfitsEdit.clear || [];
  const stagedPlaces = charOutfitsEdit.place || {};

  const updateCharOutfits = (next: CharacterOutfitsEdit) => {
    const clean: CharacterOutfitsEdit = {};
    if (next.add?.length) clean.add = Array.from(new Set(next.add));
    if (next.clear?.length) clean.clear = Array.from(new Set(next.clear));
    if (next.place && Object.keys(next.place).length) {
      const addSet = new Set(clean.add || []);
      const kept = Object.fromEntries(Object.entries(next.place).filter(([id]) => addSet.has(id)));
      if (Object.keys(kept).length) clean.place = kept;
    }
    const nextOutfits: Record<string, unknown> = { ...rawOutfitsEdit };
    if (Object.keys(clean).length) nextOutfits[character] = clean;
    else delete nextOutfits[character];
    const nextEdits = { ...edits };
    if (Object.keys(nextOutfits).length) nextEdits.outfits = nextOutfits;
    else delete nextEdits.outfits;
    onStage(nextEdits);
  };

  const toggleAddPreset = (preset: SavedOutfitPreset) => {
    const has = stagedAdds.includes(preset.id);
    if (has) {
      const nextPlace = { ...stagedPlaces };
      delete nextPlace[preset.id];
      updateCharOutfits({
        add: stagedAdds.filter((id) => id !== preset.id),
        clear: stagedClears,
        place: nextPlace,
      });
    } else {
      updateCharOutfits({
        add: [...stagedAdds, preset.id],
        clear: stagedClears,
        place: stagedPlaces,
      });
      push(`Staged outfit "${preset.name || preset.title || `Outfit ${preset.number}`}".`, "success");
    }
  };

  const placePresetInSlot = (preset: SavedOutfitPreset, slotHex: string) => {
    if (!slotHex) return;
    const slotInfo = slotSummaries.find((s) => s.slot === slotHex);
    const nextClears = slotInfo && !slotInfo.empty && !slotInfo.leftover
      ? Array.from(new Set([...stagedClears, slotHex]))
      : stagedClears;
    const nextPlace = { ...stagedPlaces };
    for (const [oid, s] of Object.entries(nextPlace)) {
      if (s === slotHex) delete nextPlace[oid];
    }
    nextPlace[preset.id] = slotHex;
    updateCharOutfits({
      add: Array.from(new Set([...stagedAdds, preset.id])),
      clear: nextClears,
      place: nextPlace,
    });
    push(`Staged "${preset.name || preset.title || preset.id}" into slot ${slotInfo?.number ?? slotHex}.`, "success");
  };

  const toggleClearSlot = (slotHex: string) => {
    const clearing = stagedClears.includes(slotHex);
    const nextPlace = { ...stagedPlaces };
    if (clearing) {
      for (const [oid, s] of Object.entries(nextPlace)) {
        if (s === slotHex) delete nextPlace[oid];
      }
    }
    updateCharOutfits({
      add: stagedAdds,
      clear: clearing ? stagedClears.filter((x) => x !== slotHex) : [...stagedClears, slotHex],
      place: nextPlace,
    });
  };

  // Filtered presets
  const filteredPresets = useMemo(() => {
    const q = search.trim().toLocaleLowerCase();
    return presets.filter((p) => {
      if (presetFilter === "tested" && !p.tested) return false;
      if (presetFilter === "ready" && p.story) return false;
      if (presetFilter === "story" && !p.story) return false;
      if (presetFilter === "addable" && p.state === "has") return false;
      if (q) {
        const hay = `${p.name || ""} ${p.title || ""} ${p.group || ""} ${p.variant || ""} ${p.id} ${p.notes?.join(" ") || ""}`.toLocaleLowerCase();
        if (!hay.includes(q)) return false;
      }
      return true;
    }).slice(0, 90);
  }, [presets, presetFilter, search]);

  const counts = useMemo(() => ({
    all: presets.length,
    tested: presets.filter((p) => p.tested).length,
    ready: presets.filter((p) => !p.story).length,
    story: presets.filter((p) => p.story).length,
    addable: presets.filter((p) => p.state !== "has").length,
  }), [presets]);

  // Listed non-worn slots available for replace/import
  const listedWritableSlots = useMemo(
    () => slotSummaries.filter((s) => s.listed !== false && !s.worn && !s.unknown),
    [slotSummaries],
  );

  const activeImported = importedList[selectedImportIdx] || null;

  useEffect(() => {
    if (!targetSlot && listedWritableSlots.length) {
      const firstFree = listedWritableSlots.find((s) => s.empty || s.leftover);
      setTargetSlot((firstFree || listedWritableSlots[0]).slot);
    }
  }, [listedWritableSlots, targetSlot]);

  const copyOutfitCode = async (
    who: string,
    kits: Array<[string, string]>,
    labelHex: string,
    flag: number,
    displayName: string,
    legacy = false,
  ) => {
    const api = getOutfitShare();
    if (!api) {
      push("Share code encoder script is not loaded yet — reload the page.", "error");
      return;
    }
    try {
      const code = legacy ? api.encodeSG1(who, kits, labelHex, flag) : api.encode(who, kits, labelHex, flag);
      setLastCode({ label: `${displayName} (${legacy ? "SG1" : "SG2"})`, code });
      try {
        await navigator.clipboard.writeText(code);
        push(`Copied ${legacy ? "SG1" : "SG2"} share code for "${displayName}".`, "success");
      } catch {
        push(`Generated ${legacy ? "SG1" : "SG2"} share code — copy it from the box below.`, "info");
      }
    } catch (e) {
      push(`Could not encode outfit: ${e instanceof Error ? e.message : String(e)}`, "error");
    }
  };

  const exportSlotJson = (s: EditorSlot, summary?: OutfitSlotSummary) => {
    const api = getOutfitShare();
    const kits: Array<[string, string]> = (s.kits || []).map((k) => [k.id, k.state]);
    const labelName = s.labelName || summary?.labelName || "Outfit";
    const entry: SharedOutfit = {
      character,
      label: s.label || GENERIC_LABEL,
      flag: s.flag || 0,
      kits,
      name: labelName,
    };
    const content = api
      ? api.buildFile([entry])
      : JSON.stringify({ format: "save-garage-outfits", version: 1, outfits: [entry] }, null, 2);
    const fname = api ? api.fileName(labelName) : `outfit-slot-${summary?.number ?? s.slot}.sgoutfit.json`;
    downloadTextFile(fname, content);
    push(`Downloaded ${fname}.`, "success");
  };

  const decodeImport = async (raw: string, isFile = false) => {
    setImportError("");
    setCheckResult(null);
    setImportBusy(true);
    try {
      let text = raw.trim();
      const api = getOutfitShare();
      if (!isFile && api?.fromLink) {
        const linked = api.fromLink(text);
        if (linked) text = linked;
      }
      const res = await apiJson<{ outfits?: SharedOutfit[]; refused?: string; detail?: string }>("/api/outfit-editor/import", {
        body: isFile ? { file: raw } : { code: text },
      });
      if (res.refused) {
        setImportedList([]);
        setImportError(`${res.refused}${res.detail ? `: ${res.detail}` : ""}`);
        return;
      }
      const list = res.outfits || [];
      if (!list.length) {
        setImportError("No outfits found in that code or file.");
        return;
      }
      setImportedList(list);
      setSelectedImportIdx(0);
      push(`Decoded ${list.length} outfit${list.length === 1 ? "" : "s"}. Pick a slot and check it.`, "success");
    } catch (err) {
      setImportError(friendlyError(err).text);
    } finally {
      setImportBusy(false);
    }
  };

  const buildFittedTarget = (o: SharedOutfit, slotHex: string) => {
    const slotInfo = editorSlots.find((s) => s.slot === slotHex);
    const api = getOutfitShare();
    let label = o.label || GENERIC_LABEL;
    let flag = o.flag || 0;
    let notes: Array<{ what: string; from: string | number; to: string | number }> = [];
    if (api?.fit && o.character === character) {
      const [fitted, fitNotes] = api.fit(o, knownLabels, slotInfo?.flag || 0);
      label = fitted.label || GENERIC_LABEL;
      flag = fitted.flag || 0;
      notes = fitNotes;
    } else if (o.kits.length) {
      if (flag && flag !== (slotInfo?.flag || 0)) {
        notes.push({ what: "flag", from: flag, to: 0 });
        flag = 0;
      }
      if (label && label !== GENERIC_LABEL && !knownLabels.includes(label.toLowerCase())) {
        notes.push({ what: "label", from: label, to: GENERIC_LABEL });
        label = GENERIC_LABEL;
      }
    }
    return {
      notes,
      target: {
        kits: o.kits,
        label,
        flag,
        ...(allowUnwritten ? { allowUnwritten: true } : {}),
      },
    };
  };

  const checkImportedOutfit = async () => {
    if (!activeImported || !targetSlot) return;
    setImportBusy(true);
    setImportError("");
    setCheckResult(null);
    try {
      const who = activeImported.character;
      const { target } = buildFittedTarget(activeImported, targetSlot);
      const editBody: Record<string, unknown> = {
        [who]: {
          slots: { [targetSlot]: target },
          ...(ackUnverified ? { acknowledgeUnverified: true } : {}),
          ...(allowUntested ? { allowUntested: true } : {}),
        },
        ...(allowSlotClash ? { allowSlotClash: true } : {}),
      };
      const res = await apiJson<CheckResult>("/api/outfit-editor/check", {
        body: { file: slot, edit: editBody },
      });
      setCheckResult(res);
      if (res.refused) push(`Check refused: ${res.refused}`, "warn");
      else push("Outfit passed save check — ready to stage!", "success");
    } catch (err) {
      setImportError(friendlyError(err).text);
    } finally {
      setImportBusy(false);
    }
  };

  const stageImportedOutfit = () => {
    if (!activeImported || !targetSlot) return;
    const who = activeImported.character;
    const { target } = buildFittedTarget(activeImported, targetSlot);
    const prevOE = (edits.outfitEditor || {}) as Record<string, unknown>;
    const prevChar = (prevOE[who] && typeof prevOE[who] === "object"
      ? (prevOE[who] as { slots?: Record<string, unknown>; acknowledgeUnverified?: boolean; allowUntested?: boolean })
      : {});
    onStage({
      ...edits,
      outfitEditor: {
        ...prevOE,
        ...(allowSlotClash ? { allowSlotClash: true } : {}),
        [who]: {
          ...prevChar,
          ...(ackUnverified ? { acknowledgeUnverified: true } : {}),
          ...(allowUntested ? { allowUntested: true } : {}),
          slots: { ...(prevChar.slots || {}), [targetSlot]: target },
        },
      },
    });
    const slotNum = slotSummaries.find((s) => s.slot === targetSlot)?.number ?? targetSlot;
    push(`Staged "${activeImported.name || "Shared outfit"}" into ${who} slot ${slotNum}. Click Apply edits to save.`, "success");
  };

  const stagedOE = (edits.outfitEditor?.[character] as { slots?: Record<string, unknown> } | undefined)?.slots || {};
  const activeImportedSlotFit = activeImported && targetSlot ? buildFittedTarget(activeImported, targetSlot).notes : [];

  return (
    <div className="grid gap-3.5 text-xs">
      {/* Sub-navigation + slot capacity meter */}
      <div className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-border bg-surface-2 px-3.5 py-2.5">
        <div className="flex flex-wrap gap-1.5">
          <Button size="sm" variant={view === "presets" ? "default" : "outline"} onClick={() => setView("presets")}>
            Saved presets ({presets.length})
          </Button>
          <Button size="sm" variant={view === "slots" ? "default" : "outline"} onClick={() => setView("slots")}>
            Your slots ({charOutfits?.inUse ?? 0}/10)
          </Button>
          <Button size="sm" variant={view === "import" ? "default" : "outline"} onClick={() => setView("import")}>
            <Upload className="size-3.5" /> Import share code
          </Button>
        </div>
        <div className="flex flex-wrap items-center gap-1.5 text-[11px] text-muted-foreground">
          <Badge variant={charOutfits?.over ? "warn" : "outline"}>
            {charOutfits?.inUse ?? 0}/10 in use
          </Badge>
          <Badge variant="good">{charOutfits?.free ?? 0} free</Badge>
          {(stagedAdds.length + stagedClears.length + Object.keys(stagedOE).length) > 0 ? (
            <Badge variant="good">
              {stagedAdds.length} add · {stagedClears.length} clear · {Object.keys(stagedOE).length} custom
            </Badge>
          ) : null}
        </div>
      </div>

      {lastCode ? (
        <div className="grid gap-1.5 rounded-lg border border-good/40 bg-good/10 p-3">
          <div className="flex items-center justify-between gap-2">
            <strong className="text-good">{lastCode.label}</strong>
            <div className="flex gap-1.5">
              <Button size="sm" variant="outline" className="h-7" onClick={async () => {
                try { await navigator.clipboard.writeText(lastCode.code); push("Copied!", "success"); } catch { push("Select & copy manually.", "info"); }
              }}>
                <Copy className="size-3" /> Copy
              </Button>
              <Button size="sm" variant="ghost" className="h-7" onClick={() => setLastCode(null)}>Dismiss</Button>
            </div>
          </div>
          <code className="break-all rounded bg-card px-2 py-1.5 font-mono text-[11px] text-foreground select-all">{lastCode.code}</code>
        </div>
      ) : null}

      {editorError ? <p className="rounded-lg border border-warn/35 bg-warn/10 px-3 py-2 text-warn">{editorError}</p> : null}

      {/* ---------------- SAVED PRESETS (249+ per character) ---------------- */}
      {view === "presets" ? (
        <div className="grid gap-3">
          <div className="flex flex-wrap gap-1.5">
            {([
              ["all", `All (${counts.all})`],
              ["tested", `PS5 tested (${counts.tested})`],
              ["ready", `Ready-made (${counts.ready})`],
              ["story", `Story (${counts.story})`],
              ["addable", `Not owned (${counts.addable})`],
            ] as const).map(([id, label]) => (
              <Button key={id} size="sm" variant={presetFilter === id ? "default" : "outline"} onClick={() => setPresetFilter(id)}>
                {label}
              </Button>
            ))}
          </div>
          <div className="relative">
            <Search className="pointer-events-none absolute top-2.5 left-2.5 size-4 text-muted-foreground" />
            <Input
              placeholder={`Search ${presets.length} saved outfits for ${character} (e.g. Cartel, Police, Beach, Diver)…`}
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              className="h-9 pl-8 text-xs"
            />
          </div>
          {!presets.length ? (
            <p className="py-6 text-center text-muted-foreground">No saved outfit presets were reported for this save.</p>
          ) : (
            <div className="grid max-h-[520px] gap-2.5 overflow-auto pr-1 md:grid-cols-2">
              {filteredPresets.map((p) => {
                const title = p.title || (p.name ? (p.variant ? `${p.name} (${p.variant.replace("_", " ")})` : p.name) : `Outfit ${p.number ?? p.id}`);
                const isAdding = stagedAdds.includes(p.id);
                const placedSlot = stagedPlaces[p.id];
                const placedNum = placedSlot ? slotSummaries.find((s) => s.slot === placedSlot)?.number : null;
                const kits: Array<[string, string]> = (p.garments || []).map((g) => [g.id, g.state]);
                return (
                  <div
                    key={p.id}
                    className={`flex flex-col gap-2 rounded-xl border p-3 ${
                      isAdding ? "border-good/60 bg-good/10" : "border-border bg-surface-2"
                    }`}
                  >
                    <div className="flex items-start justify-between gap-2">
                      <div className="min-w-0">
                        <strong className="block truncate text-sm text-foreground">{title}</strong>
                        <small className="block truncate text-[10px] text-muted-foreground">
                          {p.group || p.src || "Preset"} · {kits.length} piece{kits.length === 1 ? "" : "s"}
                          {p.chapter ? ` · Ch. ${p.chapter}` : ""}
                        </small>
                      </div>
                      <div className="flex shrink-0 flex-wrap justify-end gap-1">
                        {p.tested ? <Badge variant="good">PS5 OK</Badge> : null}
                        {p.story ? <Badge variant="outline">Story</Badge> : null}
                        {p.state === "has" ? <Badge variant="good">In save</Badge> : null}
                        {isAdding ? <Badge variant="good">{placedNum ? `Slot ${placedNum}` : "Staged"}</Badge> : null}
                      </div>
                    </div>

                    {((p.trunkPieces?.length || 0) > 0 || (p.vestPieces?.length || 0) > 0 || p.photoLocked || (p.notes?.length || 0) > 0) ? (
                      <div className="flex flex-wrap gap-1 text-[10px]">
                        {p.trunkPieces?.length ? <Badge variant="warn">Mask/trunk tip</Badge> : null}
                        {p.vestPieces?.length ? <Badge variant="outline">Needs armor vest</Badge> : null}
                        {p.photoLocked ? <Badge variant="warn">Photo locked</Badge> : null}
                        {p.notes?.slice(0, 1).map((n) => <span key={n} className="truncate text-muted-foreground">{n}</span>)}
                      </div>
                    ) : null}

                    <div className="flex flex-wrap items-center gap-1.5">
                      <Button
                        size="sm"
                        variant={isAdding ? "default" : "secondary"}
                        onClick={() => toggleAddPreset(p)}
                      >
                        {isAdding ? <><Check className="size-3.5" /> Staged</> : <><Plus className="size-3.5" /> Add to free slot</>}
                      </Button>
                      {listedWritableSlots.length > 0 ? (
                        <Select
                          value={placedSlot || ""}
                          onChange={(e) => {
                            if (e.target.value) placePresetInSlot(p, e.target.value);
                          }}
                          className="h-8 w-32 text-[11px]"
                        >
                          <option value="">Replace slot…</option>
                          {listedWritableSlots.map((s) => (
                            <option key={s.slot} value={s.slot}>
                              Slot {s.number} {s.empty || s.leftover ? "(free)" : `(${s.labelName || `${s.pieces}p`})`}
                            </option>
                          ))}
                        </Select>
                      ) : null}
                      {kits.length > 0 ? (
                        <Button
                          size="sm"
                          variant="outline"
                          title="Copy SG2 outfit share code"
                          onClick={() => void copyOutfitCode(character, kits, p.label, p.flag || 0, title)}
                        >
                          <Copy className="size-3.5" /> SG2
                        </Button>
                      ) : null}
                    </div>
                  </div>
                );
              })}
              {!filteredPresets.length ? <p className="col-span-full py-6 text-center text-muted-foreground">No outfits match your filter.</p> : null}
            </div>
          )}
        </div>
      ) : null}

      {/* ---------------- YOUR 11 OUTFIT SLOTS ---------------- */}
      {view === "slots" ? (
        <div className="grid gap-2.5">
          {slotSummaries.length === 0 ? (
            <p className="py-6 text-center text-muted-foreground">Could not read saved outfit slots from this save.</p>
          ) : (
            slotSummaries.map((s) => {
              const ed = editorSlots.find((x) => x.slot === s.slot);
              const clearing = stagedClears.includes(s.slot);
              const hasCustomStaged = Boolean(stagedOE[s.slot]);
              const isOpen = expandedSlot === s.slot;
              const kits: Array<[string, string]> = (ed?.kits || s.kits || []).map((k) => [k.id, k.state]);
              const title = s.empty ? "Empty slot" : s.leftover ? "Leftover slot (free)" : (s.labelName || ed?.labelName || "Outfit");
              return (
                <div
                  key={s.slot}
                  className={`grid gap-2 rounded-xl border p-3.5 ${
                    clearing ? "border-danger/50 bg-danger/10" : hasCustomStaged ? "border-good/50 bg-good/10" : "border-border bg-surface-2"
                  }`}
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="min-w-0">
                      <div className="flex flex-wrap items-center gap-1.5">
                        <strong className="text-foreground">Slot {s.number}: {title}</strong>
                        {s.listed === false ? <Badge variant="warn">Hidden (game ignores)</Badge> : null}
                        {s.worn ? <Badge variant="good">Currently worn</Badge> : null}
                        {s.unknown ? <Badge variant="warn">Unknown slot</Badge> : null}
                        {clearing ? <Badge variant="bad">Clearing</Badge> : null}
                        {hasCustomStaged ? <Badge variant="good">Custom code staged</Badge> : null}
                      </div>
                      <small className="font-mono text-[10px] text-muted-foreground">
                        {s.slot} · {s.pieces ?? kits.length} piece{(s.pieces ?? kits.length) === 1 ? "" : "s"} · flag {s.flag ?? 0}
                      </small>
                    </div>
                    <div className="flex flex-wrap gap-1.5">
                      {kits.length > 0 ? (
                        <>
                          <Button size="sm" variant="outline" onClick={() => setExpandedSlot(isOpen ? null : s.slot)}>
                            {isOpen ? "Hide pieces" : "Pieces"}
                          </Button>
                          <Button
                            size="sm"
                            variant="secondary"
                            onClick={() => void copyOutfitCode(character, kits, ed?.label || s.label || GENERIC_LABEL, s.flag || 0, title)}
                          >
                            <Copy className="size-3.5" /> Copy SG2
                          </Button>
                          <Button
                            size="sm"
                            variant="outline"
                            onClick={() => void copyOutfitCode(character, kits, ed?.label || s.label || GENERIC_LABEL, s.flag || 0, title, true)}
                          >
                            SG1
                          </Button>
                          {ed ? (
                            <Button size="sm" variant="outline" onClick={() => exportSlotJson(ed, s)}>
                              <Download className="size-3.5" /> File
                            </Button>
                          ) : null}
                        </>
                      ) : null}
                      {!s.worn && (!s.empty || clearing) ? (
                        <Button size="sm" variant={clearing ? "destructive" : "outline"} onClick={() => toggleClearSlot(s.slot)}>
                          <Trash2 className="size-3.5" /> {clearing ? "Undo clear" : "Clear"}
                        </Button>
                      ) : null}
                    </div>
                  </div>
                  {isOpen && ed?.kits?.length ? (
                    <div className="grid max-h-48 gap-1 overflow-auto rounded-lg border border-border bg-card p-2.5 sm:grid-cols-2">
                      {ed.kits.map((k) => (
                        <div key={k.id} className="flex items-center justify-between gap-2 text-[11px]">
                          <span className="truncate text-foreground">{k.label || k.name || k.id}</span>
                          <code className="shrink-0 text-[10px] text-muted-foreground">{k.id}</code>
                        </div>
                      ))}
                    </div>
                  ) : null}
                </div>
              );
            })
          )}
        </div>
      ) : null}

      {/* ---------------- IMPORT CUSTOM SHARE CODE (SG2 / SG1 / .sgoutfit.json) ---------------- */}
      {view === "import" ? (
        <div className="grid gap-3">
          <div className="grid gap-2 rounded-xl border border-border bg-surface-2 p-3.5">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div>
                <strong className="text-sm text-foreground">Import custom outfit share code</strong>
                <p className="text-[11px] text-muted-foreground">
                  Paste an <code>SG2-L-…</code> / <code>SG2-J-…</code> code, legacy <code>SG1-…</code> code, or upload a <code>.sgoutfit.json</code> file.
                </p>
              </div>
              <div>
                <input
                  ref={fileRef}
                  type="file"
                  accept=".json,.sgoutfit.json"
                  className="hidden"
                  onChange={async (e) => {
                    const f = e.target.files?.[0];
                    if (!f) return;
                    const txt = await f.text();
                    await decodeImport(txt, true);
                    e.target.value = "";
                  }}
                />
                <Button size="sm" variant="outline" onClick={() => fileRef.current?.click()}>
                  <Upload className="size-3.5" /> Load .sgoutfit.json
                </Button>
              </div>
            </div>
            <Textarea
              placeholder="Paste SG2-L-… or SG2-J-… or SG1-… share code (even pasted from Discord with extra text)…"
              value={importText}
              onChange={(e) => setImportText(e.target.value)}
              className="min-h-[72px] font-mono text-xs"
            />
            <div className="flex flex-wrap gap-2">
              <Button size="sm" disabled={!importText.trim() || importBusy} onClick={() => void decodeImport(importText, false)}>
                <Sparkles className="size-3.5" /> {importBusy ? "Decoding…" : "Decode share code"}
              </Button>
              {importText || importedList.length ? (
                <Button size="sm" variant="ghost" onClick={() => { setImportText(""); setImportedList([]); setCheckResult(null); setImportError(""); }}>
                  Clear
                </Button>
              ) : null}
            </div>
            {importError ? <p className="rounded border border-danger/40 bg-danger/10 px-3 py-2 text-danger">{importError}</p> : null}
          </div>

          {activeImported ? (
            <div className="grid gap-3 rounded-xl border border-border bg-surface-2 p-3.5">
              {importedList.length > 1 ? (
                <Select value={String(selectedImportIdx)} onChange={(e) => { setSelectedImportIdx(Number(e.target.value)); setCheckResult(null); }} className="h-8 text-xs">
                  {importedList.map((o, idx) => (
                    <option key={`${o.label}-${idx}`} value={String(idx)}>
                      {o.name || `Outfit ${idx + 1}`} · {o.character} · {o.kits.length} pieces
                    </option>
                  ))}
                </Select>
              ) : null}

              <div className="flex flex-wrap items-start justify-between gap-2">
                <div>
                  <strong className="text-sm text-foreground">{activeImported.name || "Shared outfit"}</strong>
                  <p className="text-[11px] text-muted-foreground">
                    For <strong className="capitalize">{activeImported.character}</strong> · {activeImported.kits.length} piece{activeImported.kits.length === 1 ? "" : "s"} · label <code>{activeImported.label}</code> · flag {activeImported.flag}
                  </p>
                </div>
                <Badge variant={activeImported.character === character ? "good" : "warn"}>
                  {activeImported.character === character ? "Matches tab" : `Will stage on ${activeImported.character}`}
                </Badge>
              </div>

              {activeImportedSlotFit.length > 0 ? (
                <p className="rounded border border-warn/35 bg-warn/10 px-2.5 py-1.5 text-[11px] text-warn">
                  Auto-fit for this save: {activeImportedSlotFit.map((n) => `${n.what} ${n.from} → ${n.to}`).join(" · ")}
                </p>
              ) : null}

              <div className="grid max-h-40 gap-1 overflow-auto rounded-lg border border-border bg-card p-2.5 sm:grid-cols-2">
                {activeImported.kits.map(([g, st]) => (
                  <div key={g} className="flex items-center justify-between gap-2 text-[11px]">
                    <span className="truncate text-foreground">{activeImported.pieces?.[g] || g}</span>
                    <code className="shrink-0 text-[10px] text-muted-foreground">{g}:{st}</code>
                  </div>
                ))}
              </div>

              <div className="flex flex-wrap items-center gap-3">
                <label className="flex items-center gap-2">
                  <span>Destination slot:</span>
                  <Select value={targetSlot} onChange={(e) => { setTargetSlot(e.target.value); setCheckResult(null); }} className="h-8 w-44 text-xs">
                    {listedWritableSlots.map((s) => (
                      <option key={s.slot} value={s.slot}>
                        Slot {s.number} {s.empty || s.leftover ? "(free)" : `(${s.labelName || `${s.pieces}p`})`}
                      </option>
                    ))}
                  </Select>
                </label>
              </div>

              <div className="flex flex-wrap gap-3 text-[11px] text-muted-foreground">
                <label className="flex cursor-pointer items-center gap-1.5">
                  <input type="checkbox" checked={allowUnwritten} onChange={(e) => setAllowUnwritten(e.target.checked)} />
                  <span>Allow unwritten pieces (exp)</span>
                </label>
                <label className="flex cursor-pointer items-center gap-1.5">
                  <input type="checkbox" checked={allowUntested} onChange={(e) => setAllowUntested(e.target.checked)} />
                  <span>Allow untested states (exp)</span>
                </label>
                <label className="flex cursor-pointer items-center gap-1.5">
                  <input type="checkbox" checked={ackUnverified} onChange={(e) => setAckUnverified(e.target.checked)} />
                  <span>Acknowledge unverified labels/states</span>
                </label>
                <label className="flex cursor-pointer items-center gap-1.5">
                  <input type="checkbox" checked={allowSlotClash} onChange={(e) => setAllowSlotClash(e.target.checked)} />
                  <span>Allow slot clash (exp)</span>
                </label>
              </div>

              <div className="flex flex-wrap gap-2">
                <Button size="sm" variant="outline" disabled={importBusy || !targetSlot} onClick={() => void checkImportedOutfit()}>
                  Check against save
                </Button>
                <Button size="sm" disabled={!targetSlot || Boolean(checkResult?.refused)} onClick={stageImportedOutfit}>
                  <CheckCircle2 className="size-3.5" /> Stage into slot
                </Button>
              </div>

              {checkResult ? (
                checkResult.refused ? (
                  <div className="flex items-start gap-2 rounded-lg border border-danger/40 bg-danger/10 p-3 text-danger">
                    <AlertTriangle className="mt-0.5 size-4 shrink-0" />
                    <div>
                      <strong>Refused: {checkResult.refused}</strong>
                      {checkResult.detail ? <p className="mt-0.5 text-[11px]">{checkResult.detail}</p> : null}
                    </div>
                  </div>
                ) : (
                  <div className="grid gap-1.5 rounded-lg border border-good/40 bg-good/10 p-3 text-good">
                    <strong className="flex items-center gap-1.5"><CheckCircle2 className="size-4" /> Compatible with this save</strong>
                    {checkResult.problems?.length ? (
                      <ul className="list-disc pl-4 text-[11px] text-warn">
                        {checkResult.problems.map((p, i) => (
                          <li key={i}>{p.code || p.kind}: {p.detail || p.field || ""}</li>
                        ))}
                      </ul>
                    ) : (
                      <p className="text-[11px]">No warnings reported — safe to stage into this slot.</p>
                    )}
                  </div>
                )
              ) : null}
            </div>
          ) : null}
        </div>
      ) : null}
    </div>
  );
}
