import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import {
  AlertTriangle,
  Car,
  CheckCircle2,
  Copy,
  Download,
  Pencil,
  Save,
  Share2,
  Sparkles,
  Trash2,
  Upload,
} from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input, Select, Textarea } from "@/components/ui/input";
import { useToast } from "@/components/ui/toast";
import { apiJson, friendlyError } from "@/lib/garage-api";
import { vehicleArtUrl } from "@/lib/sg-art";
import type { StagedEdits } from "./MoneyAndCombat";

export type ShareVehicle = {
  key?: string;
  guid?: string;
  label?: string;
  model?: string;
  where?: string;
  spotId?: string | null;
  plate?: string | null;
  modEdit?: boolean;
  policeSpec?: boolean;
  paintFinish?: { item?: string | null; name?: string | null; edit?: boolean };
};

type BuildPreset = {
  id: string;
  name: string;
  at?: number;
  model?: string;
  label?: string;
  finish?: string | null;
  parts?: Record<string, string>;
};

type PresetPlan = {
  preset?: string;
  kinds?: string[];
  counts?: { cars: number; applied: number; already: number; skipped: number };
  cars?: Array<{
    key: string;
    label?: string;
    why?: string | null;
    applied?: Array<{ slot?: string; what?: string; label?: string }>;
    already?: Array<{ slot?: string; what?: string; label?: string }>;
    skipped?: Array<{ slot?: string; what?: string; why?: string; label?: string }>;
  }>;
  edit?: {
    mods?: Array<{ key: string; set: Array<[string, string | null]> }>;
    finishes?: Array<{ key: string; finish: string }>;
  } | null;
  refused?: string;
  detail?: string;
};

type SharedCarOut = {
  key: string;
  model: string;
  label: string;
  plate?: string | null;
  appName?: string | null;
  code: string;
  length?: number;
  base?: string | null;
  spot?: string | null;
  car: Record<string, unknown>;
};

type ImportedCar = {
  car: Record<string, unknown>;
  code?: string | null;
  sent?: { label?: string; note?: string };
  summary?: {
    plate?: string | null;
    appName?: string | null;
    words?: number;
    rows?: number;
    parts?: string[];
    upgrades?: string[];
    trunk?: number | null;
  };
  notes?: Array<{ kind: string; name?: string; from?: string[]; count?: number; slots?: string[]; tested?: boolean; crash?: boolean }>;
  refused?: string | null;
  detail?: string | null;
  trial?: { log?: unknown[]; refused?: string; detail?: string } | null;
};

const ALL_KINDS = ["colour", "tint", "wheels", "part"] as const;

function downloadJson(filename: string, text: string) {
  const blob = new Blob([text], { type: "application/json" });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  a.remove();
  URL.revokeObjectURL(url);
}

function MiniThumb({ model, label }: { model?: string; label?: string }) {
  const [failed, setFailed] = useState(false);
  const src = useMemo(() => vehicleArtUrl(model, label), [model, label]);
  if (!src || failed) {
    return (
      <span className="grid h-10 w-14 shrink-0 place-items-center rounded-md border border-border bg-card text-muted-foreground">
        <Car className="size-4" />
      </span>
    );
  }
  return <img src={src} alt={label || ""} onError={() => setFailed(true)} className="h-10 w-14 shrink-0 rounded-md border border-border bg-card object-cover" />;
}

