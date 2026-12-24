import { useCallback, useEffect, useState } from "react";
import {
  Download, RefreshCw, Search, ShieldCheck, Sparkles, Wrench,
} from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input, Select, Textarea } from "@/components/ui/input";
import { Progress } from "@/components/ui/progress";
import { Switch } from "@/components/ui/switch";
import { useToast } from "@/components/ui/toast";
import { apiJson, friendlyError, type GarageState } from "@/lib/garage-api";
import { Garage3DHost, TeleportMapHost, Wardrobe3DHost } from "./ViewerHosts";

export type StagedEdits = {
  money: Array<Record<string, unknown>>;
  ammo: Array<Record<string, unknown>>;
  stats: Array<Record<string, unknown>>;
  guns?: Record<string, unknown>;
  completion?: Record<string, unknown>;
  items?: Record<string, unknown>;
  [key: string]: unknown;
};

function JsonPanel({ data, maxHeight = "360px" }: { data: unknown; maxHeight?: string }) {
  return (
    <pre
      className="overflow-auto rounded-lg border border-border bg-surface-2 p-3 font-mono text-[11px] leading-relaxed text-foreground/90"
      style={{ maxHeight }}
    >
      {JSON.stringify(data, null, 2)}
    </pre>
  );
}

export function MoneySection({
  detail,
  edits,
  onStage,
}: {
  detail: Record<string, unknown> | null;
  edits: StagedEdits;
  onStage: (next: StagedEdits) => void;
}) {
  const items = Array.isArray(detail?.items) ? (detail.items as Array<Record<string, unknown>>) : [];
  const [experimentalStacks, setExperimentalStacks] = useState(false);

  const stageMoney = (item: Record<string, unknown>, value: number, tierOverride?: string | null) => {
    const key = `${item.inv}:${item.idx}:${item.kind}`;
    const rest = edits.money.filter((m) => `${m.inv}:${m.idx}:${m.kind}` !== key);
    const prev = edits.money.find((m) => `${m.inv}:${m.idx}:${m.kind}` === key);
    const tier = tierOverride === undefined ? (prev?.tier as string | undefined) : (tierOverride || undefined);
    const entry: Record<string, unknown> = {
      inv: item.inv,
      idx: item.idx,
      kind: item.kind,
      value: Math.max(0, Math.round(value)),
      ...(tier ? { tier } : {}),
      ...(experimentalStacks && (item.kind === "bank" || item.kind === "pending") ? { stacks: true } : {}),
    };
    onStage({ ...edits, money: [...rest, entry] });
  };

  if (!items.length) {
    return <p className="text-xs text-muted-foreground">No editable money boxes were reported for this save slot.</p>;
  }

  return (
    <div className="grid gap-3">
      <div className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-border bg-surface-2 px-3.5 py-2.5 text-xs">
        <div>
          <strong className="text-foreground">Experimental extra stacks</strong>
          <p className="text-muted-foreground">Allows bank / BuckMe pending edits past standard box caps.</p>
        </div>
        <Switch checked={experimentalStacks} onCheckedChange={setExperimentalStacks} aria-label="Experimental extra stacks" />
      </div>
      <div className="grid gap-2.5 md:grid-cols-2">
        {items.map((item, index) => {
          const id = `${item.inv}:${item.idx}:${item.kind}`;
          const staged = edits.money.find((m) => `${m.inv}:${m.idx}:${m.kind}` === id);
          const tiers = Array.isArray(item.tiers) ? (item.tiers as Array<{ tier: string; max: number }>) : [];
          const chosenTier = typeof staged?.tier === "string" ? staged.tier : "";
          const tierMax = chosenTier ? tiers.find((t) => t.tier === chosenTier)?.max : undefined;
          const currentVal = typeof staged?.value === "number" ? staged.value : Number(item.value ?? 0);
          const baseMax = tierMax ?? (typeof item.max === "number" ? item.max : 999999999);
          const max = experimentalStacks && typeof item.maxStacks === "number" && item.maxStacks > baseMax
            ? item.maxStacks
            : baseMax;
          return (
            <div key={`${id}-${index}`} className="grid gap-2 rounded-lg border border-border bg-surface-2 p-3.5 text-xs">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <strong className="capitalize text-foreground">{String(item.kind || "Balance").replaceAll("_", " ")}</strong>
                <div className="flex items-center gap-1.5">
                  {item.tier ? <Badge variant="outline">{String(item.tier)}</Badge> : null}
                  {chosenTier ? <Badge variant="good">→ {chosenTier}</Badge> : null}
                  {item.experimental ? <Badge variant="warn">Experimental</Badge> : null}
                  {staged ? <Badge variant="good">Staged</Badge> : null}
                </div>
              </div>
              {item.kind === "bank" && tiers.length > 0 ? (
                <label className="grid gap-1">
                  <span className="text-[11px] text-muted-foreground">Upgrade BuckMe tier (adds missing bank boxes)</span>
                  <Select
                    value={chosenTier}
                    onChange={(e) => {
                      const nextTier = e.target.value;
                      const nextObj = tiers.find((t) => t.tier === nextTier);
                      stageMoney(item, nextObj ? currentVal : Math.min(currentVal, Number(item.max ?? currentVal)), nextTier || null);
                    }}
                    className="h-8 text-xs"
                  >
                    <option value="">Keep current ({String(item.tier || "standard")})</option>
                    {tiers.map((t) => (
                      <option key={t.tier} value={t.tier}>
                        {t.tier} — cap {Number(t.max).toLocaleString()}
                      </option>
                    ))}
                  </Select>
                </label>
              ) : null}
              <div className="flex items-center gap-2">
                <Input
                  type="number"
                  min={0}
                  max={max}
                  value={currentVal}
                  onChange={(e) => stageMoney(item, Number(e.target.value) || 0)}
                  className="h-8 text-xs"
                />
                <Button size="sm" variant="secondary" onClick={() => stageMoney(item, max)}>
                  Max
                </Button>
              </div>
              <p className="text-[11px] text-muted-foreground">
                Current: {Number(item.value ?? 0).toLocaleString()} · Cap: {Number(max).toLocaleString()}
                {Number(item.stuck || 0) > 0 ? ` · Stuck: ${Number(item.stuck).toLocaleString()}` : ""}
                {Number(item.extraRows || 0) > 0 ? ` · Extra rows: ${Number(item.extraRows)}` : ""}
              </p>
            </div>
          );
        })}
      </div>
    </div>
  );
}

