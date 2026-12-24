import { useEffect, useMemo, useState } from "react";
import { Copy, RotateCcw, Search, Sparkles, Trash2, UserRoundCheck } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input, Select, Textarea } from "@/components/ui/input";
import { useToast } from "@/components/ui/toast";
import { apiJson, friendlyError } from "@/lib/garage-api";
import { charAvatarUrl } from "@/lib/sg-art";
import type { StagedEdits } from "./MoneyAndCombat";
import { OutfitsAndCodesPanel } from "./OutfitsAndCodes";
import { Wardrobe3DHost } from "./ViewerHosts";

type BodyCodeApi = {
  make: (body: { who?: number | null; shape?: Record<string, string>; name?: string }, table: SliderDef[]) => string;
  makeSG: (shape: Record<string, string>, table: SliderDef[]) => string;
  read: (text: string, table: SliderDef[]) => {
    error?: string;
    kind?: "sg" | "ax";
    who?: number | null;
    name?: string;
    shape?: Record<string, string>;
    kits?: string[];
  };
  convert: (text: string, table: SliderDef[]) => {
    error?: string;
    kind?: "sg" | "ax";
    who?: number | null;
    name?: string;
    shape?: Record<string, string>;
    axCode?: string;
    sgCode?: string;
  };
};

function getBodyCode(): BodyCodeApi | null {
  const w = window as unknown as { SaveBenchBodyCode?: BodyCodeApi; BodyCode?: BodyCodeApi };
  return w.SaveBenchBodyCode || w.BodyCode || null;
}

const BODY_CODE_ERRORS: Record<string, string> = {
  none: "No SGBODY1- or AXBODY1- code found in that text.",
  bad: "That code is malformed or incomplete.",
  typo: "Checksum mismatch — check for a missing or mistyped character.",
  newer: "That code uses a slider value or version newer than this table.",
};

const FURSUIT_HEADS = [
  { kit: "b6f2da7a", label: "Mascot head (painted, 1 tint)" },
  { kit: "c69879c5", label: "Chase head (painted, 1 tint)" },
  { kit: "86d1eaad", label: "Zoned head (3 tints, untested)" },
];
const FURSUIT_HEAD_STATES = [
  "44e21c90", "6d70155c", "773228e0", "c7ed4a55", "d9e5ee46",
  "56b0e7de", "4020babe", "910fdc9b", "04400361",
];
const BASE_WEAR_STATE = "44e21c90";

type NpcOfferItem = { hash: string; label: string };
type SliderDef = { id: string; name: string; opts: Array<[number, string]> };
type NpcPreset = {
  id: string;
  name?: string;
  label?: string;
  about?: string;
  model?: string;
  src?: string;
  gen?: boolean;
  cw?: boolean;
  whole?: boolean;
  kind?: string;
  faceOnly?: boolean;
  confirmed?: boolean;
  tested?: boolean;
  players?: boolean;
  playersLabel?: string;
  skinUnsure?: boolean;
  ownSkin?: boolean;
  note?: string;
  redraw?: boolean;
  addPieces?: { label?: string; note?: string } | boolean;
  kits?: Record<string, number>;
  parts?: string[];
  outfit?: unknown;
  outfits?: number;
  wears?: unknown[];
};
type ItemsPayload = {
  characters?: Array<{ key: string; name: string; have?: string[]; items?: number; problem?: string | null }>;
  eyeColour?: Record<string, { on?: boolean; current?: string | null; currentLabel?: string | null; offer?: NpcOfferItem[] }>;
  npcWear?: Record<string, { on?: boolean; worn?: string[]; free?: number | null; cap?: number; offer?: NpcOfferItem[] }>;
  fursuit?: { on?: boolean; problem?: string | null; parts?: Record<string, { kit?: string; state?: string; rows?: number[] | null }> } | null;
  barber?: {
    characters?: Record<string, Record<string, unknown>>;
    offer?: Record<string, Record<string, Array<{ id: string; name?: string; label?: string }>>>;
  } | null;
  nails?: {
    characters?: Record<string, { problem?: string | null; kinds?: Record<string, { applied?: string | null; count?: number; rows?: Array<{ id: string; name?: string | null; applied?: boolean }> }> }>;
  } | null;
  tattoos?: {
    characters?: Record<string, { owned?: string[]; worn?: string[]; lookKits?: number; problem?: string | null }>;
    offer?: Record<string, Array<{ id: string; name?: string; label?: string; style?: string }>>;
    seenMost?: number;
    kitsMost?: number;
  } | null;
  charLooks?: {
    characters?: Record<string, { now?: string | null; own?: string | null; shape?: Record<string, string>; shapeAny?: boolean; problem?: string | null; cacheMissing?: boolean }>;
    presets?: Record<string, NpcPreset[]> | NpcPreset[];
    sliders?: SliderDef[];
  } | null;
  outfits?: {
    characters?: Array<{
      key: string;
      name: string;
      problem?: string | null;
      problemDetail?: string | null;
      free?: number | null;
      empty?: number | null;
      inUse?: number | null;
      over?: boolean | null;
      leftovers?: number | null;
      outfitSlots?: Array<{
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
      }> | null;
      outfits?: Array<{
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
        garments?: Array<{ id: string; state: string; catalog?: boolean; owned?: boolean | null; n?: string | null }>;
      }>;
    }>;
    problem?: string | null;
  } | null;
};

type RawCatalogItem = {
  id?: string;
  t?: string;
  k?: string;
  c?: string;
  cat?: string;
  tg?: string[];
  s?: string;
};
type CatalogPayload = {
  items?: RawCatalogItem[];
  labels?: Record<string, [string, ...unknown[]]>;
  types?: Record<string, string>;
};

function asList(val: unknown): Array<Record<string, unknown>> {
  if (Array.isArray(val)) return val as Array<Record<string, unknown>>;
  if (val && typeof val === "object") {
    return Object.entries(val as Record<string, unknown>).map(([k, v]) =>
      v && typeof v === "object" ? { id: k, ...(v as Record<string, unknown>) } : { id: k, name: String(v) },
    );
  }
  return [];
}

function presetsForChar(raw: unknown, who: "lucia" | "jason"): NpcPreset[] {
  if (!raw) return [];
  if (Array.isArray(raw)) return raw as NpcPreset[];
  if (typeof raw === "object") {
    const list = (raw as Record<string, unknown>)[who];
    return Array.isArray(list) ? (list as NpcPreset[]) : [];
  }
  return [];
}

