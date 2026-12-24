import { useMemo, useState } from "react";
import { Check, Search, ShieldCheck, Sparkles, Trash2 } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input, Select } from "@/components/ui/input";
import { Progress } from "@/components/ui/progress";
import { Switch } from "@/components/ui/switch";
import type { SaveSlot } from "@/lib/garage-api";
import { charAvatarUrl, weaponArtUrl } from "@/lib/sg-art";

export type StagedEdits = {
  money: Array<Record<string, unknown>>;
  ammo: Array<Record<string, unknown>>;
  stats: Array<Record<string, unknown>>;
  raw?: Array<Record<string, unknown>>;
  guns?: Record<string, unknown>;
  consumables?: Record<string, unknown>;
  missingAmmo?: Record<string, unknown>;
  completion?: Record<string, unknown>;
  world?: Record<string, unknown>;
  items?: Record<string, unknown>;
  removeItems?: Record<string, unknown>;
  removeClothing?: Record<string, unknown>;
  gunGear?: Record<string, unknown>;
  slotsCleanup?: Record<string, unknown>;
  fixVariants?: boolean;
  fixInventory?: Record<string, unknown>;
  outfits?: Record<string, unknown>;
  outfitEditor?: Record<string, unknown>;
  barber?: Record<string, unknown>;
  nails?: Record<string, unknown>;
  tattoos?: Record<string, unknown>;
  charLooks?: Record<string, unknown>;
  lookPiercings?: Record<string, unknown>;
  npcDress?: Record<string, unknown>;
  npcWear?: Record<string, unknown>;
  eyeColour?: Record<string, unknown>;
  fursuit?: Record<string, unknown>;
  garage?: Record<string, unknown>;
  restoreSafehouse?: Record<string, unknown>;
  [key: string]: unknown;
};

const MONEY_LABELS: Record<string, { title: string; hint: string }> = {
  cash: { title: "Cash on hand", hint: "Wallet balance carried directly by the character." },
  bank: { title: "BuckMe checking (Bank)", hint: "Main checking account. Higher BuckMe tiers add missing bank boxes." },
  savings: { title: "Savings account", hint: "Secondary bank account balance." },
  stash: { title: "Safehouse stash", hint: "Cash stored inside the safehouse stash." },
  pending: { title: "BuckMe pending", hint: "Queued deposits waiting to settle into checking." },
};