export function GunsAndAmmoSection({
  detail,
  edits,
  onStage,
}: {
  detail: Record<string, unknown> | null;
  edits: StagedEdits;
  onStage: (next: StagedEdits) => void;
}) {
  const ammo = Array.isArray(detail?.ammo) ? (detail.ammo as Array<Record<string, unknown>>) : [];
  const guns = detail?.guns && typeof detail.guns === "object" ? (detail.guns as Record<string, unknown>) : null;
  const characters = Array.isArray(guns?.characters) ? (guns.characters as Array<Record<string, unknown>>) : [];
  const [charKey, setCharKey] = useState("lucia");
  const activeChar = characters.find((c) => c.key === charKey) || characters[0];
  const itemMax = Number(guns?.itemMax || 5492);
  const currentItems = Number(activeChar?.items || 0);
  const gunsEdit = (edits.guns || {}) as Record<string, unknown>;

  const stageAmmo = (row: Record<string, unknown>, value: number) => {
    const key = `${row.inv}:${row.idx}`;
    const rest = edits.ammo.filter((a) => `${a.inv}:${a.idx}` !== key);
    onStage({
      ...edits,
      ammo: [...rest, { inv: row.inv, idx: row.idx, value: Math.max(0, Math.round(value)) }],
    });
  };

  const toggleGunAdd = (ck: string, gunId: string, bucket: "add" | "legendary" | "variants" | "mods") => {
    const prevMap = (gunsEdit[bucket] && typeof gunsEdit[bucket] === "object" ? gunsEdit[bucket] : {}) as Record<string, unknown>;
    const prevList = Array.isArray(prevMap[ck]) ? (prevMap[ck] as string[]) : [];
    const nextList = prevList.includes(gunId) ? prevList.filter((id) => id !== gunId) : [...prevList, gunId];
    onStage({
      ...edits,
      guns: { ...gunsEdit, [bucket]: { ...prevMap, [ck]: nextList } },
    });
  };

  const offered: Array<Record<string, unknown> & { _exp?: boolean; _copy?: boolean }> = [
    ...((activeChar?.offered as Array<Record<string, unknown>>) || []),
    ...((activeChar?.experimental as Array<Record<string, unknown>>) || []).map((g) => ({ ...g, _exp: true })),
    ...((activeChar?.copyable as Array<Record<string, unknown>>) || []).map((g) => ({ ...g, _exp: true, _copy: true })),
  ];
  const selectedAdd = ((gunsEdit.add as Record<string, string[]> | undefined)?.[String(activeChar?.key || "lucia")]) || [];

  return (
    <div className="grid gap-5 text-xs">
      {/* Ammo */}
      <div className="grid gap-2.5">
        <div className="flex items-center justify-between">
          <h3 className="text-sm font-semibold text-foreground">Ammo</h3>
          <Button
            size="sm"
            variant="secondary"
            disabled={!ammo.length}
            onClick={() =>
              onStage({
                ...edits,
                ammo: ammo.map((row) => ({
                  inv: row.inv,
                  idx: row.idx,
                  value: Number(row.max ?? row.full ?? 9999),
                })),
              })
            }
          >
            Fill all ammo
          </Button>
        </div>
        {ammo.length ? (
          <div className="grid gap-2 md:grid-cols-2 lg:grid-cols-3">
            {ammo.map((row) => {
              const key = `${row.inv}:${row.idx}`;
              const staged = edits.ammo.find((a) => `${a.inv}:${a.idx}` === key);
              const val = typeof staged?.value === "number" ? staged.value : Number(row.value ?? 0);
              const cap = Number(row.max ?? row.full ?? 9999);
              return (
                <div key={key} className="grid gap-1.5 rounded-lg border border-border bg-surface-2 p-3">
                  <div className="flex items-center justify-between gap-2">
                    <span className="truncate font-medium text-foreground">{String(row.label || row.type)}</span>
                    {staged ? <Badge variant="good">Staged</Badge> : null}
                  </div>
                  <div className="flex items-center gap-2">
                    <Input type="number" min={0} max={cap} value={val} onChange={(e) => stageAmmo(row, Number(e.target.value) || 0)} className="h-7 text-xs" />
                    <Button size="sm" variant="ghost" onClick={() => stageAmmo(row, cap)}>Max</Button>
                  </div>
                  <small className="text-[10px] text-muted-foreground">Cap: {cap.toLocaleString()}</small>
                </div>
              );
            })}
          </div>
        ) : (
          <p className="text-muted-foreground">No ammo entries found in this save.</p>
        )}
      </div>

      {/* Weapons */}
      {characters.length > 0 ? (
        <div className="grid gap-3 border-t border-border pt-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex gap-2">
              {characters.map((ch) => (
                <Button
                  key={String(ch.key)}
                  size="sm"
                  variant={activeChar?.key === ch.key ? "default" : "outline"}
                  onClick={() => setCharKey(String(ch.key))}
                >
                  {String(ch.name || ch.key)}
                </Button>
              ))}
            </div>
            <div className="flex flex-wrap gap-2">
              <Button
                size="sm"
                variant="secondary"
                onClick={() => onStage({ ...edits, guns: { ...gunsEdit, discover: true } })}
              >
                Discover all
              </Button>
              <Button
                size="sm"
                variant="outline"
                onClick={() =>
                  onStage({
                    ...edits,
                    guns: {
                      ...gunsEdit,
                      variants: { lucia: "all", jason: "all" },
                      mods: { lucia: "all", jason: "all" },
                      discover: true,
                    },
                  })
                }
              >
                Add all finishes & mods
              </Button>
            </div>
          </div>

          <div className="grid gap-1 rounded-lg border border-border bg-surface-2 p-3">
            <div className="flex justify-between text-[11px]">
              <span className="text-muted-foreground">Inventory entries ({String(activeChar?.name || charKey)})</span>
              <strong className="text-foreground">{currentItems.toLocaleString()} / {itemMax.toLocaleString()}</strong>
            </div>
            <Progress value={currentItems} max={itemMax} tone={currentItems > itemMax ? "warn" : "good"} />
          </div>

          <div className="grid gap-2 md:grid-cols-2 lg:grid-cols-3">
            {offered.map((gun) => {
              const id = String(gun.id);
              const ck = String(activeChar?.key || "lucia");
              const checked = selectedAdd.includes(id);
              return (
                <label
                  key={`${ck}-${id}`}
                  className={`flex cursor-pointer items-start gap-2 rounded-lg border p-2.5 ${
                    checked ? "border-good/50 bg-good/10" : "border-border bg-surface-2"
                  }`}
                >
                  <input type="checkbox" checked={checked} onChange={() => toggleGunAdd(ck, id, "add")} className="mt-0.5" />
                  <div className="min-w-0 flex-1">
                    <div className="flex flex-wrap items-center gap-1.5">
                      <strong className="truncate text-foreground">{String(gun.label || gun.name || id)}</strong>
                      {gun._exp ? <Badge variant="warn">{gun._copy ? "Copy" : "Exp"}</Badge> : null}
                    </div>
                    <small className="text-[10px] text-muted-foreground">
                      {String(gun.kind || "Weapon")} · {String(gun.rows ?? 1)} rows
                    </small>
                  </div>
                </label>
              );
            })}
          </div>
        </div>
      ) : null}
    </div>
  );
}

