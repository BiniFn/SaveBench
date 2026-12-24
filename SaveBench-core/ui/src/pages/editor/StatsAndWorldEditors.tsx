import { useCallback, useEffect, useMemo, useState } from "react";
import { Check, Download, RefreshCw, Search, ShieldCheck, Sparkles, Wrench } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input, Select } from "@/components/ui/input";
import { Progress } from "@/components/ui/progress";
import { Switch } from "@/components/ui/switch";
import { useToast } from "@/components/ui/toast";
import { apiJson, friendlyError, type GarageState } from "@/lib/garage-api";
import type { StagedEdits } from "./MoneyAndCombat";
import { TeleportMapHost } from "./ViewerHosts";

type StatEntry = { owner: number; group: string; row: number; base: number; qual: number; type: string; value: number | boolean };
type FeaturedStat = { id: string; category?: string; label: string; help?: string; risk?: string; unit?: string; max?: number; entries?: StatEntry[] };

export function StatsSection({
  detail,
  edits,
  onStage,
}: {
  detail: Record<string, unknown> | null;
  edits: StagedEdits;
  onStage: (next: StagedEdits) => void;
}) {
  const featured = useMemo(
    () => (Array.isArray(detail?.featured) ? (detail.featured as FeaturedStat[]) : []),
    [detail],
  );
  const [query, setQuery] = useState("");
  const [category, setCategory] = useState("all");

  const categories = useMemo(() => {
    const s = new Set<string>();
    featured.forEach((f) => { if (f.category) s.add(f.category); });
    return ["all", ...Array.from(s)];
  }, [featured]);

  const ownerName = (o: number) => (o === 1 ? "Lucia" : o === 2 ? "Jason" : "Total");

  const stageEntry = (entry: StatEntry, label: string, newValue: number | boolean) => {
    const key = `${entry.group}:${entry.row}`;
    const rest = edits.stats.filter((s) => `${s.group}:${s.row}` !== key);
    onStage({
      ...edits,
      stats: [
        ...rest,
        {
          group: entry.group,
          row: entry.row,
          base: entry.base,
          qual: entry.qual,
          owner: entry.owner,
          value: entry.value,
          newValue,
          label,
        },
      ],
    });
  };

  const q = query.trim().toLocaleLowerCase();
  const filtered = featured.filter(
    (f) => (category === "all" || f.category === category) && (!q || f.label.toLocaleLowerCase().includes(q) || String(f.help || "").toLocaleLowerCase().includes(q)),
  );

  if (!featured.length) {
    return <p className="text-xs text-muted-foreground">Loading featured stats…</p>;
  }

  return (
    <div className="grid gap-3 text-xs">
      <div className="flex flex-wrap items-center gap-2">
        <div className="relative min-w-[220px] flex-1">
          <Search className="pointer-events-none absolute top-2 left-2.5 size-4 text-muted-foreground" />
          <Input placeholder={`Search ${featured.length} featured stats…`} value={query} onChange={(e) => setQuery(e.target.value)} className="h-8 pl-8 text-xs" />
        </div>
        <Select value={category} onChange={(e) => setCategory(e.target.value)} className="h-8 w-40 text-xs">
          {categories.map((c) => <option key={c} value={c}>{c === "all" ? "All categories" : c}</option>)}
        </Select>
      </div>

      <div className="grid gap-2.5 md:grid-cols-2">
        {filtered.map((stat) => {
          const entries = stat.entries || [];
          return (
            <div key={stat.id} className="grid gap-2 rounded-lg border border-border bg-surface-2 p-3.5">
              <div className="flex items-start justify-between gap-2">
                <div>
                  <strong className="text-foreground">{stat.label}</strong>
                  {stat.help ? <p className="mt-0.5 line-clamp-2 text-[11px] text-muted-foreground">{stat.help}</p> : null}
                </div>
                {stat.risk ? <Badge variant={stat.risk === "tested" ? "good" : "warn"}>{stat.risk}</Badge> : null}
              </div>
              <div className="grid gap-1.5">
                {entries.map((entry) => {
                  const key = `${entry.group}:${entry.row}`;
                  const staged = edits.stats.find((s) => `${s.group}:${s.row}` === key);
                  const currentVal = staged ? staged.newValue : entry.value;
                  return (
                    <div key={key} className="flex items-center justify-between gap-2 rounded bg-card/60 px-2.5 py-1.5">
                      <span className="text-[11px] text-muted-foreground">{ownerName(entry.owner)}</span>
                      {entry.type === "bool" ? (
                        <Switch
                          checked={Boolean(currentVal)}
                          onCheckedChange={(checked) => stageEntry(entry, stat.label, checked)}
                          aria-label={`${stat.label} (${ownerName(entry.owner)})`}
                        />
                      ) : (
                        <div className="flex items-center gap-1.5">
                          <Input
                            type="number"
                            value={Number(currentVal ?? 0)}
                            max={stat.max}
                            onChange={(e) => {
                              const raw = entry.type === "float" ? Number(e.target.value) : Math.round(Number(e.target.value));
                              if (Number.isFinite(raw)) stageEntry(entry, stat.label, Math.max(0, raw));
                            }}
                            className="h-7 w-28 font-mono text-xs"
                          />
                          {typeof stat.max === "number" ? (
                            <Button size="sm" variant="ghost" onClick={() => stageEntry(entry, stat.label, stat.max!)}>Max</Button>
                          ) : null}
                        </div>
                      )}
                    </div>
                  );
                })}
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
}

type StatsPayload = {
  groups?: Array<{ key: string; type: string; base: number[]; qual: number[]; owner: number[]; value: Array<number | boolean> }>;
  names?: { base?: Array<string | null>; qual?: Array<string | null>; owner?: Array<string | null> };
  labels?: Record<string, string>;
  protected?: Record<string, number[]>;
};

export function AllStatsSection({
  slot,
  edits,
  onStage,
}: {
  slot: string;
  edits: StagedEdits;
  onStage: (next: StagedEdits) => void;
}) {
  const [data, setData] = useState<StatsPayload | null>(null);
  const [error, setError] = useState("");
  const [query, setQuery] = useState("");
  const [groupFilter, setGroupFilter] = useState("all");

  useEffect(() => {
    let alive = true;
    apiJson<StatsPayload>(`/api/stats?file=${encodeURIComponent(slot)}`)
      .then((res) => { if (alive) { setData(res); setError(""); } })
      .catch((r) => { if (alive) setError(friendlyError(r).text); });
    return () => { alive = false; };
  }, [slot]);

  const rows = useMemo(() => {
    if (!data?.groups) return [];
    const baseNames = data.names?.base || [];
    const qualNames = data.names?.qual || [];
    const ownerNames = data.names?.owner || [];
    const labels = data.labels || {};
    const q = query.trim().toLocaleLowerCase();
    const out: Array<{ group: string; type: string; row: number; base: number; qual: number; owner: number; value: number | boolean; label: string; ownerLabel: string; isProtected: boolean }> = [];
    for (const g of data.groups) {
      if (groupFilter !== "all" && g.key !== groupFilter) continue;
      const prot = new Set(data.protected?.[g.key] || []);
      for (let i = 0; i < g.value.length; i += 1) {
        const b = g.base[i];
        const qual = g.qual[i];
        const o = g.owner[i];
        const label = labels[`${g.key}:${b}:${qual}`] || labels[`${g.key}:${b}`] || `${baseNames[b] || `#${b}`}${qualNames[qual] ? ` · ${qualNames[qual]}` : ""}`;
        if (q && !label.toLocaleLowerCase().includes(q) && !String(g.value[i]).toLocaleLowerCase().includes(q)) continue;
        out.push({
          group: g.key,
          type: g.type,
          row: i,
          base: b,
          qual,
          owner: o,
          value: g.value[i],
          label,
          ownerLabel: ownerNames[o] || (o === 1 ? "Lucia" : o === 2 ? "Jason" : "Total"),
          isProtected: prot.has(b),
        });
        if (out.length >= 150) return out;
      }
    }
    return out;
  }, [data, query, groupFilter]);

  const stageRow = (r: (typeof rows)[number], newValue: number | boolean) => {
    const key = `${r.group}:${r.row}`;
    const rest = edits.stats.filter((s) => `${s.group}:${s.row}` !== key);
    onStage({
      ...edits,
      stats: [...rest, { group: r.group, row: r.row, base: r.base, qual: r.qual, owner: r.owner, value: r.value, newValue, label: r.label }],
    });
  };

  if (error) return <p className="text-xs text-warn">{error}</p>;
  if (!data) return <p className="text-xs text-muted-foreground">Reading all stats…</p>;

  return (
    <div className="grid gap-3 text-xs">
      <div className="flex flex-wrap items-center gap-2">
        <div className="relative min-w-[220px] flex-1">
          <Search className="pointer-events-none absolute top-2 left-2.5 size-4 text-muted-foreground" />
          <Input placeholder="Search all stats by name or hash (shows first 150 matches)…" value={query} onChange={(e) => setQuery(e.target.value)} className="h-8 pl-8 text-xs" />
        </div>
        <Select value={groupFilter} onChange={(e) => setGroupFilter(e.target.value)} className="h-8 w-44 text-xs">
          <option value="all">All groups ({data.groups?.length || 0})</option>
          {(data.groups || []).map((g) => (
            <option key={g.key} value={g.key}>{g.key} ({g.type} · {g.value.length})</option>
          ))}
        </Select>
      </div>

      <div className="grid max-h-[520px] gap-1.5 overflow-auto">
        {rows.map((r) => {
          const key = `${r.group}:${r.row}`;
          const staged = edits.stats.find((s) => `${s.group}:${s.row}` === key);
          const cur = staged ? staged.newValue : r.value;
          return (
            <div key={key} className={`flex flex-wrap items-center justify-between gap-2 rounded-lg border px-3 py-2 ${staged ? "border-good/50 bg-good/5" : "border-border bg-surface-2"}`}>
              <div className="min-w-0 flex-1">
                <strong className="block truncate text-foreground">{r.label}</strong>
                <small className="text-[10px] text-muted-foreground">{r.ownerLabel} · {r.group} · row {r.row} ({r.type})</small>
              </div>
              {r.isProtected ? (
                <Badge variant="outline">Protected (use Money)</Badge>
              ) : r.type === "bool" ? (
                <Switch checked={Boolean(cur)} onCheckedChange={(v) => stageRow(r, v)} aria-label={r.label} />
              ) : (
                <Input
                  type="number"
                  value={Number(cur ?? 0)}
                  onChange={(e) => {
                    const n = r.type === "float" ? Number(e.target.value) : Math.round(Number(e.target.value));
                    if (Number.isFinite(n)) stageRow(r, Math.max(0, n));
                  }}
                  className="h-7 w-32 font-mono text-xs"
                />
              )}
            </div>
          );
        })}
      </div>
    </div>
  );
}

type WorldPayload = {
  clock?: { year?: number; month?: number; day?: number; hour?: number; minute?: number; second?: number };
  health?: number;
  healthMax?: number;
  armour?: number;
  armourMax?: number;
  player?: { characters?: Array<{ key: string; name: string; meter?: number; skills?: number[]; profile?: number }> };
  levels?: { characters?: Record<string, Record<string, { value?: number; max?: number; label?: string }>> };
  growth?: { characters?: Record<string, { capacities?: Record<string, { value?: number; max?: number; label?: string }> }> };
  fog?: { known?: boolean; missing?: number; mapTotal?: number };
  radio?: { lockedMusic?: number; lockedTalk?: number; vault?: boolean };
  teleport?: { spots?: Array<{ id: string; label: string; area?: string; x: number; y: number; z: number; kind?: string }> };
};

export function WorldSection({
  slot,
  edits,
  onStage,
}: {
  slot: string;
  edits: StagedEdits;
  onStage: (next: StagedEdits) => void;
}) {
  const [world, setWorld] = useState<WorldPayload | null>(null);
  const [error, setError] = useState("");
  const [hour, setHour] = useState("12");
  const [minute, setMinute] = useState("0");
  const [health, setHealth] = useState("250");

  useEffect(() => {
    let alive = true;
    apiJson<WorldPayload>(`/api/world?file=${encodeURIComponent(slot)}`)
      .then((res) => {
        if (!alive) return;
        setWorld(res);
        setHour(String(res.clock?.hour ?? 12));
        setMinute(String(res.clock?.minute ?? 0));
        setHealth(String(Math.round(res.health ?? 250)));
        setError("");
      })
      .catch((r) => { if (alive) setError(friendlyError(r).text); });
    return () => { alive = false; };
  }, [slot]);

  const wEdit = (edits.world || {}) as Record<string, unknown>;
  const stageWorld = (patch: Record<string, unknown>) => {
    onStage({ ...edits, world: { ...wEdit, ...patch } });
  };

  if (error) return <p className="text-xs text-warn">{error}</p>;
  if (!world) return <p className="text-xs text-muted-foreground">Reading world state…</p>;

  return (
    <div className="grid gap-4 text-xs">
      {/* Time, Health, Armour */}
      <div className="grid gap-3 md:grid-cols-3">
        <div className="grid gap-2 rounded-lg border border-border bg-surface-2 p-3.5">
          <strong className="text-foreground">Time of day</strong>
          <div className="flex items-center gap-2">
            <Input type="number" min={0} max={23} value={hour} onChange={(e) => setHour(e.target.value)} className="h-8 text-xs" />
            <span>:</span>
            <Input type="number" min={0} max={59} value={minute} onChange={(e) => setMinute(e.target.value)} className="h-8 text-xs" />
          </div>
          <Button size="sm" variant="secondary" onClick={() => stageWorld({ time: { hour: Math.min(23, Math.max(0, Number(hour) || 0)), minute: Math.min(59, Math.max(0, Number(minute) || 0)) } })}>
            Stage time
          </Button>
        </div>

        <div className="grid gap-2 rounded-lg border border-border bg-surface-2 p-3.5">
          <strong className="text-foreground">Health (max {world.healthMax ?? 250})</strong>
          <Input type="number" min={1} max={world.healthMax ?? 250} value={health} onChange={(e) => setHealth(e.target.value)} className="h-8 text-xs" />
          <div className="flex gap-2">
            <Button size="sm" variant="secondary" onClick={() => stageWorld({ health: Math.max(1, Math.min(world.healthMax ?? 250, Number(health) || 100)) })}>Stage</Button>
            <Button size="sm" variant="outline" onClick={() => { setHealth(String(world.healthMax ?? 250)); stageWorld({ health: world.healthMax ?? 250 }); }}>Max</Button>
          </div>
        </div>

        <div className="grid gap-2 rounded-lg border border-border bg-surface-2 p-3.5">
          <strong className="text-foreground">Armour ({Math.round(world.armour ?? 0)} / {Math.round(world.armourMax ?? 150)})</strong>
          <p className="text-[11px] text-muted-foreground">Refills every armour piece on both characters.</p>
          <Button size="sm" variant="secondary" onClick={() => stageWorld({ armour: "full" })}>Fill all armour</Button>
        </div>
      </div>

      {/* Character skills, meter & bulletproof vest */}
      <div className="grid gap-3 md:grid-cols-2">
        {(world.player?.characters || []).map((ch) => (
          <div key={ch.key} className="grid gap-2 rounded-lg border border-border bg-surface-2 p-3.5">
            <strong className="text-sm text-foreground">{ch.name}</strong>
            <p className="text-[11px] text-muted-foreground">Meter: {ch.meter ?? "—"} · Profile: {ch.profile ?? "—"}</p>
            <div className="flex flex-wrap gap-2">
              <Button size="sm" variant="secondary" onClick={() => stageWorld({ [ch.key]: { ...((wEdit[ch.key] as Record<string, unknown>) || {}), meter: "full", skills: 99 } })}>
                Max meter &amp; skills (99)
              </Button>
              <Button size="sm" variant="outline" onClick={() => stageWorld({ [ch.key]: { ...((wEdit[ch.key] as Record<string, unknown>) || {}), vest: true } })}>
                Wear bulletproof vest
              </Button>
            </div>
          </div>
        ))}
      </div>

      {/* Growth capacities (Health / Stamina / Melee / Focus) */}
      {world.growth?.characters ? (
        <div className="grid gap-2.5 rounded-lg border border-border bg-surface-2 p-3.5">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <strong className="text-foreground">Capacity bars (Health, Stamina, Melee, Focus)</strong>
              <p className="text-[11px] text-muted-foreground">Sets both attribute copies and stats rank/points together (max 100).</p>
            </div>
            <Button
              size="sm"
              variant="secondary"
              onClick={() =>
                stageWorld({
                  growth: {
                    lucia: { healthmax: 100, staminamax: 100, meleestaminamax: 100, specialabilitymax: 100 },
                    jason: { healthmax: 100, staminamax: 100, meleestaminamax: 100, specialabilitymax: 100 },
                  },
                })
              }
            >
              Max all capacities (100)
            </Button>
          </div>
        </div>
      ) : null}

      {/* One-click world utilities */}
      <div className="flex flex-wrap gap-2">
        <Button size="sm" variant="outline" onClick={() => stageWorld({ fog: "known" })}>
          <Sparkles className="size-3.5" /> Reveal entire map (Fog)
        </Button>
        <Button size="sm" variant="outline" onClick={() => stageWorld({ radio: { unlock: "all", vault: true } })}>
          Unlock all radio &amp; vault
        </Button>
        <Button size="sm" variant="outline" onClick={() => stageWorld({ news: { read: "all" } })}>
          Mark all news read
        </Button>
      </div>

      {Object.keys(wEdit).length > 0 ? (
        <div className="rounded-lg border border-good/40 bg-good/10 px-3 py-2 text-[11px] text-good">
          Staged world changes: {Object.keys(wEdit).join(", ")}
        </div>
      ) : null}
    </div>
  );
}

export function TeleportSection({
  slot,
  edits,
  onStage,
}: {
  slot: string;
  edits: StagedEdits;
  onStage: (next: StagedEdits) => void;
}) {
  const { push } = useToast();
  const [x, setX] = useState("0");
  const [y, setY] = useState("0");
  const [z, setZ] = useState("0");
  const [ground, setGround] = useState("");
  const [spots, setSpots] = useState<Array<{ id: string; label: string; area?: string; x: number; y: number; z: number }>>([]);
  const [selectedSpot, setSelectedSpot] = useState("");

  useEffect(() => {
    let alive = true;
    apiJson<WorldPayload>(`/api/world?file=${encodeURIComponent(slot)}`)
      .then((res) => { if (alive) setSpots(res.teleport?.spots || []); })
      .catch(() => {});
    return () => { alive = false; };
  }, [slot]);

  const stageTeleport = (payload: Record<string, unknown>) => {
    const wEdit = (edits.world || {}) as Record<string, unknown>;
    onStage({ ...edits, world: { ...wEdit, teleport: payload } });
    push("Staged teleport destination. Click Apply edits to save.", "success");
  };

  const lookupGround = async () => {
    try {
      const res = await apiJson<Record<string, unknown>>(
        `/api/teleport/ground?x=${encodeURIComponent(x)}&y=${encodeURIComponent(y)}`,
      );
      if (typeof res.z === "number") setZ(String(res.z.toFixed(2)));
      setGround(JSON.stringify(res));
      push("Resolved ground height.", "success");
    } catch (reason) {
      push(friendlyError(reason).text, "error");
    }
  };

  return (
    <div className="grid gap-4 text-xs">
      <div className="flex flex-wrap items-end gap-2">
        <label className="grid min-w-[220px] flex-1 gap-1">
          <span className="text-muted-foreground">Quick save spots ({spots.length})</span>
          <Select value={selectedSpot} onChange={(e) => setSelectedSpot(e.target.value)} className="h-8 text-xs">
            <option value="">Choose a game spot…</option>
            {spots.map((sp) => (
              <option key={sp.id} value={sp.id}>
                {sp.label}{sp.area ? ` — ${sp.area}` : ""} ({Math.round(sp.x)}, {Math.round(sp.y)})
              </option>
            ))}
          </Select>
        </label>
        <Button size="sm" variant="secondary" disabled={!selectedSpot} onClick={() => stageTeleport({ spot: selectedSpot })}>
          Stage spot
        </Button>
      </div>

      <div className="grid gap-2 md:grid-cols-[1fr_1fr_1fr_auto_auto]">
        <label className="grid gap-1"><span className="text-muted-foreground">X</span><Input value={x} onChange={(e) => setX(e.target.value)} className="font-mono" /></label>
        <label className="grid gap-1"><span className="text-muted-foreground">Y</span><Input value={y} onChange={(e) => setY(e.target.value)} className="font-mono" /></label>
        <label className="grid gap-1"><span className="text-muted-foreground">Z</span><Input value={z} onChange={(e) => setZ(e.target.value)} className="font-mono" /></label>
        <Button className="self-end" variant="outline" onClick={() => void lookupGround()}>Ground Z</Button>
        <Button className="self-end" variant="secondary" onClick={() => stageTeleport({ custom: { x: Number(x), y: Number(y), z: Number(z) } })}>Stage X/Y/Z</Button>
      </div>
      {ground ? <p className="rounded bg-surface-2 px-3 py-1.5 font-mono text-[11px] text-muted-foreground">{ground}</p> : null}
      <TeleportMapHost
        onPick={(coords) => {
          setX(coords.x.toFixed(2));
          setY(coords.y.toFixed(2));
          if (typeof coords.z === "number") setZ(coords.z.toFixed(2));
        }}
      />
    </div>
  );
}

export function MissionsSection({ slot }: { slot: string }) {
  const [data, setData] = useState<{ percent?: number; chapter?: number; chapters?: Array<{ n: number; done: number; of: number }>; missions?: Array<{ id: string; title: string; chapter?: number; done?: boolean; optional?: boolean }> } | null>(null);
  const [query, setQuery] = useState("");
  const [error, setError] = useState("");

  useEffect(() => {
    let alive = true;
    apiJson<NonNullable<typeof data>>(`/api/missions?file=${encodeURIComponent(slot)}`)
      .then((res) => { if (alive) { setData(res); setError(""); } })
      .catch((r) => { if (alive) setError(friendlyError(r).text); });
    return () => { alive = false; };
  }, [slot]);

  if (error) return <p className="text-xs text-warn">{error}</p>;
  if (!data) return <p className="text-xs text-muted-foreground">Reading missions…</p>;

  const q = query.trim().toLocaleLowerCase();
  const missions = (data.missions || []).filter((m) => !q || m.title.toLocaleLowerCase().includes(q));

  return (
    <div className="grid gap-4 text-xs">
      <div className="grid gap-2 md:grid-cols-5">
        {(data.chapters || []).map((ch) => (
          <div key={ch.n} className="grid gap-1 rounded-lg border border-border bg-surface-2 p-2.5">
            <div className="flex justify-between"><strong>Ch. {ch.n}</strong><span>{ch.done}/{ch.of}</span></div>
            <Progress value={ch.done} max={Math.max(1, ch.of)} tone={ch.done >= ch.of ? "good" : "default"} />
          </div>
        ))}
      </div>
      <div className="relative">
        <Search className="pointer-events-none absolute top-2 left-2.5 size-4 text-muted-foreground" />
        <Input placeholder={`Filter ${data.missions?.length || 0} missions (${data.percent ?? 0}% complete)…`} value={query} onChange={(e) => setQuery(e.target.value)} className="h-8 pl-8 text-xs" />
      </div>
      <div className="grid max-h-[420px] gap-1.5 overflow-auto md:grid-cols-2">
        {missions.map((m) => (
          <div key={m.id} className="flex items-center justify-between gap-2 rounded border border-border bg-surface-2 px-3 py-2">
            <div className="min-w-0">
              <strong className="block truncate text-foreground">{m.title}</strong>
              <small className="text-[10px] text-muted-foreground">Chapter {m.chapter ?? "?"}{m.optional ? " · Optional" : ""}</small>
            </div>
            <Badge variant={m.done ? "good" : "outline"}>{m.done ? "Done" : "Pending"}</Badge>
          </div>
        ))}
      </div>
    </div>
  );
}

export function TrophiesSection({ slot }: { slot: string }) {
  const [data, setData] = useState<{ summary?: { total?: number; settableDone?: number; settable?: number }; trophies?: Array<{ id: string; name: string; grade?: string; req?: string; done?: boolean; earned?: boolean }> } | null>(null);
  const [query, setQuery] = useState("");
  const [error, setError] = useState("");

  useEffect(() => {
    let alive = true;
    apiJson<NonNullable<typeof data>>(`/api/trophies?file=${encodeURIComponent(slot)}`)
      .then((res) => { if (alive) { setData(res); setError(""); } })
      .catch((r) => { if (alive) setError(friendlyError(r).text); });
    return () => { alive = false; };
  }, [slot]);

  if (error) return <p className="text-xs text-warn">{error}</p>;
  if (!data) return <p className="text-xs text-muted-foreground">Reading trophies…</p>;

  const q = query.trim().toLocaleLowerCase();
  const list = (data.trophies || []).filter((t) => !q || t.name.toLocaleLowerCase().includes(q) || String(t.req || "").toLocaleLowerCase().includes(q));

  return (
    <div className="grid gap-3 text-xs">
      <div className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-border bg-surface-2 p-3">
        <span><strong>{data.summary?.total ?? 0}</strong> trophies · settable done: <strong>{data.summary?.settableDone ?? 0} / {data.summary?.settable ?? 0}</strong></span>
        <Input placeholder="Filter trophies…" value={query} onChange={(e) => setQuery(e.target.value)} className="h-7 w-56 text-xs" />
      </div>
      <div className="grid max-h-[440px] gap-2 overflow-auto md:grid-cols-2">
        {list.map((t) => {
          const done = Boolean(t.done ?? t.earned);
          return (
            <div key={t.id} className="flex items-start justify-between gap-2 rounded-lg border border-border bg-surface-2 p-3">
              <div className="min-w-0">
                <strong className="block truncate text-foreground">{t.name}</strong>
                {t.req ? <small className="text-[11px] text-muted-foreground">{t.req}</small> : null}
              </div>
              <div className="flex shrink-0 items-center gap-1.5">
                {t.grade ? <Badge variant="outline">{t.grade}</Badge> : null}
                <Badge variant={done ? "good" : "outline"}>{done ? "Done" : "Locked"}</Badge>
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
}

const COMPLETION_QUICK: Array<{ key: string; label: string; value: unknown }> = [
  { key: "compendium", label: "Compendium", value: "all" },
  { key: "discovery", label: "Discovery", value: "all" },
  { key: "challenges", label: "Challenges", value: "all" },
  { key: "gyms", label: "Gyms", value: "all" },
  { key: "activities", label: "Activities", value: "all" },
  { key: "robberies", label: "Robberies", value: "all" },
  { key: "fencing", label: "Fencing", value: "all" },
  { key: "hoops", label: "Hoops", value: "all" },
  { key: "collectibles", label: "Collectibles", value: "all" },
  { key: "stuntDiscovery", label: "Stunts discovery", value: true },
  { key: "shopIntros", label: "Mod shop intros", value: true },
  { key: "rangeRewards", label: "Range rewards", value: true },
];

export function CompletionSection({ slot, edits, onStage }: { slot: string; edits: StagedEdits; onStage: (next: StagedEdits) => void }) {
  const { push } = useToast();
  const [data, setData] = useState<Record<string, unknown> | null>(null);
  const [preview, setPreview] = useState<unknown>(null);

  useEffect(() => {
    let alive = true;
    apiJson<Record<string, unknown>>(`/api/completion?file=${encodeURIComponent(slot)}`)
      .then((res) => { if (alive) setData(res); })
      .catch(() => {});
    return () => { alive = false; };
  }, [slot]);

  const comp = (edits.completion || {}) as Record<string, unknown>;
  const togglePart = (key: string, value: unknown) => {
    const next = { ...comp };
    if (next[key]) delete next[key];
    else next[key] = value;
    onStage({ ...edits, completion: next });
  };

  return (
    <div className="grid gap-4 text-xs">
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

      <div className="grid gap-2 md:grid-cols-3">
        {COMPLETION_QUICK.map((item) => {
          const on = Boolean(comp[item.key]);
          const sectionData = data?.[item.key] as { done?: number; of?: number; overall?: { done?: number; of?: number } } | undefined;
          const summary = sectionData?.done != null && sectionData?.of != null
            ? `${sectionData.done}/${sectionData.of}`
            : sectionData?.overall?.done != null
              ? `${sectionData.overall.done}/${sectionData.overall.of ?? "?"}`
              : "";
          return (
            <button
              key={item.key}
              type="button"
              onClick={() => togglePart(item.key, item.value)}
              className={`flex items-center justify-between gap-2 rounded-lg border px-3 py-2.5 text-left ${
                on ? "border-good/50 bg-good/10" : "border-border bg-surface-2 hover:bg-surface-3"
              }`}
            >
              <span className="flex items-center gap-2">
                {on ? <Check className="size-3.5 text-good" /> : null}
                <strong className="text-foreground">{item.label}</strong>
              </span>
              {summary ? <Badge variant="outline">{summary}</Badge> : null}
            </button>
          );
        })}
      </div>

      {preview ? <pre className="max-h-60 overflow-auto rounded-lg border border-border bg-surface-2 p-3 font-mono text-[11px]">{JSON.stringify(preview, null, 2)}</pre> : null}
    </div>
  );
}

type SaveDataItem = { key: string | number; path: Array<string | number>; kind: string; value: string; editable?: boolean; min?: number; max?: number };

export function RawSaveDataSection({
  slot,
  edits,
  onStage,
}: {
  slot: string;
  edits: StagedEdits;
  onStage: (next: StagedEdits) => void;
}) {
  const [sections, setSections] = useState<Array<{ id?: string; name?: string; hex?: string }>>([]);
  const [section, setSection] = useState("");
  const [pathText, setPathText] = useState("[]");
  const [offset, setOffset] = useState(0);
  const [items, setItems] = useState<SaveDataItem[]>([]);
  const [total, setTotal] = useState(0);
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

  const inspect = useCallback(async (sec = section, p = pathText, off = offset) => {
    if (!sec) return;
    setError("");
    try {
      const res = await apiJson<{ items?: SaveDataItem[]; total?: number }>(
        `/api/savedata?file=${encodeURIComponent(slot)}&section=${encodeURIComponent(sec)}&path=${encodeURIComponent(p)}&offset=${off}`,
      );
      setItems(Array.isArray(res.items) ? res.items : []);
      setTotal(res.total || 0);
    } catch (reason) {
      setError(friendlyError(reason).text);
    }
  }, [slot, section, pathText, offset]);

  const stageRaw = (item: SaveDataItem, newValue: number | boolean) => {
    const rawList = Array.isArray(edits.raw) ? edits.raw : [];
    const pid = `${section}:${JSON.stringify(item.path)}`;
    const rest = rawList.filter((e) => `${e.section}:${JSON.stringify(e.path)}` !== pid);
    onStage({
      ...edits,
      raw: [...rest, { section, path: item.path, value: item.value, newValue }],
    });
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
        <Input value={pathText} onChange={(e) => setPathText(e.target.value)} placeholder="[]" className="h-8 w-44 font-mono text-xs" />
        <Input type="number" min={0} step={200} value={offset} onChange={(e) => setOffset(Number(e.target.value) || 0)} className="h-8 w-24 text-xs" />
        <Button size="sm" onClick={() => void inspect()}>
          <RefreshCw className="size-3.5" /> Browse
        </Button>
      </div>
      {error ? <p className="text-warn">{error}</p> : null}
      <p className="text-[11px] text-muted-foreground">{total} items in path</p>
      <div className="grid max-h-[460px] gap-1.5 overflow-auto">
        {items.map((it) => {
          const pStr = JSON.stringify(it.path);
          return (
            <div key={pStr} className="flex flex-wrap items-center justify-between gap-2 rounded border border-border bg-surface-2 px-3 py-2">
              <div className="min-w-0 flex-1">
                <strong className="font-mono text-foreground">{String(it.key)}</strong>
                <small className="ml-2 text-[10px] text-muted-foreground">{it.kind}</small>
              </div>
              {it.kind === "object" || it.kind === "array" ? (
                <Button size="sm" variant="outline" onClick={() => { setPathText(pStr); setOffset(0); void inspect(section, pStr, 0); }}>
                  Open
                </Button>
              ) : it.editable && it.kind === "bool" ? (
                <Switch checked={it.value === "true"} onCheckedChange={(v) => stageRaw(it, v)} aria-label={String(it.key)} />
              ) : it.editable && (it.kind === "int" || it.kind === "float") ? (
                <Input
                  type="number"
                  defaultValue={it.value}
                  onBlur={(e) => {
                    const n = it.kind === "float" ? Number(e.target.value) : Math.round(Number(e.target.value));
                    if (Number.isFinite(n) && String(n) !== it.value) stageRaw(it, n);
                  }}
                  className="h-7 w-32 font-mono text-xs"
                />
              ) : (
                <code className="max-w-[260px] truncate text-[11px] text-muted-foreground">{it.value}</code>
              )}
            </div>
          );
        })}
      </div>
    </div>
  );
}

export function FixProblemSection({
  state,
  slot,
  edits,
  onStage,
  onNavigate,
  onRefresh,
}: {
  state: GarageState | null;
  slot: string;
  edits: StagedEdits;
  onStage: (next: StagedEdits) => void;
  onNavigate: (route: string) => void;
  onRefresh: () => Promise<GarageState | null>;
}) {
  const { push } = useToast();
  return (
    <div className="grid gap-3 text-xs md:grid-cols-2">
      <div className="grid gap-2 rounded-lg border border-border bg-surface-2 p-4">
        <strong className="text-sm text-foreground">Astra XO Save &amp; Vehicle Doctor</strong>
        <p className="text-muted-foreground">Scan for missing trunks, trackers, and story mismatches in Workbench.</p>
        <Button size="sm" className="w-fit" onClick={() => onNavigate("doctor")}>
          <Sparkles className="size-3.5" /> Open Doctor
        </Button>
      </div>
      <div className="grid gap-2 rounded-lg border border-border bg-surface-2 p-4">
        <strong className="text-sm text-foreground">Repair damaged inventory</strong>
        <p className="text-muted-foreground">Removes provably safe duplicate rows and dangling entries so shops work again.</p>
        <Button
          size="sm"
          variant="outline"
          className="w-fit"
          onClick={() => {
            onStage({ ...edits, fixInventory: { characters: ["lucia", "jason"] } });
            push("Staged inventory repair. Click Apply edits to save.", "info");
          }}
        >
          <Wrench className="size-3.5" /> Stage inventory repair
        </Button>
      </div>
      <div className="grid gap-2 rounded-lg border border-border bg-surface-2 p-4">
        <strong className="text-sm text-foreground">Fix un-equippable weapon variants</strong>
        <p className="text-muted-foreground">Unlocks owned variants that older editors added without unlock state 15.</p>
        <Button
          size="sm"
          variant="outline"
          className="w-fit"
          onClick={() => {
            onStage({ ...edits, fixVariants: true });
            push("Staged weapon variant fix.", "info");
          }}
        >
          <ShieldCheck className="size-3.5" /> Stage variant fix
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