export function BodySlidersSection({
  slot,
  edits,
  onStage,
}: {
  slot: string;
  edits: StagedEdits;
  onStage: (next: StagedEdits) => void;
}) {
  const { push } = useToast();
  const [character, setCharacter] = useState<"lucia" | "jason">("lucia");
  const [itemsData, setItemsData] = useState<ItemsPayload | null>(null);
  const [nowLooks, setNowLooks] = useState<Record<string, { shape?: Record<string, string>; shapeAny?: boolean; now?: string | null }>>({});
  const [error, setError] = useState("");
  const [codeInput, setCodeInput] = useState("");
  const [codePreview, setCodePreview] = useState<{ kind: string; sgCode?: string; axCode?: string; count: number; name?: string; error?: string } | null>(null);
  const [show3d, setShow3d] = useState(false);

  useEffect(() => {
    let alive = true;
    Promise.all([
      apiJson<ItemsPayload>(`/api/items?file=${encodeURIComponent(slot)}`),
      apiJson<{ characters?: Record<string, { shape?: Record<string, string>; shapeAny?: boolean; now?: string | null }> }>(`/api/charlooks/now?file=${encodeURIComponent(slot)}`).catch(() => ({ characters: {} })),
    ])
      .then(([items, now]) => {
        if (!alive) return;
        setItemsData(items);
        setNowLooks(now.characters || {});
        setError("");
      })
      .catch((r) => { if (alive) setError(friendlyError(r).text); });
    return () => { alive = false; };
  }, [slot]);

  const sliders = itemsData?.charLooks?.sliders || [];
  const currentShape = nowLooks[character]?.shape || itemsData?.charLooks?.characters?.[character]?.shape || {};
  const stagedLooks = (edits.charLooks || {}) as Record<string, unknown>;
  const stagedChar = (stagedLooks[character] && typeof stagedLooks[character] === "object"
    ? (stagedLooks[character] as { shape?: Record<string, string>; resetShape?: boolean })
    : {});
  const stagedShape = stagedChar.shape || {};

  const setSlider = (sliderId: string, kitHash: string) => {
    const prevChar = stagedLooks[character] && typeof stagedLooks[character] === "object"
      ? { ...(stagedLooks[character] as Record<string, unknown>) }
      : {};
    delete prevChar.resetShape;
    // Never combine shape sliders with restore (backend refuses that)
    delete prevChar.restore;
    const nextShape = { ...stagedShape, [sliderId]: kitHash };
    onStage({
      ...edits,
      charLooks: {
        ...stagedLooks,
        experimental: true,
        [character]: {
          ...prevChar,
          shape: nextShape,
        },
      },
    });
  };

  const resetAllSliders = () => {
    onStage({
      ...edits,
      charLooks: { ...stagedLooks, experimental: true, [character]: { resetShape: true } },
    });
    push(`Staged body slider reset for ${character}.`, "info");
  };

  const copyCode = async (format: "sg" | "ax" = "sg") => {
    const api = getBodyCode();
    if (!api) {
      push("Body code encoder script is not loaded yet — reload the page.", "error");
      return;
    }
    const merged: Record<string, string> = { ...currentShape, ...stagedShape };
    const cleanShape: Record<string, string> = {};
    for (const [k, v] of Object.entries(merged)) {
      if (v) cleanShape[k] = v;
    }
    if (!Object.keys(cleanShape).length) {
      push("Move at least one slider before copying a body code.", "warn");
      return;
    }
    const code = format === "sg"
      ? api.makeSG(cleanShape, sliders)
      : api.make({ who: character === "lucia" ? 0 : 1, shape: cleanShape }, sliders);
    if (!code) {
      push(`Could not encode ${format.toUpperCase()}BODY1 code from these slider values.`, "error");
      return;
    }
    const other = format === "sg"
      ? api.make({ who: character === "lucia" ? 0 : 1, shape: cleanShape }, sliders)
      : api.makeSG(cleanShape, sliders);
    setCodePreview({
      kind: format,
      sgCode: format === "sg" ? code : other || undefined,
      axCode: format === "ax" ? code : other || undefined,
      count: Object.keys(cleanShape).length,
    });
    try {
      await navigator.clipboard.writeText(code);
      push(`Copied ${format === "sg" ? "SGBODY1" : "AXBODY1"} body share code.`, "success");
    } catch {
      setCodeInput(code);
      push("Clipboard blocked — code placed in the box below.", "info");
    }
  };

  const pasteCode = () => {
    const api = getBodyCode();
    if (!api) {
      push("Body code decoder script is not loaded yet — reload the page.", "error");
      return;
    }
    const converted = api.convert(codeInput.trim(), sliders);
    if (converted.error || !converted.shape || !Object.keys(converted.shape).length) {
      const msg = (converted.error && BODY_CODE_ERRORS[converted.error]) || "Could not parse that SGBODY1- or AXBODY1- code.";
      setCodePreview({ kind: "error", count: 0, error: msg });
      push(msg, "error");
      return;
    }
    const prevChar = stagedLooks[character] && typeof stagedLooks[character] === "object"
      ? { ...(stagedLooks[character] as Record<string, unknown>) }
      : {};
    delete prevChar.resetShape;
    delete prevChar.restore;
    setCodePreview({
      kind: converted.kind || "sg",
      sgCode: converted.sgCode || undefined,
      axCode: converted.axCode || undefined,
      count: Object.keys(converted.shape).length,
      name: converted.name || undefined,
    });
    onStage({
      ...edits,
      charLooks: {
        ...stagedLooks,
        experimental: true,
        [character]: { ...prevChar, shape: converted.shape },
      },
    });
    push(
      `Imported ${converted.kind === "ax" ? "AXBODY1" : "SGBODY1"} code (${Object.keys(converted.shape).length} sliders) for ${character}.`,
      "success",
    );
  };

  if (error) return <p className="rounded-lg border border-warn/35 bg-warn/10 px-3 py-2 text-xs text-warn">{error}</p>;
  if (!itemsData) return <p className="text-xs text-muted-foreground">Loading body sliders…</p>;

  return (
    <div className="grid gap-4 text-xs">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex flex-wrap items-center gap-2">
          <Button size="sm" variant={character === "lucia" ? "default" : "outline"} onClick={() => setCharacter("lucia")}>
            <img src={charAvatarUrl("lucia")} alt="" className="size-4 rounded-full object-cover" /> Lucia
          </Button>
          <Button size="sm" variant={character === "jason" ? "default" : "outline"} onClick={() => setCharacter("jason")}>
            <img src={charAvatarUrl("jason")} alt="" className="size-4 rounded-full object-cover" /> Jason
          </Button>
          <Badge variant="outline">Look now: {nowLooks[character]?.now || itemsData.charLooks?.characters?.[character]?.now || "own"}</Badge>
        </div>
        <div className="flex flex-wrap gap-2">
          <Button size="sm" variant="outline" onClick={() => void copyCode("sg")}><Copy className="size-3.5" /> Copy SGBODY1</Button>
          <Button size="sm" variant="outline" onClick={() => void copyCode("ax")}><Copy className="size-3.5" /> Copy AXBODY1</Button>
          <Button size="sm" variant="outline" onClick={resetAllSliders}><RotateCcw className="size-3.5" /> Reset sliders</Button>
          <Button size="sm" variant="secondary" onClick={() => setShow3d((v) => !v)}><Sparkles className="size-3.5" /> {show3d ? "Hide 3D" : "Preview 3D"}</Button>
        </div>
      </div>

      {show3d ? <Wardrobe3DHost slot={slot} character={character} /> : null}
      {stagedChar.resetShape ? (
        <div className="rounded-lg border border-warn/40 bg-warn/10 px-3 py-2 text-warn">
          Reset all body sliders is staged for {character}. Click Apply edits to write it.
        </div>
      ) : null}

      <div className="grid gap-3 md:grid-cols-2">
        {sliders.map((sl) => {
          const opts = Array.isArray(sl.opts) ? sl.opts : [];
          if (!opts.length) return null;
          const activeHash = stagedShape[sl.id] ?? currentShape[sl.id] ?? "";
          const foundIdx = opts.findIndex(([, h]) => h === activeHash);
          const idx = foundIdx >= 0 ? foundIdx : Math.floor(opts.length / 2);
          const isStaged = Object.prototype.hasOwnProperty.call(stagedShape, sl.id);
          const currentLabel = activeHash && foundIdx >= 0 ? String(opts[foundIdx][0]) : "Default";
          return (
            <div key={sl.id} className={`grid gap-2 rounded-lg border p-3.5 ${isStaged ? "border-good/50 bg-good/5" : "border-border bg-surface-2"}`}>
              <div className="flex items-center justify-between gap-2">
                <strong className="text-foreground">{sl.name}</strong>
                <div className="flex items-center gap-1.5">
                  <Badge variant={isStaged ? "good" : "outline"}>{currentLabel}</Badge>
                  {activeHash ? <code className="text-[10px] text-muted-foreground">{activeHash}</code> : null}
                </div>
              </div>
              <input
                type="range"
                min={0}
                max={Math.max(0, opts.length - 1)}
                step={1}
                value={idx}
                onChange={(e) => {
                  const chosen = opts[Number(e.target.value)];
                  if (chosen) setSlider(sl.id, chosen[1]);
                }}
                className="w-full accent-emerald-400"
              />
              <div className="flex justify-between text-[10px] text-muted-foreground">
                <span>{String(opts[0][0])}</span>
                <span>{String(opts[opts.length - 1][0])}</span>
              </div>
              <Select value={activeHash} onChange={(e) => setSlider(sl.id, e.target.value)} className="h-7 text-[11px]">
                <option value="">Default (remove slider)</option>
                {opts.map(([val, hash]) => <option key={hash} value={hash}>{val} ({hash})</option>)}
              </Select>
            </div>
          );
        })}
      </div>

      <div className="grid gap-2.5 rounded-lg border border-border bg-surface-2 p-3.5">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <strong className="text-foreground">Body slider share codes</strong>
            <p className="text-[11px] text-muted-foreground">
              Supports Save Garage <code>SGBODY1-…</code> and Astra XO <code>AXBODY1-…</code> codes with auto-conversion.
            </p>
          </div>
        </div>
        <div className="flex flex-wrap gap-2">
          <Input placeholder="Paste SGBODY1-… or AXBODY1-… code to import…" value={codeInput} onChange={(e) => setCodeInput(e.target.value)} className="h-8 flex-1 font-mono text-xs" />
          <Button size="sm" variant="secondary" disabled={!codeInput.trim()} onClick={pasteCode}>Import code</Button>
        </div>
        {codePreview ? (
          codePreview.error ? (
            <p className="rounded border border-danger/40 bg-danger/10 px-2.5 py-1.5 text-[11px] text-danger">{codePreview.error}</p>
          ) : (
            <div className="grid gap-1.5 rounded border border-good/40 bg-good/10 p-2.5 text-[11px]">
              <strong className="text-good">
                {codePreview.count} slider{codePreview.count === 1 ? "" : "s"}
                {codePreview.name ? ` · ${codePreview.name}` : ""}
              </strong>
              {codePreview.sgCode ? <code className="break-all font-mono text-[10px] text-foreground select-all">{codePreview.sgCode}</code> : null}
              {codePreview.axCode ? <code className="break-all font-mono text-[10px] text-muted-foreground select-all">{codePreview.axCode}</code> : null}
            </div>
          )
        ) : null}
      </div>
    </div>
  );
}