export function ConsumablesSection({ detail }: { detail: Record<string, unknown> | null }) {
  const consumables = Array.isArray(detail?.consumables)
    ? (detail.consumables as Array<Record<string, unknown>>)
    : [];
  if (!consumables.length) {
    return <p className="text-xs text-muted-foreground">No consumable rows were returned for this save slot.</p>;
  }
  return <JsonPanel data={consumables} maxHeight="420px" />;
}

export function RemoteDataSection({
  endpoint,
  title,
  slot,
  extra,
}: {
  endpoint: string;
  title: string;
  slot: string;
  extra?: React.ReactNode;
}) {
  const [data, setData] = useState<unknown>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [filter, setFilter] = useState("");

  const load = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const res = await apiJson<unknown>(`${endpoint}?file=${encodeURIComponent(slot)}`);
      setData(res);
    } catch (reason) {
      setError(friendlyError(reason).text);
    } finally {
      setLoading(false);
    }
  }, [endpoint, slot]);

  useEffect(() => {
    const timer = window.setTimeout(() => {
      void load();
    }, 0);
    return () => window.clearTimeout(timer);
  }, [load]);

  const rendered = (() => {
    if (!filter.trim() || !data || typeof data !== "object") return data;
    const q = filter.trim().toLocaleLowerCase();
    const out: Record<string, unknown> = {};
    for (const [k, v] of Object.entries(data as Record<string, unknown>)) {
      if (k.toLocaleLowerCase().includes(q) || JSON.stringify(v).toLocaleLowerCase().includes(q)) {
        out[k] = v;
      }
    }
    return out;
  })();

  return (
    <div className="grid gap-3 text-xs">
      <div className="flex flex-wrap items-center gap-2">
        <div className="relative min-w-[200px] flex-1">
          <Search className="pointer-events-none absolute top-2 left-2.5 size-4 text-muted-foreground" />
          <Input placeholder={`Filter ${title.toLowerCase()}…`} value={filter} onChange={(e) => setFilter(e.target.value)} className="h-8 pl-8 text-xs" />
        </div>
        <Button size="sm" variant="outline" disabled={loading} onClick={() => void load()}>
          <RefreshCw className={`size-3.5 ${loading ? "animate-spin" : ""}`} /> Refresh
        </Button>
        {extra}
      </div>
      {error ? <p className="rounded-lg border border-warn/35 bg-warn/10 px-3 py-2 text-warn">{error}</p> : null}
      {loading && !data ? (
        <p className="text-muted-foreground">Loading {title.toLowerCase()}…</p>
      ) : data ? (
        <JsonPanel data={rendered} maxHeight="440px" />
      ) : null}
    </div>
  );
}

