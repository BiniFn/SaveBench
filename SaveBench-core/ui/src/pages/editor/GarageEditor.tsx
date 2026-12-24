import { useEffect, useMemo, useState } from "react";
import { Car, Home, Plus, Search, ShieldCheck, SlidersHorizontal, Sparkles, Trash2, Wrench } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input, Select } from "@/components/ui/input";
import { useToast } from "@/components/ui/toast";
import { apiJson, friendlyError } from "@/lib/garage-api";
import { vehicleArtUrl } from "@/lib/sg-art";
import { GaragePresetsAndSharePanel } from "./GaragePresetsAndShare";
import type { StagedEdits } from "./MoneyAndCombat";
import { Garage3DHost } from "./ViewerHosts";

type GarageDriveSet = { label: string; model: string; share: number; mass: number; torque: number; top: number; brakes: number };
type GarageVehicle = {
  key?: string;
  guid?: string;
  label?: string;
  model?: string;
  where?: string;
  storage?: string;
  property?: string | null;
  spot?: number | null;
  spotId?: string | null;
  owner?: string | null;
  ownerEdit?: boolean;
  plate?: string | null;
  plateEdit?: boolean;
  upgradeEdit?: boolean;
  modEdit?: boolean;
  paintFinish?: { item?: string | null; name?: string | null; edit?: boolean };
  policeSpec?: boolean;
  specEdit?: boolean;
  driveSet?: string | null;
  driveEdit?: boolean;
  conditionEdit?: boolean;
  protectionEdit?: boolean;
  policeLook?: boolean;
  sirenEdit?: boolean;
};
type GarageProperty = {
  id: string;
  kind?: string;
  label?: string;
  owned?: boolean;
  experimental?: boolean;
  storyGiven?: boolean;
};
type CatalogueModel = { model: string; label: string; class?: string };
type PaintFinish = { item: string; name: string };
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
  properties?: GarageProperty[];
  catalogue?: CatalogueModel[];
  paintFinishes?: { items?: PaintFinish[] };
  drives?: { sets?: Record<string, GarageDriveSet>; offers?: Record<string, string[]> };
  house?: GarageHouseState;
};

type ModSlotInfo = { slot: string; hash: string; label: string };
type ModCataloguePayload = {
  slots?: ModSlotInfo[];
  models?: Record<string, Record<string, string[]>>;
  names?: Record<string, string>;
};

const STORY_HOMES = [
  { id: "motel", label: "Starlet Motel (Port Gellhorn)" },
  { id: "bayside", label: "Bayside Apartment" },
  { id: "yhotel", label: "Y Hotel (valet missing)" },
];