export function NpcSwapSection({
  slot,
  edits,
  onStage,
}: {
  slot: string;
  edits: StagedEdits;
  onStage: (next: StagedEdits) => void;
}) {
  const { push } = useToast();
  const [character, setCharacter] = useState<"lucia" | "jason">("lucia");
  const [itemsData, setItemsData] = useState<ItemsPayload | null>(null);
  const [genPresets, setGenPresets] = useState<Record<string, NpcPreset[]>>({});
  const [group, setGroup] = useState<"all" | "featured" | "cast" | "people" | "story">("all");
  const [search, setSearch] = useState("");
  const [swapParts, setSwapParts] = useState<string[]>(["face", "hair", "body", "outfit"]);
  const [ownSkin, setOwnSkin] = useState(false);
  const [omitMandyDecals, setOmitMandyDecals] = useState(false);
  const [redrawZone1, setRedrawZone1] = useState(false);
  const [addPieces, setAddPieces] = useState(false);
  const [hashInput, setHashInput] = useState("");
  const [hashResult, setHashResult] = useState<unknown>(null);
  const [customText, setCustomText] = useState("");
  const [customLooks, setCustomLooks] = useState<NpcPreset[]>([]);
  const [checkOut, setCheckOut] = useState<{ characters?: Record<string, { can?: boolean; records?: unknown }> } | null>(null);
  const [show3d, setShow3d] = useState(false);

  useEffect(() => {
    let alive = true;
    Promise.all([
      apiJson<ItemsPayload>(`/api/items?file=${encodeURIComponent(slot)}`),
      apiJson<Record<string, NpcPreset[]>>("/api/charlooks/presets").catch(() => ({})),
    ]).then(([items, pr]) => {
      if (!alive) return;
      setItemsData(items);
      setGenPresets(pr || {});
    }).catch((r) => { if (alive) push(friendlyError(r).text, "error"); });
    return () => { alive = false; };
  }, [slot, push]);

  const featured = useMemo(() => presetsForChar(itemsData?.charLooks?.presets, character), [itemsData, character]);
  const generated = useMemo(() => presetsForChar(genPresets, character), [genPresets, character]);

  const allPresets = useMemo(() => {
    const seen = new Set<string>();
    const out: Array<NpcPreset & { _featured?: boolean }> = [];
    for (const p of featured) {
      if (!p?.id || seen.has(p.id)) continue;
      seen.add(p.id);
      out.push({ ...p, _featured: true });
    }
    for (const p of generated) {
      if (!p?.id || seen.has(p.id)) continue;
      seen.add(p.id);
      out.push(p);
    }
    return out;
  }, [featured, generated]);

  const counts = useMemo(() => ({
    all: allPresets.length,
    featured: allPresets.filter((p) => p._featured && p.src !== "story").length,
    cast: allPresets.filter((p) => p.kind === "cast").length,
    people: allPresets.filter((p) => p.kind === "people").length,
    story: allPresets.filter((p) => p.src === "story").length,
  }), [allPresets]);

  const filtered = useMemo(() => {
    const q = search.trim().toLocaleLowerCase();
    return allPresets.filter((p) => {
      if (group === "featured" && !(p._featured && p.src !== "story")) return false;
      if (group === "cast" && p.kind !== "cast") return false;
      if (group === "people" && p.kind !== "people") return false;
      if (group === "story" && p.src !== "story") return false;
      if (!q) return true;
      return `${p.name || ""} ${p.id} ${p.model || ""} ${p.about || ""}`.toLocaleLowerCase().includes(q);
    }).slice(0, 96);
  }, [allPresets, group, search]);

  const stagedLooks = (edits.charLooks || {}) as Record<string, unknown>;
  const activeStaged = stagedLooks[character] as { preset?: string; restore?: unknown } | undefined;
  const currentLook = itemsData?.charLooks?.characters?.[character];

  const togglePart = (part: string) => {
    setSwapParts((prev) => (prev.includes(part) ? prev.filter((x) => x !== part) : [...prev, part]));
  };

  const buildLookParts = (preset: NpcPreset, selected: string[]) => {
    if (preset.whole) return ["face", "hair", "body", "outfit"];
    const canOutfit = Boolean(preset.cw || preset.confirmed || preset.src === "save" || preset.src === "community");
    const allowed = selected.filter((pt) => {
      if (pt === "outfit") return canOutfit;
      if (preset.parts && preset.parts.length) return preset.parts.includes(pt);
      return true;
    });
    if (allowed.length) return allowed;
    return canOutfit ? ["face", "hair", "body", "outfit"] : ["face", "hair", "body"];
  };

  const stagePreset = (
    preset: NpcPreset,
    overrides?: { parts?: string[]; ownSkin?: boolean; omitMandy?: boolean; redraw?: boolean; addPieces?: boolean },
  ) => {
    const prevChar = stagedLooks[character] && typeof stagedLooks[character] === "object"
      ? (stagedLooks[character] as Record<string, unknown>)
      : {};
    // Preserve any staged body sliders when swapping NPC look (matches Save Garage app.js).
    const keptShape = prevChar.shape && typeof prevChar.shape === "object" ? prevChar.shape : undefined;
    const parts = buildLookParts(preset, overrides?.parts ?? swapParts);
    // CRITICAL 1-to-1 rule with Save Garage charlooks.py:
    // NEVER default ownSkin=true on confirmed/CW/save/community looks (it strips their skin & kits!).
    const useOwnSkin = Boolean((overrides?.ownSkin ?? ownSkin) && preset.ownSkin === true && !preset.confirmed && !preset.cw);
    const useOmitMandy = Boolean((overrides?.omitMandy ?? omitMandyDecals) && character === "lucia" && preset.id === "mandy" && parts.includes("face"));
    const useRedraw = Boolean((overrides?.redraw ?? redrawZone1) && preset.redraw === true);
    const useAddPieces = Boolean((overrides?.addPieces ?? addPieces) && preset.addPieces);

    const payload: Record<string, unknown> = {
      preset: preset.id,
      parts,
      ...(useOwnSkin ? { ownSkin: true } : {}),
      ...(useOmitMandy ? { omitMandyDecals: true } : {}),
      ...(useRedraw ? { redraw: true } : {}),
      ...(useAddPieces ? { addPieces: true } : {}),
      ...(keptShape ? { shape: keptShape } : {}),
    };
    onStage({
      ...edits,
      charLooks: { ...stagedLooks, experimental: true, [character]: payload },
    });
    push(
      `Staged ${preset.name || preset.id} (${parts.join(", ")}${useOwnSkin ? ", own skin" : ""}) for ${character}.`,
      "success",
    );
  };

  const stageRestoreOwn = async () => {
    try {
      const res = await apiJson<{ characters?: Record<string, { can?: boolean; records?: Record<string, unknown>; size?: number; worn?: unknown; barber?: unknown; whole?: unknown; hashes?: unknown }> }>(
        "/api/charlooks/check",
        { body: { file: slot } },
      );
      setCheckOut(res);
      const ch = res?.characters?.[character];
      if (ch?.records) {
        const restore: Record<string, unknown> = { records: ch.records };
        if (ch.size != null) restore.size = ch.size;
        if (ch.worn != null) restore.worn = ch.worn;
        if (ch.barber != null) restore.barber = ch.barber;
        if (ch.whole != null) restore.whole = ch.whole;
        if (ch.hashes != null) restore.hashes = ch.hashes;
        onStage({
          ...edits,
          charLooks: { ...stagedLooks, experimental: true, [character]: { restore } },
        });
        push(`Staged restoring ${character}'s own look.`, "success");
      } else {
        push(`No kept own-look backup found for ${character} yet.`, "warn");
      }
    } catch (reason) {
      push(friendlyError(reason).text, "error");
    }
  };

  return (
    <div className="grid gap-4 text-xs">
      {/* Header row matching Save Garage */}
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex flex-wrap items-center gap-2">
          <Button size="sm" variant={character === "lucia" ? "default" : "outline"} onClick={() => setCharacter("lucia")}>
            <img src={charAvatarUrl("lucia")} alt="" className="size-4 rounded-full object-cover" /> Lucia
          </Button>
          <Button size="sm" variant={character === "jason" ? "default" : "outline"} onClick={() => setCharacter("jason")}>
            <img src={charAvatarUrl("jason")} alt="" className="size-4 rounded-full object-cover" /> Jason
          </Button>
          <Badge variant="good">Now: {currentLook?.now || "own"}</Badge>
          <Badge variant="outline">{allPresets.length.toLocaleString()} NPCs loaded</Badge>
        </div>
        <div className="flex flex-wrap gap-2">
          <Button size="sm" variant="outline" onClick={() => void stageRestoreOwn()}>
            <UserRoundCheck className="size-3.5" /> Restore own look
          </Button>
          <Button
            size="sm"
            variant="outline"
            onClick={() => {
              onStage({ ...edits, lookPiercings: { ...(edits.lookPiercings || {}), experimental: true, [character]: true } });
              push(`Staged removing look piercings for ${character}.`, "info");
            }}
          >
            Remove piercings
          </Button>
          <Button size="sm" variant="secondary" onClick={() => setShow3d((v) => !v)}>
            <Sparkles className="size-3.5" /> {show3d ? "Hide 3D" : "Open 3D"}
          </Button>
        </div>
      </div>

      {/* Swap parts selector (1-to-1 with Save Garage charlooks.py) */}
      <div className="flex flex-wrap items-center gap-3 rounded-lg border border-border bg-surface-2 px-3.5 py-2.5">
        <strong className="text-foreground">What to change:</strong>
        {(["face", "hair", "body", "outfit"] as const).map((pt) => (
          <label key={pt} className="flex cursor-pointer items-center gap-1.5 capitalize">
            <input
              type="checkbox"
              checked={swapParts.includes(pt)}
              onChange={() => {
                togglePart(pt);
              }}
            />
            <span>{pt === "outfit" ? "Outfit (confirmed looks)" : pt}</span>
          </label>
        ))}
        <span className="text-border">|</span>
        <label className="flex cursor-pointer items-center gap-1.5" title="Off by default so confirmed looks like Vicki keep their real skin and textures">
          <input type="checkbox" checked={ownSkin} onChange={(e) => setOwnSkin(e.target.checked)} />
          <span>Keep own skin (unsure looks)</span>
        </label>
        <label className="flex cursor-pointer items-center gap-1.5">
          <input type="checkbox" checked={omitMandyDecals} onChange={(e) => setOmitMandyDecals(e.target.checked)} />
          <span>Omit Mandy hand mark</span>
        </label>
        <label className="flex cursor-pointer items-center gap-1.5">
          <input type="checkbox" checked={redrawZone1} onChange={(e) => setRedrawZone1(e.target.checked)} />
          <span>First-zone redraw (exp)</span>
        </label>
        <label className="flex cursor-pointer items-center gap-1.5">
          <input type="checkbox" checked={addPieces} onChange={(e) => setAddPieces(e.target.checked)} />
          <span>Add recipe pieces</span>
        </label>
      </div>

      {show3d ? <Wardrobe3DHost slot={slot} character={character} /> : null}
      {checkOut ? <pre className="max-h-36 overflow-auto rounded border border-border bg-surface-2 p-2.5 text-[11px]">{JSON.stringify(checkOut, null, 2)}</pre> : null}

      {/* Filter pills + search */}
      <div className="flex flex-wrap items-center gap-1.5">
        {([
          ["all", `All (${counts.all})`],
          ["featured", `Featured (${counts.featured})`],
          ["cast", `Cast (${counts.cast})`],
          ["people", `People (${counts.people})`],
          ["story", `Story (${counts.story})`],
        ] as const).map(([id, label]) => (
          <Button key={id} size="sm" variant={group === id ? "default" : "outline"} onClick={() => setGroup(id)}>
            {label}
          </Button>
        ))}
      </div>

      <div className="relative">
        <Search className="pointer-events-none absolute top-2.5 left-2.5 size-4 text-muted-foreground" />
        <Input
          placeholder={`Search ${allPresets.length} NPCs by name, model (e.g. cs_mandy), or ID…`}
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          className="h-9 pl-8 text-xs"
        />
      </div>

      {/* NPC grid */}
      <div className="grid max-h-[540px] gap-2.5 overflow-auto pr-1 sm:grid-cols-2 lg:grid-cols-3">
        {filtered.map((p) => {
          const active = activeStaged?.preset === p.id;
          const isNow = currentLook?.now === p.id;
          const displayName = p.name || p.label || p.id;
          const initial = displayName.trim().slice(0, 2).toUpperCase();
          const kitsLabel = p.kits
            ? Object.entries(p.kits).filter(([, n]) => n > 0).map(([k, n]) => `${k}:${n}`).join(" · ")
            : "";

          return (
            <button
              key={p.id}
              type="button"
              onClick={() => stagePreset(p)}
              className={`flex flex-col gap-2 rounded-xl border p-3 text-left transition-colors ${
                active
                  ? "border-good/60 bg-good/10"
                  : isNow
                    ? "border-ring bg-surface-3"
                    : "border-border bg-surface-2 hover:border-muted-foreground/50 hover:bg-surface-3/70"
              }`}
            >
              <div className="flex items-start gap-2.5">
                <span className="grid size-9 shrink-0 place-items-center rounded-lg border border-border bg-card font-mono text-[11px] font-bold text-foreground">
                  {initial}
                </span>
                <div className="min-w-0 flex-1">
                  <strong className="block truncate text-sm text-foreground">{displayName}</strong>
                  <small className="block truncate font-mono text-[10px] text-muted-foreground">{p.model || p.id}</small>
                </div>
              </div>
              {p.about ? <p className="line-clamp-1 text-[11px] text-muted-foreground">{p.about}</p> : null}
              <div className="flex flex-wrap items-center gap-1">
                {active ? <Badge variant="good">Staged</Badge> : null}
                {isNow ? <Badge variant="good">Wearing</Badge> : null}
                {p.confirmed ? <Badge variant="good">PS5 OK</Badge> : null}
                {p.players ? <Badge variant="good">{p.playersLabel || "Confirmed"}</Badge> : null}
                {p.cw ? <Badge variant="outline">Full look + outfit</Badge> : null}
                {p._featured && !p.confirmed ? <Badge variant="outline">{p.src === "story" ? "Story" : "Featured"}</Badge> : null}
                {p.kind ? <Badge variant="outline">{p.kind}</Badge> : null}
                {p.faceOnly ? <Badge variant="warn">Face only</Badge> : null}
                {kitsLabel ? <span className="ml-auto font-mono text-[10px] text-muted-foreground">{kitsLabel}</span> : null}
              </div>
            </button>
          );
        })}
      </div>
      {allPresets.length > 96 && filtered.length === 96 ? (
        <p className="text-center text-[11px] text-muted-foreground">Showing first 96 matches — type in the search box to find any NPC.</p>
      ) : null}

      <div className="grid gap-3 md:grid-cols-2">
        <div className="grid gap-2 rounded-lg border border-border bg-surface-2 p-3">
          <strong className="text-foreground">Lookup custom hash</strong>
          <div className="flex gap-2">
            <Input placeholder="8-hex hash…" value={hashInput} onChange={(e) => setHashInput(e.target.value)} className="h-8 font-mono text-xs" />
            <Button
              size="sm"
              variant="secondary"
              disabled={!hashInput.trim()}
              onClick={async () => {
                try {
                  setHashResult(await apiJson<unknown>(`/api/charlooks/hash?hash=${encodeURIComponent(hashInput.trim())}`));
                } catch (reason) {
                  push(friendlyError(reason).text, "error");
                }
              }}
            >
              Check
            </Button>
          </div>
          {hashResult ? <pre className="max-h-28 overflow-auto rounded bg-card p-2 text-[10px]">{JSON.stringify(hashResult, null, 2)}</pre> : null}
        </div>
        <div className="grid gap-2 rounded-lg border border-border bg-surface-2 p-3">
          <strong className="text-foreground">Add custom character look (Kerosene — persistent)</strong>
          <Textarea placeholder="Paste Kerosene custom character INI or JSON…" value={customText} onChange={(e) => setCustomText(e.target.value)} className="min-h-[64px]" />
          <Button
            size="sm"
            className="w-fit"
            disabled={!customText.trim()}
            onClick={async () => {
              try {
                const res = await apiJson<{ refused?: string; detail?: string; looks?: NpcPreset[] }>("/api/charlooks/custom", { body: { who: character, text: customText } });
                if (res.refused) {
                  push(`${res.refused}${res.detail ? `: ${res.detail}` : ""}`, "error");
                  return;
                }
                if (Array.isArray(res.looks)) setCustomLooks(res.looks);
                setCustomText("");
                setCheckOut(res as { characters?: Record<string, { can?: boolean; records?: unknown }> });
                const refreshed = await apiJson<Record<string, NpcPreset[]>>("/api/charlooks/presets").catch(() => null);
                if (refreshed) setGenPresets(refreshed);
                push("Saved custom look across restarts.", "success");
              } catch (reason) {
                push(friendlyError(reason).text, "error");
              }
            }}
          >
            Validate &amp; save look
          </Button>
          {customLooks.length > 0 ? (
            <div className="grid gap-1 pt-1">
              <small className="text-[10px] text-muted-foreground">Saved custom looks ({customLooks.length})</small>
              {customLooks.map((lk) => (
                <div key={lk.id} className="flex items-center justify-between gap-2 rounded border border-border bg-card px-2 py-1 text-[11px]">
                  <span className="truncate">{lk.name || lk.id}</span>
                  <Button
                    size="sm"
                    variant="ghost"
                    className="h-6 px-1.5"
                    onClick={async () => {
                      try {
                        const res = await apiJson<{ looks?: NpcPreset[] }>("/api/charlooks/custom", { body: { remove: lk.id } });
                        setCustomLooks(Array.isArray(res.looks) ? res.looks : []);
                        const refreshed = await apiJson<Record<string, NpcPreset[]>>("/api/charlooks/presets").catch(() => null);
                        if (refreshed) setGenPresets(refreshed);
                        push(`Removed custom look "${lk.name || lk.id}".`, "info");
                      } catch (reason) {
                        push(friendlyError(reason).text, "error");
                      }
                    }}
                  >
                    <Trash2 className="size-3" />
                  </Button>
                </div>
              ))}
            </div>
          ) : null}
        </div>
      </div>
    </div>
  );
}