export function TeleportSection({ slot }: { slot: string }) {
  const { push } = useToast();
  const [x, setX] = useState("0");
  const [y, setY] = useState("0");
  const [z, setZ] = useState("0");
  const [ground, setGround] = useState<string>("");

  const lookupGround = async () => {
    try {
      const res = await apiJson<Record<string, unknown>>(
        `/api/teleport/ground?x=${encodeURIComponent(x)}&y=${encodeURIComponent(y)}`,
      );
      if (typeof res.z === "number") setZ(String(res.z.toFixed(2)));
      setGround(JSON.stringify(res));
      push("Resolved ground height for coordinates.", "success");
    } catch (reason) {
      push(friendlyError(reason).text, "error");
    }
  };

  return (
    <div className="grid gap-4 text-xs">
      <div className="grid gap-2 md:grid-cols-[1fr_1fr_1fr_auto]">
        <label className="grid gap-1"><span className="text-muted-foreground">X</span><Input value={x} onChange={(e) => setX(e.target.value)} /></label>
        <label className="grid gap-1"><span className="text-muted-foreground">Y</span><Input value={y} onChange={(e) => setY(e.target.value)} /></label>
        <label className="grid gap-1"><span className="text-muted-foreground">Z</span><Input value={z} onChange={(e) => setZ(e.target.value)} /></label>
        <Button className="self-end" variant="secondary" onClick={() => void lookupGround()}>Ground Z</Button>
      </div>
      {ground ? <p className="rounded bg-surface-2 px-3 py-1.5 font-mono text-[11px] text-muted-foreground">{ground}</p> : null}
      <TeleportMapHost
        onPick={(coords) => {
          setX(coords.x.toFixed(2));
          setY(coords.y.toFixed(2));
          if (typeof coords.z === "number") setZ(coords.z.toFixed(2));
        }}
      />
      <RemoteDataSection endpoint="/api/world" title="World & position" slot={slot} />
    </div>
  );
}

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
type EyeOffer = { on?: boolean; current?: string | null; currentLabel?: string | null; offer?: NpcOfferItem[] };
type NpcWearChar = { on?: boolean; worn?: string[]; free?: number | null; cap?: number; offer?: NpcOfferItem[] };
type FursuitState = { on?: boolean; problem?: string | null; parts?: Record<string, { kit?: string; state?: string; rows?: number[] | null }> };
type ItemsPayload = {
  eyeColour?: Record<string, EyeOffer>;
  npcWear?: Record<string, NpcWearChar>;
  fursuit?: FursuitState | null;
};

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
  const [show3d, setShow3d] = useState(false);
  const [customJson, setCustomJson] = useState("");
  const [checkOut, setCheckOut] = useState<unknown>(null);
  const [itemsData, setItemsData] = useState<ItemsPayload | null>(null);
  const [itemsError, setItemsError] = useState("");
  const [wearSearch, setWearSearch] = useState("");
  const [presets, setPresets] = useState<Array<Record<string, unknown>> | null>(null);
  const [presetSearch, setPresetSearch] = useState("");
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

  const eyeInfo = itemsData?.eyeColour?.[character];
  const stagedEye = (edits.eyeColour as Record<string, { kit?: string }> | undefined)?.[character]?.kit;

  const wearInfo = itemsData?.npcWear?.[character];
  const stagedWearKits = ((edits.npcWear as Record<string, { kits?: Array<[string, string]> }> | undefined)?.[character]?.kits) || [];
  const wearOffers = wearInfo?.offer || [];
  const wearQuery = wearSearch.trim().toLocaleLowerCase();
  const filteredWear = wearQuery
    ? wearOffers.filter((p) => p.label.toLocaleLowerCase().includes(wearQuery) || p.hash.includes(wearQuery)).slice(0, 60)
    : wearOffers.slice(0, 40);

  const stageEye = (kit: string) => {
    const prev = (edits.eyeColour as Record<string, unknown> | undefined) || {};
    onStage({
      ...edits,
      eyeColour: { ...prev, experimental: true, [character]: { kit } },
    });
  };

  const toggleNpcWear = (hash: string) => {
    const prev = (edits.npcWear as Record<string, unknown> | undefined) || {};
    const exists = stagedWearKits.some(([k]) => k === hash);
    const nextKits = exists
      ? stagedWearKits.filter(([k]) => k !== hash)
      : [...stagedWearKits, [hash, BASE_WEAR_STATE] as [string, string]];
    const nextEdit: Record<string, unknown> = { ...prev, experimental: true };
    if (nextKits.length) nextEdit[character] = { kits: nextKits };
    else delete nextEdit[character];
    const hasChars = Boolean(nextEdit.lucia || nextEdit.jason);
    const out = { ...edits };
    if (hasChars) out.npcWear = nextEdit;
    else delete out.npcWear;
    onStage(out);
  };

  const loadPresets = async () => {
    try {
      const res = await apiJson<Record<string, unknown>>("/api/charlooks/presets");
      const list = Array.isArray(res.presets)
        ? (res.presets as Array<Record<string, unknown>>)
        : Object.values(res).flatMap((v) => (Array.isArray(v) ? (v as Array<Record<string, unknown>>) : []));
      setPresets(list);
      push(`Loaded ${list.length} character look presets.`, "success");
    } catch (reason) {
      push(friendlyError(reason).text, "error");
    }
  };

  const parseRows = (text: string, expected: number): number[] | null => {
    const trimmed = text.trim();
    if (!trimmed) return null;
    const nums = trimmed.split(",").map((s) => Number(s.trim()));
    if (nums.length !== expected || nums.some((n) => !Number.isInteger(n) || n < 0 || n > 255)) return null;
    return nums;
  };

  const stageFursuit = () => {
    const bodyRows = parseRows(fursuitBodyRows, 3);
    const headCount = fursuitHead === "86d1eaad" ? 3 : 1;
    const headRows = parseRows(fursuitHeadRows, headCount);
    if (fursuitBodyRows.trim() && !bodyRows) {
      push("Body tint rows must be 3 whole numbers from 0 to 255 (e.g. 12,40,95).", "warn");
      return;
    }
    if (fursuitHeadRows.trim() && !headRows) {
      push(`Head tint rows must be ${headCount} whole number(s) from 0 to 255.`, "warn");
      return;
    }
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
    push("Staged Jason's fursuit edit. Review & click Apply edits to save.", "success");
  };

  const fursuit = itemsData?.fursuit;
  const filteredPresets = presets
    ? presets.filter((p) => {
        const q = presetSearch.trim().toLocaleLowerCase();
        if (!q) return true;
        return JSON.stringify(p).toLocaleLowerCase().includes(q);
      }).slice(0, 40)
    : [];

  return (
    <div className="grid gap-4 text-xs">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex gap-2">
          <Button size="sm" variant={character === "lucia" ? "default" : "outline"} onClick={() => setCharacter("lucia")}>Lucia</Button>
          <Button size="sm" variant={character === "jason" ? "default" : "outline"} onClick={() => setCharacter("jason")}>Jason</Button>
        </div>
        <div className="flex flex-wrap gap-2">
          <Button
            size="sm"
            variant="outline"
            onClick={async () => {
              try {
                const res = await apiJson<unknown>("/api/charlooks/check", { body: { file: slot } });
                setCheckOut(res);
              } catch (reason) {
                push(friendlyError(reason).text, "error");
              }
            }}
          >
            Check own look restore
          </Button>
          <Button size="sm" variant="outline" onClick={() => void loadPresets()}>
            Load look & outfit library
          </Button>
          <Button size="sm" variant="secondary" onClick={() => setShow3d((v) => !v)}>
            <Sparkles className="size-3.5" /> {show3d ? "Hide 3D Wardrobe" : "Open 3D Wardrobe"}
          </Button>
        </div>
      </div>

      {itemsError ? <p className="rounded-lg border border-warn/35 bg-warn/10 px-3 py-2 text-warn">{itemsError}</p> : null}
      {show3d ? <Wardrobe3DHost slot={slot} character={character} /> : null}
      {checkOut ? <JsonPanel data={checkOut} maxHeight="220px" /> : null}

      {/* Eye colour (v1.66/v1.68 fix) */}
      <div className="grid gap-2 rounded-lg border border-border bg-surface-2 p-3.5">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <strong className="text-foreground">Eye colour (experimental)</strong>
            <p className="text-[11px] text-muted-foreground">
              {eyeInfo?.on
                ? `Current: ${eyeInfo.currentLabel || eyeInfo.current || "unknown"}`
                : "No editable eye kit reported for this character in this save."}
            </p>
          </div>
          {stagedEye ? <Badge variant="good">Staged: {stagedEye}</Badge> : null}
        </div>
        {eyeInfo?.on && eyeInfo.offer?.length ? (
          <div className="flex flex-wrap gap-2">
            {eyeInfo.offer.map((opt) => (
              <Button
                key={opt.hash}
                size="sm"
                variant={stagedEye === opt.hash || (!stagedEye && eyeInfo.current === opt.hash) ? "default" : "outline"}
                onClick={() => stageEye(opt.hash)}
              >
                {opt.label}
              </Button>
            ))}
          </div>
        ) : null}
      </div>

      {/* Searchable NPC clothes gallery (v1.68) */}
      <div className="grid gap-2.5 rounded-lg border border-border bg-surface-2 p-3.5">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <strong className="text-foreground">NPC wear gallery (experimental)</strong>
            <p className="text-[11px] text-muted-foreground">
              {wearInfo?.on
                ? `${wearOffers.length.toLocaleString()} pieces for ${character} · free render-cache slots: ${wearInfo.free ?? "?"} / ${wearInfo.cap ?? "?"}`
                : `Wear an active outfit on ${character} (not a saved outfit slot) to merge NPC pieces with render-cache entries.`}
            </p>
          </div>
          {stagedWearKits.length > 0 ? <Badge variant="good">{stagedWearKits.length} staged</Badge> : null}
        </div>
        <div className="relative">
          <Search className="pointer-events-none absolute top-2 left-2.5 size-4 text-muted-foreground" />
          <Input
            placeholder="Search NPC clothes, chains, pants, or 8-hex hash…"
            value={wearSearch}
            onChange={(e) => setWearSearch(e.target.value)}
            className="h-8 pl-8 text-xs"
          />
        </div>
        <div className="grid max-h-60 gap-1.5 overflow-auto md:grid-cols-2">
          {filteredWear.map((piece) => {
            const active = stagedWearKits.some(([k]) => k === piece.hash);
            return (
              <label
                key={piece.hash}
                className={`flex cursor-pointer items-center justify-between gap-2 rounded border px-2.5 py-1.5 ${
                  active ? "border-good/50 bg-good/10" : "border-border bg-card/60"
                }`}
              >
                <span className="flex min-w-0 items-center gap-2">
                  <input
                    type="checkbox"
                    disabled={!wearInfo?.on}
                    checked={active}
                    onChange={() => toggleNpcWear(piece.hash)}
                  />
                  <span className="truncate text-foreground">{piece.label}</span>
                </span>
                <code className="shrink-0 text-[10px] text-muted-foreground">{piece.hash}</code>
              </label>
            );
          })}
        </div>
      </div>

      {/* Jason's fursuit custom colours (v1.68) */}
      {character === "jason" ? (
        <div className="grid gap-2.5 rounded-lg border border-border bg-surface-2 p-3.5">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <strong className="text-foreground">Jason’s fursuit colours (experimental)</strong>
              <p className="text-[11px] text-muted-foreground">
                {fursuit?.on
                  ? "Choose palette row indices (0–255) from ped_tint_garment_vibrant. Blank keeps game colours."
                  : `Unavailable here: ${fursuit?.problem || "not readable"}.`}
              </p>
            </div>
            {edits.fursuit ? <Badge variant="good">Staged</Badge> : null}
          </div>
          <div className="grid gap-2 md:grid-cols-2">
            <label className="grid gap-1">
              <span className="text-[11px] text-muted-foreground">Head piece</span>
              <Select
                value={fursuitHead}
                onChange={(e) => {
                  const next = e.target.value;
                  setFursuitHead(next);
                  setFursuitHeadRows(next === "86d1eaad" ? "0,0,0" : "0");
                }}
                className="h-8 text-xs"
              >
                {FURSUIT_HEADS.map((h) => (
                  <option key={h.kit} value={h.kit}>{h.label}</option>
                ))}
              </Select>
            </label>
            <label className="grid gap-1">
              <span className="text-[11px] text-muted-foreground">Head expression state</span>
              <Select value={fursuitState} onChange={(e) => setFursuitState(e.target.value)} className="h-8 text-xs">
                {FURSUIT_HEAD_STATES.map((st, idx) => (
                  <option key={st} value={st}>State {idx + 1} ({st})</option>
                ))}
              </Select>
            </label>
            <label className="grid gap-1">
              <span className="text-[11px] text-muted-foreground">Body tint rows (3 values: main, limbs, belly)</span>
              <Input value={fursuitBodyRows} onChange={(e) => setFursuitBodyRows(e.target.value)} placeholder="0,0,0" className="h-8 font-mono text-xs" />
            </label>
            <label className="grid gap-1">
              <span className="text-[11px] text-muted-foreground">
                Head tint row{fursuitHead === "86d1eaad" ? "s (3 values)" : " (1 value)"}
              </span>
              <Input value={fursuitHeadRows} onChange={(e) => setFursuitHeadRows(e.target.value)} placeholder={fursuitHead === "86d1eaad" ? "0,0,0" : "0"} className="h-8 font-mono text-xs" />
            </label>
          </div>
          <Button size="sm" variant="secondary" className="w-fit" disabled={!fursuit?.on} onClick={stageFursuit}>
            Stage fursuit colours
          </Button>
        </div>
      ) : null}

      {/* Character look & outfit library (v1.69 npclibrary / npcoutfits) */}
      {presets ? (
        <div className="grid gap-2 rounded-lg border border-border bg-surface-2 p-3.5">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <strong className="text-foreground">Clothes made for a character &amp; NPC look library ({presets.length})</strong>
            <Input
              placeholder="Filter looks or outfits…"
              value={presetSearch}
              onChange={(e) => setPresetSearch(e.target.value)}
              className="h-7 w-56 text-xs"
            />
          </div>
          <JsonPanel data={filteredPresets} maxHeight="220px" />
        </div>
      ) : null}

      <div className="grid gap-2 rounded-lg border border-border bg-surface-2 p-3">
        <strong className="text-foreground">Add custom character look (Kerosene — saved across restarts)</strong>
        <Textarea placeholder="Paste Kerosene custom character INI or JSON…" value={customJson} onChange={(e) => setCustomJson(e.target.value)} />
        <Button
          size="sm"
          className="w-fit"
          disabled={!customJson.trim()}
          onClick={async () => {
            try {
              const res = await apiJson<unknown>("/api/charlooks/custom", { body: { text: customJson } });
              setCheckOut(res);
              push("Parsed and saved custom look.", "success");
            } catch (reason) {
              push(friendlyError(reason).text, "error");
            }
          }}
        >
          Validate &amp; save custom look
        </Button>
      </div>
    </div>
  );
}