export function MoneySection({
  slot,
  detail,
  edits,
  onStage,
}: {
  slot?: SaveSlot;
  detail: Record<string, unknown> | null;
  edits: StagedEdits;
  onStage: (next: StagedEdits) => void;
}) {
  // Save Garage puts editable money boxes on /api/state's slot.items (not /api/slot).
  const stateItems = Array.isArray(slot?.items) ? (slot.items as Array<Record<string, unknown>>) : [];
  const detailItems = Array.isArray(detail?.items) ? (detail.items as Array<Record<string, unknown>>) : [];
  const items = stateItems.length > 0 ? stateItems : detailItems;
  const [experimentalStacks, setExperimentalStacks] = useState(false);

  const stageMoney = (
    item: Record<string, unknown>,
    value: number,
    opts?: { tier?: string | null; repair?: boolean },
  ) => {
    const key = `${item.inv}:${item.idx}:${item.kind}`;
    const prev = edits.money.find((m) => `${m.inv}:${m.idx}:${m.kind}` === key);
    const rest = edits.money.filter((m) => `${m.inv}:${m.idx}:${m.kind}` !== key);
    const tier = opts?.tier === undefined ? (prev?.tier as string | undefined) : (opts.tier || undefined);
    const repair = opts?.repair === undefined ? Boolean(prev?.repair) : opts.repair;
    const entry: Record<string, unknown> = {
      inv: item.inv,
      idx: item.idx,
      kind: item.kind,
      value: Number(item.value ?? 0),
      newValue: Math.max(0, Math.round(value)),
      ...(tier ? { tier } : {}),
      ...(repair ? { repair: true } : {}),
      ...(experimentalStacks && (item.kind === "bank" || item.kind === "pending") ? { stacks: true } : {}),
    };
    onStage({ ...edits, money: [...rest, entry] });
  };

  const unstageMoney = (item: Record<string, unknown>) => {
    const key = `${item.inv}:${item.idx}:${item.kind}`;
    onStage({ ...edits, money: edits.money.filter((m) => `${m.inv}:${m.idx}:${m.kind}` !== key) });
  };

  const maxAll = () => {
    const next = items.map((item) => {
      const tiers = Array.isArray(item.tiers) ? (item.tiers as Array<{ tier: string; max: number }>) : [];
      const topTier = item.kind === "bank" && tiers.length ? tiers[tiers.length - 1] : null;
      const baseMax = topTier?.max ?? (typeof item.max === "number" ? item.max : Number(item.value ?? 0));
      const max = experimentalStacks && typeof item.maxStacks === "number" && item.maxStacks > baseMax
        ? item.maxStacks
        : baseMax;
      return {
        inv: item.inv,
        idx: item.idx,
        kind: item.kind,
        value: Number(item.value ?? 0),
        newValue: Math.max(0, Math.round(max)),
        ...(topTier ? { tier: topTier.tier } : {}),
        ...(Number(item.stuck || 0) > 0 ? { repair: true } : {}),
        ...(experimentalStacks && (item.kind === "bank" || item.kind === "pending") ? { stacks: true } : {}),
      };
    });
    onStage({ ...edits, money: next });
  };

  if (!items.length) {
    return (
      <div className="rounded-lg border border-border bg-surface-2 p-4 text-xs text-muted-foreground">
        No editable money boxes were reported for this save slot yet. If this slot is still decrypting, decrypt it first and reopen the Money tab.
      </div>
    );
  }

  return (
    <div className="grid gap-3 text-xs">
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-border bg-surface-2 px-3.5 py-2.5">
        <div>
          <strong className="text-foreground">Experimental extra stacks</strong>
          <p className="text-muted-foreground">Allows BuckMe checking / pending edits beyond standard box limits.</p>
        </div>
        <div className="flex items-center gap-3">
          <Button size="sm" variant="secondary" onClick={maxAll}>
            <Sparkles className="size-3.5" /> Max all balances
          </Button>
          <Switch checked={experimentalStacks} onCheckedChange={setExperimentalStacks} aria-label="Experimental extra stacks" />
        </div>
      </div>

      <div className="grid gap-3 md:grid-cols-2">
        {items.map((item, index) => {
          const id = `${item.inv}:${item.idx}:${item.kind}`;
          const staged = edits.money.find((m) => `${m.inv}:${m.idx}:${m.kind}` === id);
          const tiers = Array.isArray(item.tiers) ? (item.tiers as Array<{ tier: string; max: number }>) : [];
          const chosenTier = typeof staged?.tier === "string" ? staged.tier : "";
          const tierMax = chosenTier ? tiers.find((t) => t.tier === chosenTier)?.max : undefined;
          const currentVal = typeof staged?.newValue === "number"
            ? staged.newValue
            : typeof staged?.value === "number"
              ? staged.value
              : Number(item.value ?? 0);
          const baseMax = tierMax ?? (typeof item.max === "number" ? item.max : 999999999);
          const max = experimentalStacks && typeof item.maxStacks === "number" && item.maxStacks > baseMax
            ? item.maxStacks
            : baseMax;
          const kind = String(item.kind || "balance");
          const meta = MONEY_LABELS[kind] || { title: kind.replaceAll("_", " "), hint: "Editable save balance." };
          const ownerLabel = Number(item.inv) === 1 ? "Jason" : Number(item.inv) === 0 ? "Lucia" : `Inv ${item.inv}`;
          const stuck = Number(item.stuck || 0);

          return (
            <div key={`${id}-${index}`} className={`grid gap-2.5 rounded-lg border p-3.5 ${staged ? "border-good/50 bg-good/5" : "border-border bg-surface-2"}`}>
              <div className="flex flex-wrap items-start justify-between gap-2">
                <div>
                  <strong className="text-sm text-foreground">{meta.title}</strong>
                  <p className="text-[11px] text-muted-foreground">{ownerLabel} · {meta.hint}</p>
                </div>
                <div className="flex flex-wrap items-center gap-1.5">
                  {item.tier ? <Badge variant="outline">{String(item.tier)}</Badge> : null}
                  {chosenTier ? <Badge variant="good">→ {chosenTier}</Badge> : null}
                  {item.experimental ? <Badge variant="warn">Experimental</Badge> : null}
                  {staged ? <Badge variant="good">Staged</Badge> : null}
                </div>
              </div>

              {kind === "bank" && tiers.length > 0 ? (
                <label className="grid gap-1">
                  <span className="text-[11px] text-muted-foreground">Upgrade BuckMe tier (adds missing bank boxes)</span>
                  <Select
                    value={chosenTier}
                    onChange={(e) => {
                      const nextTier = e.target.value;
                      const nextObj = tiers.find((t) => t.tier === nextTier);
                      stageMoney(item, nextObj ? currentVal : Math.min(currentVal, Number(item.max ?? currentVal)), {
                        tier: nextTier || null,
                      });
                    }}
                    className="h-8 text-xs"
                  >
                    <option value="">Keep current ({String(item.tier || "standard")})</option>
                    {tiers.map((t) => (
                      <option key={t.tier} value={t.tier}>
                        {t.tier} — cap ${Number(t.max).toLocaleString()}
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
                  className="h-8 font-mono text-xs"
                />
                <Button size="sm" variant="secondary" onClick={() => stageMoney(item, max)}>
                  Max
                </Button>
                {staged ? (
                  <Button size="sm" variant="ghost" onClick={() => unstageMoney(item)}>
                    Undo
                  </Button>
                ) : null}
              </div>

              {stuck > 0 ? (
                <label className="flex cursor-pointer items-center gap-2 rounded border border-warn/35 bg-warn/10 px-2.5 py-1.5 text-[11px] text-warn">
                  <input
                    type="checkbox"
                    checked={Boolean(staged?.repair)}
                    onChange={(e) => stageMoney(item, currentVal, { repair: e.target.checked })}
                  />
                  <span>Repair stuck BuckMe limit (${stuck.toLocaleString()} stuck)</span>
                </label>
              ) : null}

              <div className="flex flex-wrap items-center justify-between gap-2 text-[11px] text-muted-foreground">
                <span>Was: ${Number(item.value ?? 0).toLocaleString()}</span>
                <span>Cap: ${Number(max).toLocaleString()}{Number(item.extraRows || 0) > 0 ? ` · ${item.extraRows} extra rows` : ""}</span>
              </div>
              <Progress value={Math.min(currentVal, max)} max={Math.max(1, max)} tone={staged ? "good" : "default"} />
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
  const ammo = useMemo(() => (Array.isArray(detail?.ammo) ? (detail.ammo as Array<Record<string, unknown>>) : []), [detail]);
  const missingAmmo = (detail?.missingAmmo && typeof detail.missingAmmo === "object"
    ? (detail.missingAmmo as { characters?: Array<{ key: string; name: string; missing?: Array<Record<string, unknown>> }> })
    : null);
  const guns = detail?.guns && typeof detail.guns === "object" ? (detail.guns as Record<string, unknown>) : null;
  const characters = useMemo(() => (Array.isArray(guns?.characters) ? (guns.characters as Array<Record<string, unknown>>) : []), [guns]);
  const [charKey, setCharKey] = useState("lucia");
  const [weaponQuery, setWeaponQuery] = useState("");
  const [bucketTab, setBucketTab] = useState<"offered" | "legendary" | "variants" | "experimental" | "copyable" | "owned">("offered");

  const activeChar = characters.find((c) => c.key === charKey) || characters[0];
  const ck = String(activeChar?.key || "lucia");
  const itemMax = Number(guns?.itemMax || 5492);
  const currentItems = Number(activeChar?.items || 0);
  const gunsEdit = (edits.guns || {}) as Record<string, unknown>;
  const missingEdit = (edits.missingAmmo || {}) as Record<string, string[] | "all">;

  const stageAmmo = (row: Record<string, unknown>, value: number) => {
    const key = `${row.inv}:${row.idx}`;
    const rest = edits.ammo.filter((a) => `${a.inv}:${a.idx}` !== key);
    const cap = Number(row.max ?? row.full ?? 9999);
    onStage({
      ...edits,
      ammo: [...rest, { inv: row.inv, idx: row.idx, value: Number(row.value ?? 0), newValue: Math.max(1, Math.min(cap, Math.round(value))) }],
    });
  };

  const toggleMissingAmmo = (who: string, id: string) => {
    const cur = missingEdit[who];
    const list = Array.isArray(cur) ? cur : [];
    const next = list.includes(id) ? list.filter((x) => x !== id) : [...list, id];
    const updated = { ...missingEdit };
    if (next.length) updated[who] = next;
    else delete updated[who];
    const copy = { ...edits };
    if (Object.keys(updated).length) copy.missingAmmo = updated;
    else delete copy.missingAmmo;
    onStage(copy);
  };

  const toggleGunId = (bucket: "lucia" | "jason" | "experimental" | "copy" | "legendary" | "variants" | "mods", id: string) => {
    const nextGuns = { ...gunsEdit };
    if (bucket === "lucia" || bucket === "jason") {
      const prev = Array.isArray(nextGuns[bucket]) ? (nextGuns[bucket] as string[]) : [];
      const next = prev.includes(id) ? prev.filter((x) => x !== id) : [...prev, id];
      if (next.length) nextGuns[bucket] = next;
      else delete nextGuns[bucket];
    } else {
      const map = (nextGuns[bucket] && typeof nextGuns[bucket] === "object" ? { ...(nextGuns[bucket] as Record<string, unknown>) } : {});
      const prev = Array.isArray(map[ck]) ? (map[ck] as string[]) : [];
      const next = prev.includes(id) ? prev.filter((x) => x !== id) : [...prev, id];
      if (next.length) map[ck] = next;
      else delete map[ck];
      if (Object.keys(map).length) nextGuns[bucket] = map;
      else delete nextGuns[bucket];
    }
    onStage({ ...edits, guns: nextGuns });
  };

  const bucketItems = (() => {
    if (!activeChar) return [];
    const list = Array.isArray(activeChar[bucketTab]) ? (activeChar[bucketTab] as Array<Record<string, unknown>>) : [];
    const q = weaponQuery.trim().toLocaleLowerCase();
    return q
      ? list.filter((g) => String(g.label || g.name || g.id).toLocaleLowerCase().includes(q) || String(g.type || g.kind || "").toLocaleLowerCase().includes(q))
      : list;
  })();

  const isSelected = (id: string) => {
    if (bucketTab === "offered") {
      const arr = gunsEdit[ck];
      return arr === "all" || (Array.isArray(arr) && arr.includes(id));
    }
    const mapKey = bucketTab === "copyable" ? "copy" : bucketTab;
    const map = gunsEdit[mapKey] as Record<string, string[] | "all"> | undefined;
    const v = map?.[ck];
    return v === "all" || (Array.isArray(v) && v.includes(id));
  };

  const activeMissing = missingAmmo?.characters?.find((c) => c.key === ck)?.missing || [];
  const missingStaged = missingEdit[ck];

  return (
    <div className="grid gap-5 text-xs">
      {/* Ammo */}
      <div className="grid gap-2.5">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <h3 className="text-sm font-semibold text-foreground">Ammo ({ammo.length} rows)</h3>
            <p className="text-[11px] text-muted-foreground">Set exact counts or fill every ammo type to its maximum game load.</p>
          </div>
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
                  value: Number(row.value ?? 0),
                  newValue: Math.max(1, Number(row.max ?? row.full ?? 9999)),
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
              const val = typeof staged?.newValue === "number"
                ? staged.newValue
                : typeof staged?.value === "number"
                  ? staged.value
                  : Number(row.value ?? 0);
              const cap = Number(row.max ?? row.full ?? 9999);
              return (
                <div key={key} className={`grid gap-1.5 rounded-lg border p-3 ${staged ? "border-good/50 bg-good/5" : "border-border bg-surface-2"}`}>
                  <div className="flex items-center justify-between gap-2">
                    <span className="truncate font-medium text-foreground">{String(row.label || row.type)}</span>
                    {staged ? <Badge variant="good">Staged</Badge> : null}
                  </div>
                  <div className="flex items-center gap-2">
                    <Input type="number" min={1} max={cap} value={val} onChange={(e) => stageAmmo(row, Number(e.target.value) || 1)} className="h-8 flex-1 font-mono text-xs" />
                    <Button size="sm" variant="outline" className="shrink-0" onClick={() => stageAmmo(row, cap)}>Max</Button>
                  </div>
                  <small className="text-[10px] text-muted-foreground">
                    {Number(row.inv) === 1 ? "Jason" : "Lucia"} · Cap: {cap.toLocaleString()}
                  </small>
                </div>
              );
            })}
          </div>
        ) : (
          <p className="text-muted-foreground">No ammo entries found in this save.</p>
        )}
      </div>

      {/* Missing ammo */}
      {activeMissing.length > 0 ? (
        <div className="grid gap-2.5 border-t border-border pt-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <h3 className="text-sm font-semibold text-foreground">Missing ammo types ({activeMissing.length})</h3>
              <p className="text-[11px] text-muted-foreground">Add ammo types this character does not carry yet at a full load (experimental).</p>
            </div>
            <Button
              size="sm"
              variant="outline"
              onClick={() => onStage({ ...edits, missingAmmo: { ...missingEdit, [ck]: "all" } })}
            >
              Add all missing ammo
            </Button>
          </div>
          <div className="grid gap-1.5 md:grid-cols-2 lg:grid-cols-3">
            {activeMissing.map((m) => {
              const id = String(m.id);
              const on = missingStaged === "all" || (Array.isArray(missingStaged) && missingStaged.includes(id));
              return (
                <label
                  key={id}
                  className={`flex cursor-pointer items-center gap-2 rounded-lg border px-3 py-2 ${
                    on ? "border-good/50 bg-good/10" : "border-border bg-surface-2"
                  }`}
                >
                  <input type="checkbox" checked={on} onChange={() => toggleMissingAmmo(ck, id)} />
                  <span className="min-w-0 flex-1 truncate text-foreground">{String(m.label || m.type || id)}</span>
                  <small className="text-[10px] text-muted-foreground">Full {String(m.full ?? "")}</small>
                </label>
              );
            })}
          </div>
        </div>
      ) : null}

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
                    <img src={charAvatarUrl(String(ch.key))} alt="" className="size-4 rounded-full object-cover" />
                    {String(ch.name || ch.key)}
                  </Button>
              ))}
            </div>
            <div className="flex flex-wrap gap-2">
              <Button size="sm" variant="secondary" onClick={() => onStage({ ...edits, guns: { ...gunsEdit, [ck]: "all" } })}>
                Add all verified guns
              </Button>
              <Button size="sm" variant="outline" onClick={() => onStage({ ...edits, guns: { ...gunsEdit, discover: true } })}>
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
                All finishes &amp; mods
              </Button>
              <Button
                size="sm"
                variant={edits.fixVariants ? "default" : "outline"}
                onClick={() => onStage({ ...edits, fixVariants: !edits.fixVariants })}
              >
                <ShieldCheck className="size-3.5" /> {edits.fixVariants ? "Fix variants staged" : "Fix un-equippable variants"}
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

          <div className="flex flex-wrap items-center gap-1.5">
            {([
              ["offered", "Verified to add"],
              ["legendary", "Legendary"],
              ["variants", "Variants"],
              ["experimental", "Experimental"],
              ["copyable", "Copy from other"],
              ["owned", "Owned now"],
            ] as const).map(([id, label]) => {
              const count = Array.isArray(activeChar?.[id]) ? (activeChar[id] as unknown[]).length : 0;
              return (
                <Button
                  key={id}
                  size="sm"
                  variant={bucketTab === id ? "default" : "outline"}
                  onClick={() => setBucketTab(id)}
                >
                  {label} ({count})
                </Button>
              );
            })}
          </div>

          <div className="relative">
            <Search className="pointer-events-none absolute top-2 left-2.5 size-4 text-muted-foreground" />
            <Input
              placeholder="Search weapons by name or class…"
              value={weaponQuery}
              onChange={(e) => setWeaponQuery(e.target.value)}
              className="h-8 pl-8 text-xs"
            />
          </div>

          {bucketItems.length ? (
            <div className="grid gap-2.5 md:grid-cols-2 lg:grid-cols-3">
              {bucketItems.map((gun) => {
                const id = String(gun.id);
                const checked = bucketTab !== "owned" && isSelected(id);
                const artSrc = weaponArtUrl(String(gun.kit || gun.name || ""), String(gun.label || gun.gunLabel || ""));
                return (
                  <label
                    key={`${ck}-${bucketTab}-${id}`}
                    className={`flex items-start gap-2.5 rounded-xl border p-3 ${
                      bucketTab === "owned"
                        ? "border-border bg-surface-2"
                        : checked
                          ? "cursor-pointer border-good/50 bg-good/10"
                          : "cursor-pointer border-border bg-surface-2 hover:bg-surface-3/60"
                    }`}
                  >
                    {bucketTab !== "owned" ? (
                      <input
                        type="checkbox"
                        checked={checked}
                        onChange={() => {
                          if (bucketTab === "offered") toggleGunId(ck === "jason" ? "jason" : "lucia", id);
                          else if (bucketTab === "copyable") toggleGunId("copy", id);
                          else toggleGunId(bucketTab, id);
                        }}
                        className="mt-1 shrink-0"
                      />
                    ) : (
                      <Check className="mt-1 size-3.5 shrink-0 text-good" />
                    )}
                    <div className="min-w-0 flex-1 grid gap-1.5">
                      {artSrc ? (
                        <div className="flex h-12 items-center justify-center rounded-lg border border-border/60 bg-background/60 px-2">
                          <img src={artSrc} alt={String(gun.label || "")} loading="lazy" className="max-h-10 max-w-full object-contain" />
                        </div>
                      ) : null}
                      <div>
                        <div className="flex flex-wrap items-center gap-1.5">
                          <strong className="truncate text-foreground">{String(gun.label || gun.name || id)}</strong>
                          {gun.edition ? <Badge variant="outline">Edition</Badge> : null}
                          {gun.discovered === false ? <Badge variant="warn">Undiscovered</Badge> : null}
                        </div>
                        <small className="text-[10px] text-muted-foreground">
                          {String(gun.kind || gun.type || "Weapon")}
                          {gun.gunLabel ? ` · ${String(gun.gunLabel)}` : ""}
                          {gun.rows != null ? ` · ${String(gun.rows)} rows` : ""}
                        </small>
                      </div>
                    </div>
                  </label>
                );
              })}
            </div>
          ) : (
            <p className="rounded-lg border border-dashed border-border p-4 text-center text-muted-foreground">
              Nothing in this weapon category for {String(activeChar?.name || ck)}.
            </p>
          )}
        </div>
      ) : null}
    </div>
  );
}