export function GaragePresetsAndSharePanel({
  slot,
  vehicles,
  edits,
  onStage,
}: {
  slot: string;
  vehicles: ShareVehicle[];
  edits: StagedEdits;
  onStage: (next: StagedEdits) => void;
}) {
  const { push } = useToast();
  const fileRef = useRef<HTMLInputElement>(null);
  const [mode, setMode] = useState<"presets" | "share" | "import" | "inspect">("presets");

  // Build presets
  const [presets, setPresets] = useState<BuildPreset[]>([]);
  const [presetLoading, setPresetLoading] = useState(false);
  const [saveKey, setSaveKey] = useState("");
  const [saveName, setSaveName] = useState("");
  const [selectedPresetId, setSelectedPresetId] = useState("");
  const [renameId, setRenameId] = useState<string | null>(null);
  const [renameVal, setRenameVal] = useState("");
  const [targetKeys, setTargetKeys] = useState<string[]>([]);
  const [kinds, setKinds] = useState<string[]>([...ALL_KINDS]);
  const [planResult, setPlanResult] = useState<PresetPlan | null>(null);

  // Share cars
  const [shareKeys, setShareKeys] = useState<string[]>([]);
  const [shareResult, setShareResult] = useState<{ cars: SharedCarOut[]; file?: string; fileExt?: string; refused?: string; detail?: string } | null>(null);
  const [shareBusy, setShareBusy] = useState(false);

  // Import car
  const [importCode, setImportCode] = useState("");
  const [importedCars, setImportedCars] = useState<ImportedCar[]>([]);
  const [importBusy, setImportBusy] = useState(false);
  const [importError, setImportError] = useState("");
  const [importTarget, setImportTarget] = useState("auto");
  const [importPlate, setImportPlate] = useState("");

  // Build parts inspector
  const [buildModel, setBuildModel] = useState("");
  const [buildPolice, setBuildPolice] = useState(false);
  const [inspectOut, setInspectOut] = useState<unknown>(null);

  const gEdit = useMemo(() => (edits.garage || {}) as Record<string, unknown>, [edits.garage]);
  const keyedVehicles = useMemo(() => vehicles.filter((v) => Boolean(v.key)), [vehicles]);
  const moddableVehicles = useMemo(() => vehicles.filter((v) => Boolean(v.key && (v.modEdit || v.paintFinish?.edit))), [vehicles]);
  const parkedVehicles = useMemo(() => vehicles.filter((v) => Boolean(v.key && v.spotId)), [vehicles]);

  const loadPresets = useCallback(async () => {
    setPresetLoading(true);
    try {
      const res = await apiJson<{ presets?: BuildPreset[] }>(`/api/garage/buildpresets?file=${encodeURIComponent(slot)}`);
      setPresets(res.presets || []);
    } catch (r) {
      push(friendlyError(r).text, "error");
    } finally {
      setPresetLoading(false);
    }
  }, [slot, push]);

  useEffect(() => {
    void loadPresets();
  }, [loadPresets]);

  useEffect(() => {
    if (!saveKey && moddableVehicles.length) setSaveKey(moddableVehicles[0].key!);
  }, [moddableVehicles, saveKey]);

  const savePreset = async () => {
    const name = saveName.trim();
    if (!saveKey || !name) return;
    // Include pending staged mod/finish edits for this car so users can save what they just built.
    const stagedMods = Array.isArray(gEdit.mods) ? (gEdit.mods as Array<{ key: string; set: Array<[string, string | null]> }>) : [];
    const stagedFin = Array.isArray(gEdit.finishes) ? (gEdit.finishes as Array<{ key: string; finish: string }>) : [];
    const carMod = stagedMods.find((m) => m.key === saveKey);
    const carFin = stagedFin.find((f) => f.key === saveKey);
    const pending: Record<string, unknown> = {};
    if (carMod?.set?.length) pending.set = carMod.set;
    if (carFin?.finish) pending.finish = carFin.finish;

    try {
      const res = await apiJson<{ presets?: BuildPreset[]; saved?: BuildPreset; refused?: string; detail?: string }>(
        "/api/garage/buildpresets",
        { body: { action: "save", file: slot, key: saveKey, name, ...(Object.keys(pending).length ? { pending } : {}) } },
      );
      if (res.refused) {
        push(`Could not save preset: ${res.refused}${res.detail ? ` (${res.detail})` : ""}`, "error");
        return;
      }
      setPresets(res.presets || []);
      if (res.saved?.id) setSelectedPresetId(res.saved.id);
      setSaveName("");
      push(`Saved build preset "${name}".`, "success");
    } catch (r) {
      push(friendlyError(r).text, "error");
    }
  };

  const deletePreset = async (id: string) => {
    try {
      const res = await apiJson<{ presets?: BuildPreset[] }>("/api/garage/buildpresets", { body: { action: "delete", id } });
      setPresets(res.presets || []);
      if (selectedPresetId === id) { setSelectedPresetId(""); setPlanResult(null); }
      push("Deleted build preset.", "info");
    } catch (r) {
      push(friendlyError(r).text, "error");
    }
  };

  const renamePreset = async (id: string) => {
    if (!renameVal.trim()) return;
    try {
      const res = await apiJson<{ presets?: BuildPreset[]; refused?: string }>("/api/garage/buildpresets", {
        body: { action: "rename", id, name: renameVal.trim() },
      });
      if (res.refused) { push(res.refused, "error"); return; }
      setPresets(res.presets || []);
      setRenameId(null);
      setRenameVal("");
      push("Renamed preset.", "success");
    } catch (r) {
      push(friendlyError(r).text, "error");
    }
  };

  const previewPreset = async () => {
    if (!selectedPresetId || !targetKeys.length || !kinds.length) return;
    setPlanResult(null);
    try {
      const res = await apiJson<PresetPlan>("/api/garage/buildpreset-preview", {
        body: { file: slot, id: selectedPresetId, keys: targetKeys, kinds },
      });
      setPlanResult(res);
      if (res.refused) push(`Preset refused: ${res.refused}`, "warn");
      else push(`Previewed on ${res.counts?.cars ?? 0} car(s): ${res.counts?.applied ?? 0} change(s) ready.`, "success");
    } catch (r) {
      push(friendlyError(r).text, "error");
    }
  };

  const stagePresetEdit = () => {
    const edit = planResult?.edit;
    if (!edit || (!edit.mods?.length && !edit.finishes?.length)) return;
    const prevMods = Array.isArray(gEdit.mods) ? [...(gEdit.mods as Array<{ key: string; set: Array<[string, string | null]> }>)] : [];
    for (const incoming of edit.mods || []) {
      const idx = prevMods.findIndex((m) => m.key === incoming.key);
      if (idx >= 0) {
        const merged = new Map<string, string | null>(prevMods[idx].set);
        for (const [s, w] of incoming.set) merged.set(s, w);
        prevMods[idx] = { key: incoming.key, set: Array.from(merged.entries()) };
      } else {
        prevMods.push(incoming);
      }
    }
    const prevFin = Array.isArray(gEdit.finishes) ? [...(gEdit.finishes as Array<{ key: string; finish: string }>)] : [];
    for (const fin of edit.finishes || []) {
      const idx = prevFin.findIndex((f) => f.key === fin.key);
      if (idx >= 0) prevFin[idx] = fin;
      else prevFin.push(fin);
    }
    onStage({
      ...edits,
      garage: {
        ...gEdit,
        experimental: true,
        ...(prevMods.length ? { mods: prevMods } : {}),
        ...(prevFin.length ? { finishes: prevFin } : {}),
      },
    });
    push(`Staged build preset across ${planResult.counts?.cars ?? 0} car(s). Click Apply edits to write.`, "success");
  };

  const generateShareCodes = async () => {
    if (!shareKeys.length) return;
    setShareBusy(true);
    setShareResult(null);
    try {
      const hasGarageEdits = Object.keys(gEdit).length > 0;
      const res = await apiJson<{ cars?: SharedCarOut[]; file?: string; fileExt?: string; refused?: string; detail?: string }>("/api/garage/share", {
        body: { file: slot, keys: shareKeys, ...(hasGarageEdits ? { garage: gEdit } : {}) },
      });
      if (res.refused) {
        setShareResult({ cars: [], refused: res.refused, detail: res.detail });
        push(`Share refused: ${res.refused}`, "error");
        return;
      }
      setShareResult({ cars: res.cars || [], file: res.file, fileExt: res.fileExt });
      push(`Generated ${res.cars?.length || 0} SGV2 vehicle share code(s).`, "success");
    } catch (r) {
      push(friendlyError(r).text, "error");
    } finally {
      setShareBusy(false);
    }
  };

  const decodeVehicleImport = async (raw: string, isFile = false) => {
    setImportBusy(true);
    setImportError("");
    setImportedCars([]);
    try {
      const res = await apiJson<{ cars?: ImportedCar[]; refused?: string; detail?: string }>("/api/garage/import", {
        body: isFile ? { file: slot, text: raw } : { file: slot, code: raw.trim() },
      });
      if (res.refused) {
        setImportError(`${res.refused}${res.detail ? `: ${res.detail}` : ""}`);
        return;
      }
      setImportedCars(res.cars || []);
      push(`Decoded ${res.cars?.length || 0} shared vehicle(s).`, "success");
    } catch (r) {
      setImportError(friendlyError(r).text);
    } finally {
      setImportBusy(false);
    }
  };

  const stageImportedCar = (item: ImportedCar) => {
    const entry: Record<string, unknown> = { car: item.car };
    if (importTarget.startsWith("replace:")) {
      entry.replace = importTarget.slice("replace:".length);
    } else if (importTarget.startsWith("spot:")) {
      entry.spot = importTarget.slice("spot:".length);
    }
    if (importPlate.trim()) entry.plate = importPlate.trim().toUpperCase();
    const prevShared = Array.isArray(gEdit.shared) ? (gEdit.shared as Array<Record<string, unknown>>) : [];
    onStage({
      ...edits,
      garage: { ...gEdit, experimental: true, shared: [...prevShared, entry] },
    });
    push(`Staged shared ${item.sent?.label || item.summary?.appName || "car"} into Garage edits!`, "success");
  };

  const toggleKey = (list: string[], setList: (n: string[]) => void, key: string) => {
    setList(list.includes(key) ? list.filter((x) => x !== key) : [...list, key]);
  };

  return (
    <div className="grid gap-4 text-xs">
      <div className="flex flex-wrap gap-1.5">
        <Button size="sm" variant={mode === "presets" ? "default" : "outline"} onClick={() => setMode("presets")}>
          <Save className="size-3.5" /> Build presets ({presets.length})
        </Button>
        <Button size="sm" variant={mode === "share" ? "default" : "outline"} onClick={() => setMode("share")}>
          <Share2 className="size-3.5" /> Share cars (SGV2)
        </Button>
        <Button size="sm" variant={mode === "import" ? "default" : "outline"} onClick={() => setMode("import")}>
          <Upload className="size-3.5" /> Import shared car
        </Button>
        <Button size="sm" variant={mode === "inspect" ? "default" : "outline"} onClick={() => setMode("inspect")}>
          Inspect build parts
        </Button>
      </div>

      {/* ---------------- BUILD PRESETS ---------------- */}
      {mode === "presets" ? (
        <div className="grid gap-3.5">
          <div className="grid gap-2.5 rounded-xl border border-border bg-surface-2 p-3.5">
            <div>
              <strong className="text-sm text-foreground">Save a car’s build as a reusable preset</strong>
              <p className="text-[11px] text-muted-foreground">Stored locally on this computer (never inside your save). Includes pending Mod shop &amp; paint edits.</p>
            </div>
            <div className="flex flex-wrap gap-2">
              <Select value={saveKey} onChange={(e) => setSaveKey(e.target.value)} className="h-8 min-w-[200px] flex-1 text-xs">
                {moddableVehicles.map((v) => (
                  <option key={v.key} value={v.key}>{v.label || v.key}{v.plate ? ` · ${v.plate}` : ""}</option>
                ))}
              </Select>
              <Input value={saveName} onChange={(e) => setSaveName(e.target.value)} maxLength={40} placeholder="Preset name (e.g. Vice Night Matte)…" className="h-8 min-w-[180px] flex-1 text-xs" />
              <Button size="sm" disabled={!saveKey || !saveName.trim()} onClick={() => void savePreset()}>
                <Save className="size-3.5" /> Save preset
              </Button>
            </div>
          </div>

          {presetLoading ? <p className="text-muted-foreground">Loading build presets…</p> : null}
          {!presetLoading && !presets.length ? (
            <p className="rounded-xl border border-border bg-surface-2 px-4 py-6 text-center text-muted-foreground">
              No saved build presets yet. Pick a car above and save its build to reuse across your garage.
            </p>
          ) : null}

          <div className="grid gap-2 md:grid-cols-2">
            {presets.map((p) => {
              const selected = selectedPresetId === p.id;
              const partCount = Object.keys(p.parts || {}).length;
              return (
                <div
                  key={p.id}
                  className={`grid gap-2 rounded-xl border p-3 ${selected ? "border-good/60 bg-good/10" : "border-border bg-surface-2"}`}
                >
                  <div className="flex items-center gap-2.5">
                    <MiniThumb model={p.model} label={p.label} />
                    <div className="min-w-0 flex-1">
                      {renameId === p.id ? (
                        <div className="flex gap-1.5">
                          <Input value={renameVal} onChange={(e) => setRenameVal(e.target.value)} maxLength={40} className="h-7 text-xs" />
                          <Button size="sm" className="h-7" onClick={() => void renamePreset(p.id)}>Save</Button>
                        </div>
                      ) : (
                        <>
                          <strong className="block truncate text-foreground">{p.name}</strong>
                          <small className="block truncate text-[10px] text-muted-foreground">
                            {p.label || p.model} · {partCount} part{partCount === 1 ? "" : "s"}{p.finish ? " · paint finish" : ""}
                          </small>
                        </>
                      )}
                    </div>
                  </div>
                  <div className="flex flex-wrap gap-1.5">
                    <Button size="sm" variant={selected ? "default" : "secondary"} onClick={() => { setSelectedPresetId(p.id); setPlanResult(null); }}>
                      {selected ? "Selected" : "Apply to cars…"}
                    </Button>
                    <Button size="sm" variant="outline" onClick={() => { setRenameId(p.id); setRenameVal(p.name); }}>
                      <Pencil className="size-3.5" /> Rename
                    </Button>
                    <Button size="sm" variant="outline" onClick={() => void deletePreset(p.id)}>
                      <Trash2 className="size-3.5" />
                    </Button>
                  </div>
                </div>
              );
            })}
          </div>

          {selectedPresetId ? (
            <div className="grid gap-3 rounded-xl border border-border bg-surface-2 p-3.5">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <strong className="text-foreground">Apply preset to target cars (experimental)</strong>
                <div className="flex gap-2">
                  <Button size="sm" variant="outline" onClick={() => setTargetKeys(moddableVehicles.map((v) => v.key!))}>Select all editable</Button>
                  <Button size="sm" variant="ghost" onClick={() => setTargetKeys([])}>Clear</Button>
                </div>
              </div>
              <div className="flex flex-wrap gap-3">
                {ALL_KINDS.map((k) => (
                  <label key={k} className="flex cursor-pointer items-center gap-1.5 capitalize">
                    <input type="checkbox" checked={kinds.includes(k)} onChange={() => toggleKey(kinds, setKinds, k)} />
                    <span>{k}</span>
                  </label>
                ))}
              </div>
              <div className="grid max-h-48 gap-1.5 overflow-auto pr-1 sm:grid-cols-2 lg:grid-cols-3">
                {moddableVehicles.map((v) => {
                  const checked = targetKeys.includes(v.key!);
                  return (
                    <label key={v.key} className={`flex cursor-pointer items-center gap-2 rounded-lg border px-2.5 py-1.5 ${checked ? "border-good/50 bg-good/10" : "border-border bg-card"}`}>
                      <input type="checkbox" checked={checked} onChange={() => toggleKey(targetKeys, setTargetKeys, v.key!)} />
                      <span className="truncate">{v.label || v.key}</span>
                    </label>
                  );
                })}
              </div>
              <div className="flex flex-wrap gap-2">
                <Button size="sm" variant="outline" disabled={!targetKeys.length || !kinds.length} onClick={() => void previewPreset()}>
                  Preview changes
                </Button>
                <Button size="sm" disabled={!planResult?.edit || Boolean(planResult.refused)} onClick={stagePresetEdit}>
                  <CheckCircle2 className="size-3.5" /> Stage preset edits
                </Button>
              </div>
              {planResult ? (
                planResult.refused ? (
                  <p className="rounded border border-danger/40 bg-danger/10 p-2.5 text-danger">{planResult.refused}: {planResult.detail || ""}</p>
                ) : (
                  <div className="grid gap-1.5 rounded-lg border border-border bg-card p-3">
                    <div className="flex flex-wrap gap-2">
                      <Badge variant="good">{planResult.counts?.cars ?? 0} car(s) changing</Badge>
                      <Badge variant="good">{planResult.counts?.applied ?? 0} applied</Badge>
                      <Badge variant="outline">{planResult.counts?.already ?? 0} already matched</Badge>
                      <Badge variant="warn">{planResult.counts?.skipped ?? 0} skipped</Badge>
                    </div>
                    {(planResult.cars || []).slice(0, 12).map((c) => (
                      <div key={c.key} className="flex items-center justify-between text-[11px] text-muted-foreground">
                        <span>{c.label || c.key}</span>
                        <span>{c.why ? `skipped (${c.why})` : `+${c.applied?.length ?? 0} / =${c.already?.length ?? 0} / skip ${c.skipped?.length ?? 0}`}</span>
                      </div>
                    ))}
                  </div>
                )
              ) : null}
            </div>
          ) : null}
        </div>
      ) : null}

      {/* ---------------- SHARE CARS (SGV2) ---------------- */}
      {mode === "share" ? (
        <div className="grid gap-3">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <p className="text-[11px] text-muted-foreground">Select one or more cars to export as <code>SGV2-…</code> codes or a <code>.sgvehicle.json</code> file.</p>
            <div className="flex gap-2">
              <Button size="sm" variant="outline" onClick={() => setShareKeys(keyedVehicles.slice(0, 10).map((v) => v.key!))}>Select first 10</Button>
              <Button size="sm" variant="ghost" onClick={() => setShareKeys([])}>Clear</Button>
            </div>
          </div>
          <div className="grid max-h-60 gap-1.5 overflow-auto pr-1 sm:grid-cols-2 lg:grid-cols-3">
            {keyedVehicles.map((v) => {
              const checked = shareKeys.includes(v.key!);
              return (
                <label key={v.key} className={`flex cursor-pointer items-center gap-2 rounded-lg border p-2 ${checked ? "border-good/50 bg-good/10" : "border-border bg-surface-2"}`}>
                  <input type="checkbox" checked={checked} onChange={() => toggleKey(shareKeys, setShareKeys, v.key!)} />
                  <MiniThumb model={v.model} label={v.label} />
                  <span className="min-w-0 flex-1">
                    <strong className="block truncate text-foreground">{v.label || v.key}</strong>
                    <small className="block truncate text-[10px] text-muted-foreground">{v.plate || v.where || "parked"}</small>
                  </span>
                </label>
              );
            })}
          </div>
          <div className="flex flex-wrap gap-2">
            <Button size="sm" disabled={!shareKeys.length || shareBusy} onClick={() => void generateShareCodes()}>
              <Share2 className="size-3.5" /> {shareBusy ? "Generating…" : `Generate codes (${shareKeys.length})`}
            </Button>
            {shareResult?.file ? (
              <Button size="sm" variant="outline" onClick={() => {
                const name = `savebench-vehicles${shareResult.fileExt || ".sgvehicle.json"}`;
                downloadJson(name, shareResult.file!);
                push(`Downloaded ${name}.`, "success");
              }}>
                <Download className="size-3.5" /> Download .sgvehicle.json
              </Button>
            ) : null}
          </div>
          {shareResult?.refused ? (
            <p className="rounded border border-danger/40 bg-danger/10 px-3 py-2 text-danger">{shareResult.refused}{shareResult.detail ? `: ${shareResult.detail}` : ""}</p>
          ) : null}
          {shareResult?.cars?.length ? (
            <div className="grid gap-2">
              {shareResult.cars.map((c) => (
                <div key={c.key} className="grid gap-1.5 rounded-xl border border-border bg-surface-2 p-3">
                  <div className="flex items-center justify-between gap-2">
                    <div className="flex items-center gap-2">
                      <MiniThumb model={c.model} label={c.label} />
                      <div>
                        <strong className="text-foreground">{c.label}</strong>
                        <small className="block text-[10px] text-muted-foreground">{c.plate || "No plate"}{c.length ? ` · ${c.length} chars` : ""}</small>
                      </div>
                    </div>
                    <Button size="sm" variant="secondary" onClick={async () => {
                      try { await navigator.clipboard.writeText(c.code); push(`Copied SGV2 code for ${c.label}.`, "success"); }
                      catch { push("Copy the code from the box below.", "info"); }
                    }}>
                      <Copy className="size-3.5" /> Copy
                    </Button>
                  </div>
                  <code className="break-all rounded bg-card px-2 py-1.5 font-mono text-[10px] text-foreground select-all">{c.code}</code>
                </div>
              ))}
            </div>
          ) : null}
        </div>
      ) : null}

      {/* ---------------- IMPORT SHARED CAR ---------------- */}
      {mode === "import" ? (
        <div className="grid gap-3">
          <div className="grid gap-2 rounded-xl border border-border bg-surface-2 p-3.5">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div>
                <strong className="text-sm text-foreground">Import vehicle share code or file</strong>
                <p className="text-[11px] text-muted-foreground">Paste an <code>SGV2-…</code> or legacy <code>SGV1-…</code> code, or load a <code>.sgvehicle.json</code> file.</p>
              </div>
              <div>
                <input
                  ref={fileRef}
                  type="file"
                  accept=".json,.sgvehicle.json"
                  className="hidden"
                  onChange={async (e) => {
                    const f = e.target.files?.[0];
                    if (!f) return;
                    const txt = await f.text();
                    await decodeVehicleImport(txt, true);
                    e.target.value = "";
                  }}
                />
                <Button size="sm" variant="outline" onClick={() => fileRef.current?.click()}>
                  <Upload className="size-3.5" /> Load .sgvehicle.json
                </Button>
              </div>
            </div>
            <Textarea
              placeholder="Paste SGV2-… or SGV1-… vehicle share code…"
              value={importCode}
              onChange={(e) => setImportCode(e.target.value)}
              className="min-h-[72px] font-mono text-xs"
            />
            <div className="flex flex-wrap gap-2">
              <Button size="sm" disabled={!importCode.trim() || importBusy} onClick={() => void decodeVehicleImport(importCode, false)}>
                <Sparkles className="size-3.5" /> {importBusy ? "Checking…" : "Preview import"}
              </Button>
            </div>
            {importError ? <p className="rounded border border-danger/40 bg-danger/10 px-3 py-2 text-danger">{importError}</p> : null}
          </div>

          {importedCars.length > 0 ? (
            <div className="grid gap-2.5">
              <div className="flex flex-wrap gap-2 rounded-lg border border-border bg-surface-2 p-3">
                <Select value={importTarget} onChange={(e) => setImportTarget(e.target.value)} className="h-8 min-w-[200px] flex-1 text-xs">
                  <option value="auto">Destination: Automatic empty spot</option>
                  {parkedVehicles.map((v) => (
                    <option key={v.key} value={`replace:${v.key}`}>Replace: {v.label || v.key} ({v.plate || v.spotId})</option>
                  ))}
                </Select>
                <Input value={importPlate} onChange={(e) => setImportPlate(e.target.value.toUpperCase())} maxLength={8} placeholder="Optional custom plate" className="h-8 w-44 font-mono text-xs uppercase" />
              </div>
              {importedCars.map((ic, idx) => (
                <div key={idx} className="grid gap-2 rounded-xl border border-border bg-surface-2 p-3.5">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="flex items-center gap-2.5">
                      <MiniThumb model={String(ic.car.model || "")} label={ic.sent?.label || ic.summary?.appName || ""} />
                      <div>
                        <strong className="text-sm text-foreground">{ic.sent?.label || ic.summary?.appName || String(ic.car.model || "Shared car")}</strong>
                        <small className="block text-[10px] text-muted-foreground">
                          {ic.summary?.plate ? `Plate ${ic.summary.plate} · ` : ""}{ic.summary?.words ?? 0} part words · {ic.summary?.rows ?? 0} rows
                          {ic.summary?.upgrades?.length ? ` · ${ic.summary.upgrades.join(", ")}` : ""}
                        </small>
                      </div>
                    </div>
                    {ic.refused ? (
                      <Badge variant="bad">{ic.refused}</Badge>
                    ) : (
                      <Button size="sm" onClick={() => stageImportedCar(ic)}>
                        <CheckCircle2 className="size-3.5" /> Stage car
                      </Button>
                    )}
                  </div>
                  {ic.refused && ic.detail ? <p className="text-[11px] text-danger">{ic.detail}</p> : null}
                  {ic.notes?.length ? (
                    <div className="flex flex-wrap gap-1.5">
                      {ic.notes.map((n, ni) => (
                        <Badge key={ni} variant="warn">
                          <AlertTriangle className="mr-1 size-3" />
                          {n.kind === "livery_other" ? `Other car livery: ${n.name || ""}` : n.kind === "parts_other" ? `${n.count} other-car parts` : n.kind === "parts_skipped" ? `${n.count} incompatible parts skipped` : n.kind === "stock" ? "Stock build (no custom mods)" : n.kind === "police_spec" ? "Police spec" : n.kind}
                        </Badge>
                      ))}
                    </div>
                  ) : null}
                </div>
              ))}
            </div>
          ) : null}
        </div>
      ) : null}

      {/* ---------------- BUILD PARTS INSPECTOR ---------------- */}
      {mode === "inspect" ? (
        <div className="grid gap-3">
          <div className="flex flex-wrap items-center gap-2">
            <Input placeholder="8-hex model hash…" value={buildModel} onChange={(e) => setBuildModel(e.target.value)} className="h-8 max-w-xs font-mono text-xs" />
            <label className="flex items-center gap-1.5 text-[11px] text-muted-foreground"><input type="checkbox" checked={buildPolice} onChange={(e) => setBuildPolice(e.target.checked)} /> Police</label>
            <Button size="sm" variant="outline" disabled={!buildModel.trim()} onClick={async () => {
              try {
                setInspectOut(await apiJson<unknown>(`/api/garage/build?model=${encodeURIComponent(buildModel.trim())}&police=${buildPolice ? "1" : "0"}`));
              } catch (r) {
                push(friendlyError(r).text, "error");
              }
            }}>
              Inspect build parts
            </Button>
          </div>
          {inspectOut ? <pre className="max-h-72 overflow-auto rounded-lg border border-border bg-surface-2 p-3 font-mono text-[11px]">{JSON.stringify(inspectOut, null, 2)}</pre> : null}
        </div>
      ) : null}
    </div>
  );
}