type GarageDriveSet = { label: string; model: string; share: number; mass: number; torque: number; top: number; brakes: number };
type GarageVehicle = {
  key?: string;
  label?: string;
  model?: string;
  modelName?: string;
  spotLabel?: string;
  driveSet?: string | null;
  driveEdit?: boolean;
  driveWhy?: string | null;
};
type GarageHouseState = {
  owned?: boolean;
  estateOn?: boolean;
  house?: string;
  restorable?: boolean;
  alreadyRestored?: boolean;
  homes?: Record<string, string>;
};
type GaragePayload = {
  vehicles?: GarageVehicle[];
  drives?: { sets?: Record<string, GarageDriveSet>; offers?: Record<string, string[]> };
  house?: GarageHouseState;
};

const STORY_HOMES = [
  { id: "motel", label: "Starlet Motel (Port Gellhorn)" },
  { id: "bayside", label: "Bayside Apartment" },
  { id: "yhotel", label: "Y Hotel (valet missing)" },
];

export function GarageSection({
  slot,
  edits,
  onStage,
}: {
  slot: string;
  edits: StagedEdits;
  onStage: (next: StagedEdits) => void;
}) {
  const { push } = useToast();
  const [show3d, setShow3d] = useState(false);
  const [shareCode, setShareCode] = useState("");
  const [out, setOut] = useState<unknown>(null);
  const [garageData, setGarageData] = useState<GaragePayload | null>(null);
  const [garageError, setGarageError] = useState("");
  const [extraHomes, setExtraHomes] = useState<string[]>([]);
  const [buildModel, setBuildModel] = useState("");
  const [buildPolice, setBuildPolice] = useState(false);

  useEffect(() => {
    let alive = true;
    apiJson<GaragePayload>(`/api/garage?file=${encodeURIComponent(slot)}`)
      .then((res) => { if (alive) { setGarageData(res); setGarageError(""); } })
      .catch((r) => { if (alive) setGarageError(friendlyError(r).text); });
    return () => { alive = false; };
  }, [slot]);

  const stagedGarage = (edits.garage as { experimental?: boolean; drives?: Array<{ key: string; set: string | null }> } | undefined) || {};
  const stagedDrives = stagedGarage.drives || [];

  const stageDrive = (key: string, setHash: string | null) => {
    const rest = stagedDrives.filter((d) => d.key !== key);
    const nextDrives = [...rest, { key, set: setHash }];
    onStage({
      ...edits,
      garage: { ...stagedGarage, experimental: true, drives: nextDrives },
    });
  };

  const toggleHome = (id: string) => {
    setExtraHomes((prev) => (prev.includes(id) ? prev.filter((x) => x !== id) : [...prev, id]));
  };

  const stageSafehouse = () => {
    onStage({
      ...edits,
      restoreSafehouse: {
        experimental: true,
        ...(extraHomes.length ? { homes: extraHomes } : {}),
      },
    });
    push("Staged Key Lento house restore. Review & click Apply edits to save.", "success");
  };

  const house = garageData?.house;
  const driveEditable = (garageData?.vehicles || []).filter((v) => v.key && v.driveEdit && v.model);
  const driveSets = garageData?.drives?.sets || {};
  const driveOffers = garageData?.drives?.offers || {};

  return (
    <div className="grid gap-4 text-xs">
      <div className="flex flex-wrap items-center gap-2">
        <Button size="sm" variant="secondary" onClick={() => setShow3d((v) => !v)}>
          <Sparkles className="size-3.5" /> {show3d ? "Hide 3D Showroom" : "Open 3D Showroom"}
        </Button>
        <Button
          size="sm"
          variant="outline"
          onClick={async () => {
            try {
              setOut(await apiJson<unknown>(`/api/garage/buildpresets?file=${encodeURIComponent(slot)}`));
            } catch (reason) {
              push(friendlyError(reason).text, "error");
            }
          }}
        >
          Build presets
        </Button>
        <Button
          size="sm"
          variant="outline"
          onClick={async () => {
            try {
              setOut(await apiJson<unknown>("/api/garage/share", { body: { file: slot } }));
              push("Generated vehicle share codes.", "success");
            } catch (reason) {
              push(friendlyError(reason).text, "error");
            }
          }}
        >
          Export car share codes
        </Button>
      </div>
      {garageError ? <p className="rounded-lg border border-warn/35 bg-warn/10 px-3 py-2 text-warn">{garageError}</p> : null}
      {show3d ? <Garage3DHost /> : null}

      {/* Restore Jason's Key Lento house & story homes (v1.69 safehouse.py) */}
      {house ? (
        <div className="grid gap-2.5 rounded-lg border border-border bg-surface-2 p-3.5">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <strong className="text-foreground">Restore Jason’s Key Lento house (experimental)</strong>
              <p className="text-[11px] text-muted-foreground">
                State: {house.house || "unknown"} · owned: {house.owned ? "yes" : "no"} · estate flag: {house.estateOn ? "on" : "off"}
                {house.alreadyRestored ? " · already restored" : ""}
              </p>
            </div>
            {edits.restoreSafehouse ? <Badge variant="good">Staged</Badge> : null}
          </div>
          <p className="text-[11px] text-muted-foreground">
            For finished Chapter 5 saves. Restores property ownership, estate flag, and pre-fire content tags. Known caveats: roof holes from above, missing Dolores enclosure, and Lucia cannot sleep in the bed.
          </p>
          <div className="flex flex-wrap gap-3">
            {STORY_HOMES.map((home) => {
              const status = house.homes?.[home.id];
              return (
                <label key={home.id} className="flex cursor-pointer items-center gap-1.5 text-[11px]">
                  <input
                    type="checkbox"
                    disabled={status === "unknown"}
                    checked={extraHomes.includes(home.id)}
                    onChange={() => toggleHome(home.id)}
                  />
                  <span>{home.label}</span>
                  {status ? <Badge variant={status === "open" ? "good" : "outline"}>{status}</Badge> : null}
                </label>
              );
            })}
          </div>
          <Button
            size="sm"
            variant="secondary"
            className="w-fit"
            disabled={!house.restorable && extraHomes.length === 0}
            onClick={stageSafehouse}
          >
            Stage house restore
          </Button>
        </div>
      ) : null}

      {/* Drive sets (v1.69 garagedrive.py) */}
      {driveEditable.length > 0 ? (
        <div className="grid gap-2.5 rounded-lg border border-border bg-surface-2 p-3.5">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <strong className="text-foreground">Drive sets — parked car handling (experimental)</strong>
              <p className="text-[11px] text-muted-foreground">Switch which wheels a parked car drives using compatible GTA VI handling sets.</p>
            </div>
            {stagedDrives.length > 0 ? <Badge variant="good">{stagedDrives.length} staged</Badge> : null}
          </div>
          <div className="grid gap-2 md:grid-cols-2">
            {driveEditable.slice(0, 24).map((car) => {
              const key = String(car.key);
              const offers = driveOffers[String(car.model)] || [];
              const staged = stagedDrives.find((d) => d.key === key);
              const current = staged ? (staged.set ?? "") : (car.driveSet || "");
              return (
                <div key={key} className="grid gap-1.5 rounded border border-border bg-card/70 p-2.5">
                  <div className="flex items-center justify-between gap-2">
                    <strong className="truncate text-foreground">{car.label || car.modelName || key}</strong>
                    {staged ? <Badge variant="good">Staged</Badge> : null}
                  </div>
                  <Select
                    value={current}
                    onChange={(e) => stageDrive(key, e.target.value || null)}
                    className="h-8 text-xs"
                  >
                    <option value="">Car’s own handling</option>
                    {offers.map((setHash) => {
                      const info = driveSets[setHash];
                      const driveType = !info ? "" : info.share === 0 ? "RWD" : info.share === 1000 ? "FWD" : `AWD ${Math.round(info.share / 10)}% front`;
                      return (
                        <option key={setHash} value={setHash}>
                          {info ? `${info.label} (${driveType} · ${info.torque} Nm · ${info.top} km/h)` : setHash}
                        </option>
                      );
                    })}
                  </Select>
                </div>
              );
            })}
          </div>
        </div>
      ) : null}

      {/* Added car part lookup (v1.68 /api/garage/build) */}
      <div className="flex flex-wrap items-center gap-2">
        <Input
          placeholder="8-hex model hash (e.g. from Vehicles list)…"
          value={buildModel}
          onChange={(e) => setBuildModel(e.target.value)}
          className="h-8 max-w-xs text-xs"
        />
        <label className="flex items-center gap-1.5 text-[11px] text-muted-foreground">
          <input type="checkbox" checked={buildPolice} onChange={(e) => setBuildPolice(e.target.checked)} />
          Police
        </label>
        <Button
          size="sm"
          variant="outline"
          disabled={!buildModel.trim()}
          onClick={async () => {
            try {
              setOut(
                await apiJson<unknown>(
                  `/api/garage/build?model=${encodeURIComponent(buildModel.trim())}&police=${buildPolice ? "1" : "0"}`,
                ),
              );
            } catch (reason) {
              push(friendlyError(reason).text, "error");
            }
          }}
        >
          Inspect build parts
        </Button>
      </div>

      <div className="flex gap-2">
        <Input placeholder="Paste vehicle share code to preview import…" value={shareCode} onChange={(e) => setShareCode(e.target.value)} />
        <Button
          size="sm"
          disabled={!shareCode.trim()}
          onClick={async () => {
            try {
              setOut(await apiJson<unknown>("/api/garage/import", { body: { file: slot, code: shareCode.trim() } }));
              push("Vehicle code checked.", "success");
            } catch (reason) {
              push(friendlyError(reason).text, "error");
            }
          }}
        >
          Preview import
        </Button>
      </div>
      {out ? <JsonPanel data={out} maxHeight="260px" /> : null}
      <RemoteDataSection endpoint="/api/garage" title="Garages & vehicles" slot={slot} />
    </div>
  );
}