export function WardrobeSection({
  slot,
  edits,
  onStage,
}: {
  slot: string;
  edits: StagedEdits;
  onStage: (next: StagedEdits) => void;
}) {
  const { push } = useToast();
  const [character, setCharacter] = useState<"lucia" | "jason">("lucia");
  const [subTab, setSubTab] = useState<"items" | "outfits" | "barber" | "nails" | "tattoos" | "npcwear" | "eyes" | "fursuit">("items");
  const [show3d, setShow3d] = useState(false);
  const [itemsData, setItemsData] = useState<ItemsPayload | null>(null);
  const [catalog, setCatalog] = useState<CatalogPayload | null>(null);
  const [catFilter, setCatFilter] = useState("all");
  const [ownedFilter, setOwnedFilter] = useState<"all" | "missing" | "owned">("all");
  const [query, setQuery] = useState("");
  const [itemsError, setItemsError] = useState("");
  const [fursuitHead, setFursuitHead] = useState("b6f2da7a");
  const [fursuitState, setFursuitState] = useState("44e21c90");
  const [fursuitBodyRows, setFursuitBodyRows] = useState("0,0,0");
  const [fursuitHeadRows, setFursuitHeadRows] = useState("0");

  useEffect(() => {
    let alive = true;
    apiJson<ItemsPayload>(`/api/items?file=${encodeURIComponent(slot)}`)
      .then((res) => { if (alive) { setItemsData(res); setItemsError(""); } })
      .catch((r) => { if (alive) setItemsError(friendlyError(r).text); });
    return () => { alive = false; };
  }, [slot]);

  useEffect(() => {
    if (subTab !== "items" || catalog) return;
    let alive = true;
    apiJson<CatalogPayload>("/api/items/catalog")
      .then((res) => { if (alive) setCatalog(res); })
      .catch(() => {});
    return () => { alive = false; };
  }, [subTab, catalog]);

  const charItems = itemsData?.characters?.find((c) => c.key === character);
  const ownedSet = useMemo(() => new Set(charItems?.have || []), [charItems]);
  const stagedItemsAdd = ((edits.items as { add?: Array<{ owner: string; item: string }> } | undefined)?.add) || [];
  const stagedRemove = ((edits.removeItems as { remove?: Array<{ owner: string; item: string }> } | undefined)?.remove) || [];

  const toggleCatalogItem = (itemId: string) => {
    const exists = stagedItemsAdd.some((x) => x.owner === character && x.item === itemId);
    const next = exists
      ? stagedItemsAdd.filter((x) => !(x.owner === character && x.item === itemId))
      : [...stagedItemsAdd, { owner: character, item: itemId }];
    onStage({ ...edits, items: { ...(edits.items || {}), add: next } });
  };

  const toggleRemoveItem = (itemId: string) => {
    const exists = stagedRemove.some((x) => x.owner === character && x.item === itemId);
    const next = exists
      ? stagedRemove.filter((x) => !(x.owner === character && x.item === itemId))
      : [...stagedRemove, { owner: character, item: itemId }];
    onStage({ ...edits, removeItems: { ...(edits.removeItems || {}), remove: next } });
  };

  const q = query.trim().toLocaleLowerCase();
  const charFlag = character === "lucia" ? "L" : "J";
  const allCatalog = useMemo(() => catalog?.items || [], [catalog]);
  const categories = useMemo(() => {
    const s = new Set<string>();
    for (const it of allCatalog) if (it.cat) s.add(it.cat);
    return ["all", ...Array.from(s).sort()];
  }, [allCatalog]);

  const filteredCatalog = useMemo(() => {
    const labels = catalog?.labels || {};
    const types = catalog?.types || {};
    const out: Array<{ id: string; name: string; cat: string; kind: string; tags: string[]; owned: boolean }> = [];
    for (const it of allCatalog) {
      const id = it.id || "";
      if (!id) continue;
      if (it.c && !it.c.includes(charFlag)) continue;
      const cat = it.cat || "other";
      if (catFilter !== "all" && cat !== catFilter) continue;
      const owned = ownedSet.has(id);
      if (ownedFilter === "missing" && owned) continue;
      if (ownedFilter === "owned" && !owned) continue;
      const name = it.t || labels[id]?.[0] || id;
      const kind = (it.k && types[it.k]) || it.k || cat;
      if (q && !`${name} ${id} ${cat} ${kind}`.toLocaleLowerCase().includes(q)) continue;
      out.push({ id, name, cat, kind, tags: it.tg || [], owned });
      if (out.length >= 80) break;
    }
    return out;
  }, [allCatalog, catalog, charFlag, catFilter, ownedFilter, ownedSet, q]);

  const eyeInfo = itemsData?.eyeColour?.[character];
  const stagedEye = (edits.eyeColour as Record<string, { kit?: string }> | undefined)?.[character]?.kit;
  const wearInfo = itemsData?.npcWear?.[character];
  const stagedWearKits = ((edits.npcWear as Record<string, { kits?: Array<[string, string]> }> | undefined)?.[character]?.kits) || [];
  const wearOffers = wearInfo?.offer || [];
  const filteredWear = q
    ? wearOffers.filter((p) => p.label.toLocaleLowerCase().includes(q) || p.hash.includes(q)).slice(0, 80)
    : wearOffers.slice(0, 60);

  const stageBarber = (field: string, value: string | boolean) => {
    const prev = (edits.barber as Record<string, Record<string, unknown>> | undefined) || {};
    onStage({ ...edits, barber: { ...prev, [character]: { ...(prev[character] || {}), [field]: value } } });
  };

  const stageNail = (kind: "manicure" | "pedicure", value: string) => {
    const prev = (edits.nails as Record<string, Record<string, string>> | undefined) || {};
    onStage({ ...edits, nails: { ...prev, [character]: { ...(prev[character] || {}), [kind]: value } } });
  };

  const toggleTattoo = (op: "add" | "remove", id: string) => {
    const prev = (edits.tattoos as { add?: Array<{ owner: string; item: string }>; remove?: Array<{ owner: string; item: string }> } | undefined) || {};
    const list = prev[op] || [];
    const exists = list.some((x) => x.owner === character && x.item === id);
    const next = exists ? list.filter((x) => !(x.owner === character && x.item === id)) : [...list, { owner: character, item: id }];
    onStage({ ...edits, tattoos: { ...prev, [op]: next } });
  };

  const stageFursuit = () => {
    const parse = (text: string, expected: number): number[] | null => {
      const t = text.trim();
      if (!t) return null;
      const arr = t.split(",").map((s) => Number(s.trim()));
      return arr.length === expected && arr.every((n) => Number.isInteger(n) && n >= 0 && n <= 255) ? arr : null;
    };
    const bodyRows = parse(fursuitBodyRows, 3);
    const headCount = fursuitHead === "86d1eaad" ? 3 : 1;
    const headRows = parse(fursuitHeadRows, headCount);
    if (fursuitBodyRows.trim() && !bodyRows) { push("Body rows must be 3 ints 0–255.", "warn"); return; }
    if (fursuitHeadRows.trim() && !headRows) { push(`Head rows must be ${headCount} int(s) 0–255.`, "warn"); return; }
    onStage({
      ...edits,
      fursuit: {
        experimental: true,
        jason: {
          parts: {
            body: { rows: bodyRows },
            head: { kit: fursuitHead, state: fursuitState, rows: headRows },
            hands: { rows: null },
            feet: { rows: null },
            tail: { rows: null },
          },
        },
      },
    });
    push("Staged Jason's fursuit edit.", "success");
  };

  const barberOffer = itemsData?.barber?.offer?.[character] || {};
  const tattooOffer = itemsData?.tattoos?.offer?.[character] || [];
  const tattooOwned = new Set(itemsData?.tattoos?.characters?.[character]?.owned || []);
  const nailsKinds = itemsData?.nails?.characters?.[character]?.kinds || {};

  return (
    <div className="grid gap-4 text-xs">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex flex-wrap items-center gap-2">
          <Button size="sm" variant={character === "lucia" ? "default" : "outline"} onClick={() => setCharacter("lucia")}>
            <img src={charAvatarUrl("lucia")} alt="" className="size-4 rounded-full object-cover" /> Lucia
          </Button>
          <Button size="sm" variant={character === "jason" ? "default" : "outline"} onClick={() => setCharacter("jason")}>
            <img src={charAvatarUrl("jason")} alt="" className="size-4 rounded-full object-cover" /> Jason
          </Button>
          <Badge variant="outline">{charItems?.items ?? "—"} items owned</Badge>
        </div>
        <Button size="sm" variant="secondary" onClick={() => setShow3d((v) => !v)}>
          <Sparkles className="size-3.5" /> {show3d ? "Hide 3D Wardrobe" : "Open 3D Wardrobe"}
        </Button>
      </div>

      {itemsError ? <p className="rounded-lg border border-warn/35 bg-warn/10 px-3 py-2 text-warn">{itemsError}</p> : null}
      {show3d ? <Wardrobe3DHost slot={slot} character={character} /> : null}

      <div className="flex flex-wrap gap-1.5">
        {([
          ["items", "Clothes & Gear"],
          ["outfits", `Saved outfits & codes (${itemsData?.outfits?.characters?.find((c) => c.key === character)?.outfits?.length ?? 0})`],
          ["barber", "Barber"],
          ["nails", "Nails"],
          ["tattoos", "Tattoos"],
          ["npcwear", `NPC Wear (${wearOffers.length})`],
          ["eyes", "Eye colour"],
          ...(character === "jason" ? ([["fursuit", "Fursuit"]] as const) : []),
        ] as const).map(([id, label]) => (
          <Button key={id} size="sm" variant={subTab === id ? "default" : "outline"} onClick={() => setSubTab(id)}>
            {label}
          </Button>
        ))}
      </div>

      {subTab === "outfits" ? (
        <OutfitsAndCodesPanel
          slot={slot}
          character={character}
          outfitsData={itemsData?.outfits}
          edits={edits}
          onStage={onStage}
        />
      ) : null}

      {subTab === "items" ? (
        <div className="grid gap-2.5">
          <div className="flex flex-wrap items-center gap-2">
            <div className="relative min-w-[200px] flex-1">
              <Search className="pointer-events-none absolute top-2.5 left-2.5 size-4 text-muted-foreground" />
              <Input placeholder="Search 7,000+ clothes, shoes, hats, gear by name…" value={query} onChange={(e) => setQuery(e.target.value)} className="h-9 pl-8 text-xs" />
            </div>
            <Select value={catFilter} onChange={(e) => setCatFilter(e.target.value)} className="h-9 w-36 text-xs">
              {categories.map((c) => <option key={c} value={c}>{c === "all" ? "All categories" : c}</option>)}
            </Select>
            <Select value={ownedFilter} onChange={(e) => setOwnedFilter(e.target.value as "all" | "missing" | "owned")} className="h-9 w-32 text-xs">
              <option value="all">All items</option>
              <option value="missing">Not owned</option>
              <option value="owned">Owned</option>
            </Select>
          </div>
          {!catalog ? <p className="py-4 text-muted-foreground">Loading wardrobe catalog…</p> : (
            <div className="grid max-h-[460px] gap-2 overflow-auto pr-1 md:grid-cols-2">
              {filteredCatalog.map((it) => {
                const adding = stagedItemsAdd.some((x) => x.owner === character && x.item === it.id);
                const removing = stagedRemove.some((x) => x.owner === character && x.item === it.id);
                return (
                  <div key={it.id} className={`flex items-center justify-between gap-2.5 rounded-lg border px-3 py-2.5 ${adding ? "border-good/50 bg-good/10" : removing ? "border-danger/50 bg-danger/10" : "border-border bg-surface-2"}`}>
                    <div className="min-w-0 flex-1">
                      <strong className="block truncate text-foreground">{it.name}</strong>
                      <div className="mt-0.5 flex flex-wrap items-center gap-1 text-[10px] text-muted-foreground">
                        <span className="capitalize">{it.cat}</span>
                        <span>·</span>
                        <span className="truncate">{it.kind}</span>
                        {it.tags.includes("game") ? <Badge variant="good" className="px-1.5 py-0 text-[9px]">Game</Badge> : null}
                      </div>
                    </div>
                    {it.owned ? (
                      <Button size="sm" variant={removing ? "destructive" : "outline"} className="shrink-0" onClick={() => toggleRemoveItem(it.id)}>
                        <Trash2 className="size-3.5" /> {removing ? "Removing" : "Remove"}
                      </Button>
                    ) : (
                      <Button size="sm" variant={adding ? "default" : "secondary"} className="shrink-0" onClick={() => toggleCatalogItem(it.id)}>
                        {adding ? "Staged" : "Add"}
                      </Button>
                    )}
                  </div>
                );
              })}
              {!filteredCatalog.length ? <p className="col-span-full py-6 text-center text-muted-foreground">No wardrobe items match your filter.</p> : null}
            </div>
          )}
        </div>
      ) : null}

      {subTab === "barber" ? (
        <div className="grid gap-3 md:grid-cols-2">
          {Object.entries(barberOffer).map(([kind, list]) => {
            const options = asList(list);
            const cur = ((edits.barber as Record<string, Record<string, string>> | undefined)?.[character]?.[kind]) || "";
            return (
              <label key={kind} className="grid gap-1 rounded-lg border border-border bg-surface-2 p-3">
                <strong className="capitalize text-foreground">{kind}</strong>
                <Select value={cur} onChange={(e) => stageBarber(kind, e.target.value)} className="h-8 text-xs">
                  <option value="">Keep current</option>
                  {options.map((opt) => (
                    <option key={String(opt.id)} value={String(opt.id)}>
                      {String(opt.label || opt.name || opt.id)}
                    </option>
                  ))}
                </Select>
              </label>
            );
          })}
          {character === "jason" ? (
            <div className="flex items-center justify-between rounded-lg border border-border bg-surface-2 p-3">
              <span><strong>Beard reset</strong> (clears stuck duplicate beard rows)</span>
              <Button size="sm" variant="outline" onClick={() => stageBarber("beardReset", true)}>Stage reset</Button>
            </div>
          ) : null}
        </div>
      ) : null}

      {subTab === "nails" ? (
        <div className="grid gap-3 md:grid-cols-2">
          {(["manicure", "pedicure"] as const).map((kind) => {
            const info = nailsKinds[kind];
            const rows = info?.rows || [];
            const cur = ((edits.nails as Record<string, Record<string, string>> | undefined)?.[character]?.[kind]) || "";
            return (
              <div key={kind} className="grid gap-2 rounded-lg border border-border bg-surface-2 p-3">
                <div className="flex items-center justify-between">
                  <strong className="capitalize text-foreground">{kind}</strong>
                  <Badge variant="outline">{info?.count ?? 0} owned</Badge>
                </div>
                <Select value={cur} onChange={(e) => stageNail(kind, e.target.value)} className="h-8 text-xs">
                  <option value="">Keep current</option>
                  <option value="none">Remove all (natural nails)</option>
                  {rows.map((r) => <option key={r.id} value={r.id}>{r.name || r.id}{r.applied ? " (worn)" : ""}</option>)}
                </Select>
              </div>
            );
          })}
        </div>
      ) : null}

      {subTab === "tattoos" ? (
        <div className="grid gap-2.5">
          <div className="relative">
            <Search className="pointer-events-none absolute top-2.5 left-2.5 size-4 text-muted-foreground" />
            <Input placeholder="Search tattoos…" value={query} onChange={(e) => setQuery(e.target.value)} className="h-9 pl-8 text-xs" />
          </div>
          <div className="grid max-h-96 gap-2 overflow-auto md:grid-cols-2">
            {tattooOffer
              .filter((t) => !q || String(t.label || t.name || t.id).toLocaleLowerCase().includes(q))
              .slice(0, 80)
              .map((t) => {
                const owned = tattooOwned.has(t.id);
                const adding = ((edits.tattoos as { add?: Array<{ owner: string; item: string }> } | undefined)?.add || []).some((x) => x.owner === character && x.item === t.id);
                const removing = ((edits.tattoos as { remove?: Array<{ owner: string; item: string }> } | undefined)?.remove || []).some((x) => x.owner === character && x.item === t.id);
                return (
                  <div key={t.id} className="flex items-center justify-between gap-2 rounded-lg border border-border bg-surface-2 px-3 py-2">
                    <div className="min-w-0">
                      <strong className="block truncate text-foreground">{t.label || t.name || t.id}</strong>
                      <small className="text-[10px] text-muted-foreground">{t.id}{t.style ? ` · ${t.style}` : ""}</small>
                    </div>
                    {owned ? (
                      <Button size="sm" variant={removing ? "destructive" : "outline"} onClick={() => toggleTattoo("remove", t.id)}>
                        {removing ? "Removing" : "Remove"}
                      </Button>
                    ) : (
                      <Button size="sm" variant={adding ? "default" : "secondary"} onClick={() => toggleTattoo("add", t.id)}>
                        {adding ? "Staged" : "Add"}
                      </Button>
                    )}
                  </div>
                );
              })}
          </div>
        </div>
      ) : null}

      {subTab === "npcwear" ? (
        <div className="grid gap-2.5">
          <div className="relative">
            <Search className="pointer-events-none absolute top-2.5 left-2.5 size-4 text-muted-foreground" />
            <Input placeholder="Search NPC clothes, chains, pants, or 8-hex hash…" value={query} onChange={(e) => setQuery(e.target.value)} className="h-9 pl-8 text-xs" />
          </div>
          <p className="text-[11px] text-muted-foreground">
            {wearInfo?.on
              ? `${wearOffers.length.toLocaleString()} pieces · free render-cache slots: ${wearInfo.free ?? "?"} / ${wearInfo.cap ?? "?"}`
              : `Wear an active outfit on ${character} (not a saved outfit slot) to merge NPC pieces.`}
          </p>
          <div className="grid max-h-96 gap-2 overflow-auto md:grid-cols-2">
            {filteredWear.map((piece) => {
              const active = stagedWearKits.some(([k]) => k === piece.hash);
              return (
                <label key={piece.hash} className={`flex cursor-pointer items-center justify-between gap-2 rounded-lg border px-3 py-2 ${active ? "border-good/50 bg-good/10" : "border-border bg-surface-2"}`}>
                  <span className="flex min-w-0 items-center gap-2">
                    <input
                      type="checkbox"
                      disabled={!wearInfo?.on}
                      checked={active}
                      onChange={() => {
                        const prev = (edits.npcWear as Record<string, unknown> | undefined) || {};
                        const nextKits = active
                          ? stagedWearKits.filter(([k]) => k !== piece.hash)
                          : [...stagedWearKits, [piece.hash, BASE_WEAR_STATE] as [string, string]];
                        const nextEdit: Record<string, unknown> = { ...prev, experimental: true };
                        if (nextKits.length) nextEdit[character] = { kits: nextKits };
                        else delete nextEdit[character];
                        const out = { ...edits };
                        if (nextEdit.lucia || nextEdit.jason) out.npcWear = nextEdit;
                        else delete out.npcWear;
                        onStage(out);
                      }}
                    />
                    <span className="truncate text-foreground">{piece.label}</span>
                  </span>
                  <code className="shrink-0 text-[10px] text-muted-foreground">{piece.hash}</code>
                </label>
              );
            })}
          </div>
        </div>
      ) : null}

      {subTab === "eyes" ? (
        <div className="grid gap-2 rounded-lg border border-border bg-surface-2 p-3.5">
          <p className="text-[11px] text-muted-foreground">
            {eyeInfo?.on ? `Current: ${eyeInfo.currentLabel || eyeInfo.current}` : "No editable eye kit found for this character."}
          </p>
          <div className="flex flex-wrap gap-2">
            {(eyeInfo?.offer || []).map((opt) => (
              <Button
                key={opt.hash}
                size="sm"
                variant={stagedEye === opt.hash || (!stagedEye && eyeInfo?.current === opt.hash) ? "default" : "outline"}
                onClick={() => onStage({ ...edits, eyeColour: { ...(edits.eyeColour || {}), experimental: true, [character]: { kit: opt.hash } } })}
              >
                {opt.label}
              </Button>
            ))}
          </div>
        </div>
      ) : null}

      {subTab === "fursuit" && character === "jason" ? (
        <div className="grid gap-3 rounded-lg border border-border bg-surface-2 p-3.5">
          <p className="text-[11px] text-muted-foreground">
            {itemsData?.fursuit?.on ? "Palette row indices (0–255). Blank keeps game colours." : `Unavailable: ${itemsData?.fursuit?.problem || "not readable"}.`}
          </p>
          <div className="grid gap-2 md:grid-cols-2">
            <Select value={fursuitHead} onChange={(e) => { setFursuitHead(e.target.value); setFursuitHeadRows(e.target.value === "86d1eaad" ? "0,0,0" : "0"); }} className="h-8 text-xs">
              {FURSUIT_HEADS.map((h) => <option key={h.kit} value={h.kit}>{h.label}</option>)}
            </Select>
            <Select value={fursuitState} onChange={(e) => setFursuitState(e.target.value)} className="h-8 text-xs">
              {FURSUIT_HEAD_STATES.map((st, idx) => <option key={st} value={st}>Expression {idx + 1} ({st})</option>)}
            </Select>
            <Input value={fursuitBodyRows} onChange={(e) => setFursuitBodyRows(e.target.value)} placeholder="Body tints: 0,0,0" className="h-8 font-mono text-xs" />
            <Input value={fursuitHeadRows} onChange={(e) => setFursuitHeadRows(e.target.value)} placeholder={fursuitHead === "86d1eaad" ? "Head tints: 0,0,0" : "Head tint: 0"} className="h-8 font-mono text-xs" />
          </div>
          <Button size="sm" variant="secondary" className="w-fit" disabled={!itemsData?.fursuit?.on} onClick={stageFursuit}>
            Stage fursuit colours
          </Button>
        </div>
      ) : null}
    </div>
  );
}
