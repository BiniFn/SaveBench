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

  const stageMoney = (item: Record<string, unknown>, value: number) => {
    const key = `${item.inv}:${item.idx}:${item.kind}`;
    const rest = edits.money.filter((m) => `${m.inv}:${m.idx}:${m.kind}` !== key);
    const entry: Record<string, unknown> = {
      inv: item.inv,
      idx: item.idx,
      kind: item.kind,
      value: Math.max(0, Math.round(value)),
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
          const currentVal = typeof staged?.value === "number" ? staged.value : Number(item.value ?? 0);
          const max = experimentalStacks && typeof item.maxStacks === "number"
            ? item.maxStacks
            : typeof item.max === "number"
              ? item.max
              : 999999999;
          return (
            <div key={`${id}-${index}`} className="grid gap-2 rounded-lg border border-border bg-surface-2 p-3.5 text-xs">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <strong className="capitalize text-foreground">{String(item.kind || "Balance").replaceAll("_", " ")}</strong>
                <div className="flex items-center gap-1.5">
                  {item.tier ? <Badge variant="outline">{String(item.tier)}</Badge> : null}
                  {item.experimental ? <Badge variant="warn">Experimental</Badge> : null}
                  {staged ? <Badge variant="good">Staged</Badge> : null}
                </div>
              </div>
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

export function WardrobeSection({ slot }: { slot: string }) {
  const { push } = useToast();
  const [character, setCharacter] = useState("lucia");
  const [show3d, setShow3d] = useState(false);
  const [customJson, setCustomJson] = useState("");
  const [checkOut, setCheckOut] = useState<unknown>(null);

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
          <Button size="sm" variant="secondary" onClick={() => setShow3d((v) => !v)}>
            <Sparkles className="size-3.5" /> {show3d ? "Hide 3D Wardrobe" : "Open 3D Wardrobe"}
          </Button>
        </div>
      </div>

      {show3d ? <Wardrobe3DHost slot={slot} character={character} /> : null}
      {checkOut ? <JsonPanel data={checkOut} maxHeight="220px" /> : null}

      <div className="grid gap-2 rounded-lg border border-border bg-surface-2 p-3">
        <strong className="text-foreground">Add custom character look (Kerosene)</strong>
        <Textarea placeholder='Paste Kerosene custom character INI or JSON…' value={customJson} onChange={(e) => setCustomJson(e.target.value)} />
        <Button
          size="sm"
          className="w-fit"
          disabled={!customJson.trim()}
          onClick={async () => {
            try {
              const res = await apiJson<unknown>("/api/charlooks/custom", { body: { text: customJson } });
              setCheckOut(res);
              push("Parsed custom look.", "success");
            } catch (reason) {
              push(friendlyError(reason).text, "error");
            }
          }}
        >
          Validate custom look
        </Button>
      </div>
    </div>
  );
}

export function GarageSection({ slot }: { slot: string }) {
  const { push } = useToast();
  const [show3d, setShow3d] = useState(false);
  const [shareCode, setShareCode] = useState("");
  const [out, setOut] = useState<unknown>(null);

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
      {show3d ? <Garage3DHost /> : null}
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