export function RawSaveDataSection({ slot }: { slot: string }) {
  const [sections, setSections] = useState<Array<{ id?: string; name?: string; hex?: string }>>([]);
  const [section, setSection] = useState("");
  const [pathText, setPathText] = useState("[]");
  const [offset, setOffset] = useState(0);
  const [node, setNode] = useState<unknown>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    apiJson<{ sections?: Array<{ id?: string; name?: string; hex?: string }> }>(`/api/savedata?file=${encodeURIComponent(slot)}`)
      .then((res) => {
        const list = res.sections || [];
        setSections(list);
        if (list[0]) setSection(String(list[0].hex || list[0].id || ""));
      })
      .catch((r) => setError(friendlyError(r).text));
  }, [slot]);

  const inspect = async () => {
    setError("");
    try {
      const res = await apiJson<unknown>(
        `/api/savedata?file=${encodeURIComponent(slot)}&section=${encodeURIComponent(section)}&path=${encodeURIComponent(pathText)}&offset=${offset}`,
      );
      setNode(res);
    } catch (reason) {
      setError(friendlyError(reason).text);
    }
  };

  return (
    <div className="grid gap-3 text-xs">
      <div className="flex flex-wrap items-center gap-2">
        <Select value={section} onChange={(e) => setSection(e.target.value)} className="h-8 text-xs">
          {sections.map((s) => {
            const val = String(s.hex || s.id || s.name);
            return <option key={val} value={val}>{s.name || val}</option>;
          })}
        </Select>
        <Input value={pathText} onChange={(e) => setPathText(e.target.value)} placeholder='JSON path e.g. []' className="h-8 w-44 font-mono text-xs" />
        <Input type="number" min={0} step={200} value={offset} onChange={(e) => setOffset(Number(e.target.value) || 0)} className="h-8 w-28 text-xs" />
        <Button size="sm" onClick={() => void inspect()}>Browse</Button>
      </div>
      {error ? <p className="text-warn">{error}</p> : null}
      {node ? <JsonPanel data={node} maxHeight="440px" /> : null}
    </div>
  );
}