function VehicleThumb({ model, label }: { model?: string; label?: string }) {
  const [failed, setFailed] = useState(false);
  const src = useMemo(() => vehicleArtUrl(model, label), [model, label]);
  if (!src || failed) {
    return (
      <span className="grid h-14 w-20 shrink-0 place-items-center rounded-lg border border-border bg-card text-muted-foreground">
        <Car className="size-5" />
      </span>
    );
  }
  return (
    <img
      src={src}
      alt={label || ""}
      loading="lazy"
      onError={() => setFailed(true)}
      className="h-14 w-20 shrink-0 rounded-lg border border-border bg-card object-cover"
    />
  );
}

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
  const [subTab, setSubTab] = useState<"vehicles" | "add" | "properties" | "tools">("vehicles");
  const [vehFilter, setVehFilter] = useState<"all" | "editable" | "storage" | "police">("all");
  const [show3d, setShow3d] = useState(false);
  const [garageData, setGarageData] = useState<GaragePayload | null>(null);
  const [garageError, setGarageError] = useState("");
  const [search, setSearch] = useState("");
  const [extraHomes, setExtraHomes] = useState<string[]>([]);
  const [plateDrafts, setPlateDrafts] = useState<Record<string, string>>({});
  const [modCar, setModCar] = useState<GarageVehicle | null>(null);
  const [modData, setModData] = useState<ModCataloguePayload | null>(null);

  useEffect(() => {
    let alive = true;
    apiJson<GaragePayload>(`/api/garage?file=${encodeURIComponent(slot)}`)
      .then((res) => { if (alive) { setGarageData(res); setGarageError(""); } })
      .catch((r) => { if (alive) setGarageError(friendlyError(r).text); });
    return () => { alive = false; };
  }, [slot]);

  const gEdit = useMemo(() => (edits.garage || {}) as Record<string, unknown>, [edits.garage]);
  const updateGarage = (patch: Record<string, unknown>, exp = true) => {
    onStage({
      ...edits,
      garage: { ...gEdit, ...(exp ? { experimental: true } : {}), ...patch },
    });
  };

  const upsertKeyed = (bucket: string, key: string, value: Record<string, unknown>) => {
    const prev = Array.isArray(gEdit[bucket]) ? (gEdit[bucket] as Array<Record<string, unknown>>) : [];
    const rest = prev.filter((x) => x.key !== key);
    updateGarage({ [bucket]: [...rest, { key, ...value }] });
  };

  const toggleRemoveCar = (car: GarageVehicle) => {
    const target = car.key || car.spotId || car.guid;
    if (!target) return;
    const prev = Array.isArray(gEdit.remove) ? (gEdit.remove as string[]) : [];
    const next = prev.includes(target) ? prev.filter((x) => x !== target) : [...prev, target];
    updateGarage({ remove: next }, false);
  };

  const openModShop = async (car: GarageVehicle) => {
    if (!car.model) return;
    setModCar(car);
    setModData(null);
    try {
      setModData(await apiJson<ModCataloguePayload>(`/api/garage/mods?model=${encodeURIComponent(car.model)}`));
    } catch (r) {
      push(friendlyError(r).text, "error");
    }
  };

  const stageModSlot = (carKey: string, slotHash: string, partHex: string) => {
    const prev = Array.isArray(gEdit.mods) ? (gEdit.mods as Array<{ key: string; set: Array<[string, string | null]> }>) : [];
    const existing = prev.find((m) => m.key === carKey);
    const rest = prev.filter((m) => m.key !== carKey);
    const pairs = (existing?.set || []).filter(([s]) => s !== slotHash);
    pairs.push([slotHash, partHex || null]);
    updateGarage({ mods: [...rest, { key: carKey, set: pairs }] });
  };

  const q = search.trim().toLocaleLowerCase();
  const vehicles = garageData?.vehicles || [];
  const filteredVehicles = vehicles.filter((v) => {
    if (vehFilter === "editable" && !(v.plateEdit || v.upgradeEdit || v.modEdit || v.driveEdit || v.conditionEdit)) return false;
    if (vehFilter === "storage" && v.where !== "storage") return false;
    if (vehFilter === "police" && !v.policeLook && !v.policeSpec) return false;
    return !q || String(v.label || v.key || v.plate || "").toLocaleLowerCase().includes(q);
  });
  const catalogue = garageData?.catalogue || [];
  const filteredCat = catalogue
    .filter((m) => !q || m.label.toLocaleLowerCase().includes(q) || String(m.class || "").toLocaleLowerCase().includes(q) || m.model.includes(q))
    .slice(0, 60);
  const properties = garageData?.properties || [];
  const finishes = garageData?.paintFinishes?.items || [];
  const driveSets = garageData?.drives?.sets || {};
  const driveOffers = garageData?.drives?.offers || {};
  const house = garageData?.house;
  const stagedRemoves = Array.isArray(gEdit.remove) ? (gEdit.remove as string[]) : [];
  const stagedAdds = Array.isArray(gEdit.add) ? (gEdit.add as Array<Record<string, unknown>>) : [];

  return (
    <div className="grid gap-4 text-xs">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex flex-wrap gap-1.5">
          <Button size="sm" variant={subTab === "vehicles" ? "default" : "outline"} onClick={() => setSubTab("vehicles")}>
            <Car className="size-3.5" /> Vehicles ({vehicles.length})
          </Button>
          <Button size="sm" variant={subTab === "add" ? "default" : "outline"} onClick={() => setSubTab("add")}>
            <Plus className="size-3.5" /> Add car ({catalogue.length})
          </Button>
          <Button size="sm" variant={subTab === "properties" ? "default" : "outline"} onClick={() => setSubTab("properties")}>
            <Home className="size-3.5" /> Properties &amp; House
          </Button>
          <Button size="sm" variant={subTab === "tools" ? "default" : "outline"} onClick={() => setSubTab("tools")}>
            <Wrench className="size-3.5" /> Presets &amp; Share
          </Button>
        </div>
        <Button size="sm" variant="secondary" onClick={() => setShow3d((v) => !v)}>
          <Sparkles className="size-3.5" /> {show3d ? "Hide 3D Showroom" : "Open 3D Showroom"}
        </Button>
      </div>

      {garageError ? <p className="rounded-lg border border-warn/35 bg-warn/10 px-3 py-2 text-warn">{garageError}</p> : null}
      {!garageData && !garageError ? <p className="text-muted-foreground">Reading garage data…</p> : null}
      {show3d ? <Garage3DHost /> : null}

      {subTab === "vehicles" ? (
        <div className="grid gap-3">
          <div className="flex flex-wrap items-center gap-1.5">
            {([
              ["all", "All"],
              ["editable", "Editable"],
              ["storage", "Storage"],
              ["police", "Police"],
            ] as const).map(([id, label]) => (
              <Button key={id} size="sm" variant={vehFilter === id ? "default" : "outline"} onClick={() => setVehFilter(id)}>
                {label}
              </Button>
            ))}
          </div>
          <div className="relative">
            <Search className="pointer-events-none absolute top-2.5 left-2.5 size-4 text-muted-foreground" />
            <Input placeholder="Filter your vehicles by name, plate, or ID…" value={search} onChange={(e) => setSearch(e.target.value)} className="h-9 pl-8 text-xs" />
          </div>

          {modCar ? (
            <div className="grid gap-2.5 rounded-xl border border-ring bg-card p-4">
              <div className="flex items-center justify-between gap-2">
                <strong className="text-sm text-foreground">Mod shop — {modCar.label}</strong>
                <Button size="sm" variant="outline" onClick={() => setModCar(null)}>Close</Button>
              </div>
              {!modData ? <p className="text-muted-foreground">Loading part catalogue…</p> : (
                <div className="grid gap-2 md:grid-cols-2 lg:grid-cols-3">
                  {(modData.slots || [])
                    .filter((sl) => (modData.models?.[modCar.model || ""]?.[sl.hash] || []).length > 0)
                    .map((sl) => {
                      const opts = modData.models?.[modCar.model || ""]?.[sl.hash] || [];
                      return (
                        <label key={sl.hash} className="grid gap-1 rounded border border-border bg-surface-2 p-2.5">
                          <span className="font-medium text-foreground">{sl.label}</span>
                          <Select onChange={(e) => modCar.key && stageModSlot(modCar.key, sl.hash, e.target.value)} className="h-7 text-[11px]">
                            <option value="">Keep / stock</option>
                            {opts.map((partHex) => (
                              <option key={partHex} value={partHex}>{modData.names?.[partHex] || partHex}</option>
                            ))}
                          </Select>
                        </label>
                      );
                    })}
                </div>
              )}
            </div>
          ) : null}

          <div className="grid gap-3 md:grid-cols-2">
            {filteredVehicles.map((car) => {
              const key = String(car.key || car.guid || "");
              const remKey = car.key || car.spotId || car.guid || "";
              const isRemoving = Boolean(remKey && stagedRemoves.includes(remKey));
              const offers = car.model ? (driveOffers[car.model] || []) : [];
              const stagedDrive = ((gEdit.drives as Array<{ key: string; set: string | null }> | undefined) || []).find((d) => d.key === car.key);
              const plateVal = plateDrafts[key] ?? (car.plate || "");
              const anyEdit = Boolean(car.plateEdit || car.upgradeEdit || car.modEdit || car.driveEdit || car.conditionEdit || car.ownerEdit || car.protectionEdit || car.specEdit);

              return (
                <div key={key} className={`grid gap-2.5 rounded-xl border p-3.5 ${isRemoving ? "border-danger/50 bg-danger/10" : "border-border bg-surface-2"}`}>
                  <div className="flex items-start gap-3">
                    <VehicleThumb model={car.model} label={car.label} />
                    <div className="min-w-0 flex-1">
                      <div className="flex items-start justify-between gap-2">
                        <strong className="truncate text-sm text-foreground">{car.label || car.model || "Vehicle"}</strong>
                        {car.key ? (
                          <Button size="sm" variant={isRemoving ? "destructive" : "ghost"} aria-label={`Remove ${car.label}`} onClick={() => toggleRemoveCar(car)}>
                            <Trash2 className="size-3.5" />
                          </Button>
                        ) : null}
                      </div>
                      <small className="block truncate text-[10px] text-muted-foreground">
                        {car.where === "storage" ? `Storage (${car.storage || "personal"})` : `${car.property || "Garage"}${car.spot != null ? ` · spot ${car.spot + 1}` : ""}`}
                        {car.key ? ` · ${car.key}` : ""}
                      </small>
                      <div className="mt-1.5 flex flex-wrap gap-1">
                        {car.policeLook ? <Badge variant="outline">Police</Badge> : null}
                        {car.plate ? <Badge variant="outline">{car.plate}</Badge> : null}
                        {car.owner ? <Badge variant="outline">{car.owner}</Badge> : null}
                        {!anyEdit ? <Badge variant="warn">Limited</Badge> : null}
                      </div>
                    </div>
                  </div>

                  {car.key && car.plateEdit ? (
                    <div className="flex gap-2">
                      <Input
                        value={plateVal}
                        maxLength={8}
                        placeholder="PLATE"
                        onChange={(e) => setPlateDrafts((p) => ({ ...p, [key]: e.target.value.toUpperCase() }))}
                        className="h-7 font-mono text-xs uppercase"
                      />
                      <Button size="sm" variant="secondary" onClick={() => { upsertKeyed("plates", car.key!, { from: car.plate || "", to: plateVal }); push(`Staged plate "${plateVal}".`, "success"); }}>
                        Set plate
                      </Button>
                    </div>
                  ) : null}

                  {car.key ? (
                    <div className="flex flex-wrap gap-1.5">
                      {car.modEdit ? (
                        <Button size="sm" variant="secondary" onClick={() => void openModShop(car)}>
                          <SlidersHorizontal className="size-3.5" /> Mod shop
                        </Button>
                      ) : null}
                      {car.upgradeEdit ? (
                        <Button size="sm" variant="outline" onClick={() => { upsertKeyed("upgrades", car.key!, { add: ["turbo", "transmission", "nitrous"] }); push(`Staged full upgrades for ${car.label}.`, "success"); }}>
                          Full upgrades
                        </Button>
                      ) : null}
                      {car.protectionEdit !== false ? (
                        <Button size="sm" variant="outline" onClick={() => { upsertKeyed("bulletproof", car.key!, { on: true }); push(`Staged bulletproof for ${car.label}.`, "success"); }}>
                          <ShieldCheck className="size-3.5" /> Bulletproof
                        </Button>
                      ) : null}
                      {car.conditionEdit ? (
                        <Button size="sm" variant="outline" onClick={() => { upsertKeyed("condition", car.key!, { repair: true, refuel: true, clean: true }); push(`Staged repair & wash for ${car.label}.`, "success"); }}>
                          Repair &amp; wash
                        </Button>
                      ) : null}
                      {car.specEdit ? (
                        <Button size="sm" variant="outline" onClick={() => { upsertKeyed("specs", car.key!, { police: !car.policeSpec }); push(`Staged ${!car.policeSpec ? "police" : "base"} spec.`, "success"); }}>
                          {car.policeSpec ? "Base spec" : "Police spec"}
                        </Button>
                      ) : null}
                    </div>
                  ) : null}

                  {car.key && (car.ownerEdit || (car.paintFinish?.edit && finishes.length > 0)) ? (
                    <div className="grid gap-2 sm:grid-cols-2">
                      {car.ownerEdit ? (
                        <Select defaultValue={car.owner || "shared"} onChange={(e) => upsertKeyed("owners", car.key!, { owner: e.target.value })} className="h-7 text-[11px]">
                          <option value="shared">Owner: Shared</option>
                          <option value="lucia">Owner: Lucia</option>
                          <option value="jason">Owner: Jason</option>
                        </Select>
                      ) : null}
                      {car.paintFinish?.edit && finishes.length > 0 ? (
                        <Select defaultValue={car.paintFinish.item || ""} onChange={(e) => e.target.value && upsertKeyed("finishes", car.key!, { finish: e.target.value })} className="h-7 text-[11px]">
                          <option value="">Paint: {car.paintFinish.name || "Keep"}</option>
                          {finishes.map((f) => <option key={f.item} value={f.item}>{f.name}</option>)}
                        </Select>
                      ) : null}
                    </div>
                  ) : null}

                  {car.key && car.driveEdit && offers.length > 0 ? (
                    <Select value={stagedDrive ? (stagedDrive.set ?? "") : (car.driveSet || "")} onChange={(e) => upsertKeyed("drives", car.key!, { set: e.target.value || null })} className="h-7 text-[11px]">
                      <option value="">Drive: Car’s own handling</option>
                      {offers.map((setHash) => {
                        const info = driveSets[setHash];
                        const dt = !info ? "" : info.share === 0 ? "RWD" : info.share === 1000 ? "FWD" : `AWD ${Math.round(info.share / 10)}%`;
                        return <option key={setHash} value={setHash}>{info ? `${info.label} (${dt} · ${info.torque} Nm)` : setHash}</option>;
                      })}
                    </Select>
                  ) : null}
                </div>
              );
            })}
            {!filteredVehicles.length ? <p className="col-span-full py-6 text-center text-muted-foreground">No vehicles match your filter.</p> : null}
          </div>
        </div>
      ) : null}

      {subTab === "add" ? (
        <div className="grid gap-3">
          <div className="relative">
            <Search className="pointer-events-none absolute top-2.5 left-2.5 size-4 text-muted-foreground" />
            <Input placeholder="Search 300+ GTA VI vehicles to add…" value={search} onChange={(e) => setSearch(e.target.value)} className="h-9 pl-8 text-xs" />
          </div>
          {stagedAdds.length > 0 ? <p className="rounded border border-good/40 bg-good/10 px-3 py-2 text-good">{stagedAdds.length} car(s) staged to add. Click Apply edits at the top to save.</p> : null}
          <div className="grid max-h-[500px] gap-2.5 overflow-auto pr-1 sm:grid-cols-2 lg:grid-cols-3">
            {filteredCat.map((model) => (
              <div key={model.model} className="flex items-center gap-2.5 rounded-xl border border-border bg-surface-2 p-2.5">
                <VehicleThumb model={model.model} label={model.label} />
                <div className="min-w-0 flex-1">
                  <strong className="block truncate text-foreground">{model.label}</strong>
                  <small className="block truncate text-[10px] text-muted-foreground">{model.class || "Vehicle"}</small>
                  <Button
                    size="sm"
                    variant="secondary"
                    className="mt-1.5 h-7"
                    onClick={() => {
                      const prev = Array.isArray(gEdit.add) ? (gEdit.add as Array<Record<string, unknown>>) : [];
                      updateGarage({ add: [...prev, { model: model.model }] });
                      push(`Staged adding ${model.label}.`, "success");
                    }}
                  >
                    <Plus className="size-3.5" /> Add
                  </Button>
                </div>
              </div>
            ))}
          </div>
        </div>
      ) : null}

      {subTab === "properties" ? (
        <div className="grid gap-4">
          {house ? (
            <div className="grid gap-2.5 rounded-lg border border-border bg-surface-2 p-3.5">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div>
                  <strong className="text-sm text-foreground">Restore Jason’s Key Lento house (experimental)</strong>
                  <p className="text-[11px] text-muted-foreground">
                    State: {house.house || "unknown"} · owned: {house.owned ? "yes" : "no"} · estate flag: {house.estateOn ? "on" : "off"}
                    {house.alreadyRestored ? " · already restored" : ""}
                  </p>
                </div>
                {edits.restoreSafehouse ? <Badge variant="good">Staged</Badge> : null}
              </div>
              <div className="flex flex-wrap gap-3">
                {STORY_HOMES.map((home) => {
                  const status = house.homes?.[home.id];
                  return (
                    <label key={home.id} className="flex cursor-pointer items-center gap-1.5 text-[11px]">
                      <input type="checkbox" disabled={status === "unknown"} checked={extraHomes.includes(home.id)} onChange={() => setExtraHomes((prev) => (prev.includes(home.id) ? prev.filter((x) => x !== home.id) : [...prev, home.id]))} />
                      <span>{home.label}</span>
                      {status ? <Badge variant={status === "open" ? "good" : "outline"}>{status}</Badge> : null}
                    </label>
                  );
                })}
              </div>
              <Button size="sm" variant="secondary" className="w-fit" disabled={!house.restorable && extraHomes.length === 0} onClick={() => { onStage({ ...edits, restoreSafehouse: { experimental: true, ...(extraHomes.length ? { homes: extraHomes } : {}) } }); push("Staged Key Lento house restore.", "success"); }}>
                Stage house restore
              </Button>
            </div>
          ) : null}

          <div className="grid gap-2 md:grid-cols-2 lg:grid-cols-3">
            {properties.map((prop) => (
              <div key={prop.id} className="flex items-center justify-between gap-2 rounded-lg border border-border bg-surface-2 p-3">
                <div className="min-w-0">
                  <strong className="block truncate text-foreground">{prop.label || prop.id}</strong>
                  <small className="text-[10px] text-muted-foreground">{prop.kind || "property"}{prop.storyGiven ? " · story" : ""}{prop.experimental ? " · exp" : ""}</small>
                </div>
                {prop.owned ? <Badge variant="good">Owned</Badge> : (
                  <Button
                    size="sm"
                    variant="outline"
                    onClick={() => {
                      const prev = Array.isArray(gEdit.properties) ? (gEdit.properties as Array<Record<string, unknown>>) : [];
                      const rest = prev.filter((p) => p.id !== prop.id);
                      updateGarage({ properties: [...rest, { id: prop.id, ...(prop.experimental ? { experimental: true } : {}) }] }, Boolean(prop.experimental));
                      push(`Staged property: ${prop.label || prop.id}.`, "success");
                    }}
                  >
                    Give
                  </Button>
                )}
              </div>
            ))}
          </div>
        </div>
      ) : null}

      {subTab === "tools" ? (
        <GaragePresetsAndSharePanel
          slot={slot}
          vehicles={vehicles}
          edits={edits}
          onStage={onStage}
        />
      ) : null}
    </div>
  );
}