export function ConsumablesSection({
  detail,
  edits,
  onStage,
}: {
  detail: Record<string, unknown> | null;
  edits: StagedEdits;
  onStage: (next: StagedEdits) => void;
}) {
  const root = detail?.consumables && typeof detail.consumables === "object"
    ? (detail.consumables as { characters?: Array<{ key: string; name: string; problem?: string | null; items?: number; itemsFree?: number; consumables?: Array<Record<string, unknown>> }>; itemMax?: number })
    : null;
  const characters = root?.characters || [];
  const [charKey, setCharKey] = useState("lucia");
  const active = characters.find((c) => c.key === charKey) || characters[0];
  const ck = active?.key || "lucia";
  const rows = active?.consumables || [];
  const stagedAll = (edits.consumables || {}) as Record<string, Record<string, number | "max"> | "all">;
  const stagedChar = stagedAll[ck] && typeof stagedAll[ck] === "object" ? (stagedAll[ck] as Record<string, number | "max">) : {};

  const setCount = (id: string, value: number | "max") => {
    const nextChar = { ...stagedChar, [id]: value };
    onStage({ ...edits, consumables: { ...stagedAll, [ck]: nextChar } });
  };

  const fillAll = () => {
    onStage({ ...edits, consumables: { ...stagedAll, [ck]: "all" } });
  };

  if (!characters.length) {
    return <p className="text-xs text-muted-foreground">No consumable rows were returned for this save slot.</p>;
  }

  return (
    <div className="grid gap-4 text-xs">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex gap-2">
          {characters.map((ch) => (
            <Button key={ch.key} size="sm" variant={ck === ch.key ? "default" : "outline"} onClick={() => setCharKey(ch.key)}>
              {ch.name}
            </Button>
          ))}
        </div>
        <Button size="sm" variant="secondary" onClick={fillAll}>
          <Sparkles className="size-3.5" /> Fill all verified consumables
        </Button>
      </div>

      {active?.problem ? (
        <p className="rounded-lg border border-warn/35 bg-warn/10 px-3 py-2 text-warn">
          {active.name} consumables could not be read: {active.problem}
        </p>
      ) : null}

      <div className="grid gap-2.5 md:grid-cols-2 lg:grid-cols-3">
        {rows.map((item) => {
          const id = String(item.id);
          const max = Number(item.max ?? 1);
          const current = Number(item.value ?? 0);
          const stagedVal = stagedAll[ck] === "all" && !item.experimental
            ? max
            : stagedChar[id] === "max"
              ? max
              : typeof stagedChar[id] === "number"
                ? stagedChar[id]
                : current;
          const isDirty = stagedAll[ck] === "all" && !item.experimental
            ? current < max
            : Object.prototype.hasOwnProperty.call(stagedChar, id);

          return (
            <div key={id} className={`grid gap-2 rounded-lg border p-3.5 ${isDirty ? "border-good/50 bg-good/5" : "border-border bg-surface-2"}`}>
              <div className="flex items-start justify-between gap-2">
                <div>
                  <strong className="text-foreground">{String(item.label || item.key || id)}</strong>
                  <p className="text-[11px] text-muted-foreground">
                    Was: {current} / {max}
                  </p>
                </div>
                <div className="flex items-center gap-1">
                  {item.experimental ? <Badge variant="warn">Exp</Badge> : null}
                  {isDirty ? <Badge variant="good">Staged</Badge> : null}
                </div>
              </div>
              <div className="flex items-center gap-2">
                <Input
                  type="number"
                  min={0}
                  max={max}
                  value={stagedVal}
                  onChange={(e) => setCount(id, Math.max(0, Math.min(max, Math.round(Number(e.target.value) || 0))))}
                  className="h-8 font-mono text-xs"
                />
                <Button size="sm" variant="secondary" onClick={() => setCount(id, "max")}>Max</Button>
                <Button size="sm" variant="ghost" aria-label={`Remove ${String(item.label)}`} onClick={() => setCount(id, 0)}>
                  <Trash2 className="size-3.5 text-danger" />
                </Button>
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
}
