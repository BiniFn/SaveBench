export type ArtEntry = [label: string, file: string, w: number, h: number];
type SgArtGlobal = {
  weapons?: Record<string, ArtEntry>;
  vehicles?: Record<string, ArtEntry>;
  credits?: {
    weapons?: Array<[label: string, file: string, ...rest: unknown[]]>;
    vehicles?: Array<[label: string, file: string, ...rest: unknown[]]>;
  };
};

function art(): SgArtGlobal {
  return (window as unknown as { SG_ART?: SgArtGlobal }).SG_ART || {};
}

let vehicleByLabel: Map<string, string> | null = null;
let weaponByLabel: Map<string, string> | null = null;

function norm(s: string) {
  return s.toLowerCase().replace(/[^a-z0-9]/g, "");
}

function buildMaps() {
  const a = art();
  if (!vehicleByLabel && a.vehicles) {
    vehicleByLabel = new Map();
    for (const entry of Object.values(a.vehicles)) {
      if (entry?.[0] && entry?.[1]) vehicleByLabel.set(norm(entry[0]), entry[1]);
    }
    for (const row of a.credits?.vehicles || []) {
      if (row?.[0] && row?.[1]) vehicleByLabel.set(norm(row[0]), row[1]);
    }
  }
  if (!weaponByLabel && a.weapons) {
    weaponByLabel = new Map();
    for (const entry of Object.values(a.weapons)) {
      if (entry?.[0] && entry?.[1]) weaponByLabel.set(norm(entry[0]), entry[1]);
    }
    for (const row of a.credits?.weapons || []) {
      if (row?.[0] && row?.[1]) weaponByLabel.set(norm(row[0]), row[1]);
    }
  }
}

export function weaponArtUrl(specOrKit?: string | null, label?: string | null): string {
  const a = art();
  if (specOrKit && a.weapons?.[specOrKit]?.[1]) {
    return `/art/weapons/${a.weapons[specOrKit][1]}`;
  }
  buildMaps();
  if (label && weaponByLabel) {
    const file = weaponByLabel.get(norm(label));
    if (file) return `/art/weapons/${file}`;
  }
  return "";
}

export function vehicleArtUrl(modelHash?: string | null, label?: string | null): string {
  const a = art();
  if (modelHash && a.vehicles?.[modelHash.toLowerCase()]?.[1]) {
    return `/art/vehicles/${a.vehicles[modelHash.toLowerCase()][1]}`;
  }
  buildMaps();
  if (label && vehicleByLabel) {
    const file = vehicleByLabel.get(norm(label));
    if (file) return `/art/vehicles/${file}`;
  }
  if (modelHash && /^[0-9a-f]{8}$/i.test(modelHash)) {
    return `/art/vehicles/${modelHash.toLowerCase()}-320.webp`;
  }
  return "";
}

export function charAvatarUrl(who: string): string {
  return who === "jason" ? "/art/jason-avatar-256.webp" : "/art/lucia-avatar-256.webp";
}

export function formatJobLogEntry(entry: unknown): string {
  if (typeof entry === "string") return entry;
  if (entry && typeof entry === "object") {
    const obj = entry as { t?: number; m?: string; msg?: string; message?: string; line?: string };
    const text = obj.m ?? obj.msg ?? obj.message ?? obj.line ?? JSON.stringify(obj);
    if (typeof obj.t === "number" && Number.isFinite(obj.t)) {
      const d = new Date(obj.t < 1e12 ? obj.t * 1000 : obj.t);
      const ts = d.toTimeString().slice(0, 8);
      return `[${ts}] ${text}`;
    }
    return String(text);
  }
  return String(entry ?? "");
}