export function CompletionSection({ slot, edits, onStage }: { slot: string; edits: StagedEdits; onStage: (next: StagedEdits) => void }) {
  const { push } = useToast();
  const [preview, setPreview] = useState<unknown>(null);

  return (
    <div className="grid gap-3 text-xs">
      <div className="flex flex-wrap gap-2">
        <Button
          size="sm"
          variant="secondary"
          onClick={async () => {
            try {
              const res = await apiJson<unknown>("/api/preview", { body: { file: slot, ...edits } });
              setPreview(res);
              push("Generated 100% checklist preview.", "success");
            } catch (reason) {
              push(friendlyError(reason).text, "error");
            }
          }}
        >
          <ShieldCheck className="size-3.5" /> Preview 100% checklist
        </Button>
        <Button
          size="sm"
          variant="outline"
          onClick={() => onStage({ ...edits, completion: { ...(edits.completion || {}), stunts: true } })}
        >
          Stage stunt completion
        </Button>
        <a
          href={`/api/progress-export?file=${encodeURIComponent(slot)}&format=json`}
          className="inline-flex h-8 items-center gap-1.5 rounded-md border border-border bg-secondary px-3 text-xs font-medium text-foreground hover:bg-accent"
        >
          <Download className="size-3.5" /> Export JSON
        </a>
        <a
          href={`/api/progress-export?file=${encodeURIComponent(slot)}&format=csv`}
          className="inline-flex h-8 items-center gap-1.5 rounded-md border border-border bg-secondary px-3 text-xs font-medium text-foreground hover:bg-accent"
        >
          <Download className="size-3.5" /> Export CSV
        </a>
      </div>
      {preview ? <JsonPanel data={preview} maxHeight="240px" /> : null}
      <RemoteDataSection endpoint="/api/completion" title="Completion & stunts" slot={slot} />
    </div>
  );
}

export function FixProblemSection({
  state,
  slot,
  onNavigate,
  onRefresh,
}: {
  state: GarageState | null;
  slot: string;
  onNavigate: (route: string) => void;
  onRefresh: () => Promise<GarageState | null>;
}) {
  const { push } = useToast();
  return (
    <div className="grid gap-3 text-xs md:grid-cols-2">
      <div className="grid gap-2 rounded-lg border border-border bg-surface-2 p-4">
        <strong className="text-sm text-foreground">Astra XO Save & Vehicle Doctor</strong>
        <p className="text-muted-foreground">Scan for missing trunks, trackers, and story mismatches in Workbench.</p>
        <Button size="sm" className="w-fit" onClick={() => onNavigate("doctor")}>
          <Sparkles className="size-3.5" /> Open Doctor
        </Button>
      </div>
      <div className="grid gap-2 rounded-lg border border-border bg-surface-2 p-4">
        <strong className="text-sm text-foreground">Re-pack flagged save</strong>
        <p className="text-muted-foreground">Run Save Garage’s cloud-check re-pack on the selected slot.</p>
        <Button
          size="sm"
          variant="secondary"
          className="w-fit"
          onClick={async () => {
            try {
              await apiJson("/api/cloud-fix", { body: { files: [slot], selectionId: state?.selectionId } });
              await onRefresh();
              push("Started re-packing save.", "success");
            } catch (reason) {
              push(friendlyError(reason).text, "error");
            }
          }}
        >
          <Wrench className="size-3.5" /> Re-pack slot
        </Button>
      </div>
    </div>
  );
}
