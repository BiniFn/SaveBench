import { useEffect, useRef, useState } from "react";
import { Box, LoaderCircle, ShieldAlert } from "lucide-react";
import { apiJson } from "@/lib/garage-api";

function ensureStylesheet(href: string) {
  if (document.querySelector(`link[data-sb-host="${href}"]`)) return;
  const link = document.createElement("link");
  link.rel = "stylesheet";
  link.href = href;
  link.dataset.sbHost = href;
  document.head.appendChild(link);
}

const WARDROBE_CSS = [
  "/wardrobe/shell.css",
  "/wardrobe/viewer.css",
  "/wardrobe/browse.css",
  "/wardrobe/browse-other.css",
  "/wardrobe/builder.css",
  "/wardrobe/looks.css",
  "/wardrobe/lighting.css",
  "/wardrobe/share.css",
];

type DynamicModule = Record<string, unknown>;
type Models3dResponse = {
  available?: boolean;
  assets?: { base?: string; gate?: { state?: string; reason?: string } };
  reason?: string;
  error?: string;
};

async function loadExternalModule(url: string): Promise<DynamicModule> {
  return (await import(/* @vite-ignore */ url)) as DynamicModule;
}

async function resolveAssets3d(): Promise<{ ok: true; info: Models3dResponse; manifest: Record<string, unknown>; base: string } | { ok: false; reason: string }> {
  const models = await apiJson<Models3dResponse>("/api/models3d").catch(() => null);
  if (!models?.assets?.base) {
    return { ok: false, reason: "The local 3D model service did not return an asset base URL." };
  }
  const base = models.assets.base.endsWith("/") ? models.assets.base : `${models.assets.base}/`;
  const gateState = models.assets.gate?.state;
  if (gateState === "no_token") {
    return {
      ok: false,
      reason: "Remote 3D garment/NPC/vehicle meshes on savegarage.dev require a Save Garage install token (not available on this SaveBench install). Local 2D weapon photos, vehicle photos, and character portraits still work offline.",
    };
  }
  try {
    const res = await fetch(`${base}manifest.json`, { cache: "no-store" });
    if (!res.ok) {
      return {
        ok: false,
        reason: `3D asset server returned HTTP ${res.status} for manifest.json. Configure a local assets3d cache or use the 2D catalog & photos below.`,
      };
    }
    const manifest = (await res.json()) as Record<string, unknown>;
    return { ok: true, info: models, manifest, base };
  } catch {
    return {
      ok: false,
      reason: "Could not reach the 3D assets manifest. Local 2D weapon, vehicle, and character art remain available.",
    };
  }
}

function Unavailable3DCard({ title, reason }: { title: string; reason: string }) {
  return (
    <div className="flex items-start gap-3 rounded-xl border border-border bg-surface-2 px-4 py-3.5 text-xs">
      <span className="grid size-9 shrink-0 place-items-center rounded-lg border border-border bg-card text-muted-foreground">
        <Box className="size-4" />
      </span>
      <div className="grid gap-1">
        <div className="flex flex-wrap items-center gap-2">
          <strong className="text-foreground">{title}</strong>
          <span className="inline-flex items-center gap-1 rounded-full border border-warn/35 bg-warn/10 px-2 py-0.5 text-[10px] text-warn">
            <ShieldAlert className="size-3" /> Assets unavailable
          </span>
        </div>
        <p className="leading-relaxed text-muted-foreground">{reason}</p>
      </div>
    </div>
  );
}

export function TeleportMapHost({
  onPick,
}: {
  onPick?: (coords: { x: number; y: number; z?: number }) => void;
}) {
  const hostRef = useRef<HTMLDivElement>(null);
  const [status, setStatus] = useState<"loading" | "ready" | "error">("loading");
  const [error, setError] = useState("");
  const pickRef = useRef(onPick);

  useEffect(() => { pickRef.current = onPick; }, [onPick]);

  useEffect(() => {
    let cancelled = false;
    let dispose: (() => void) | undefined;

    (async () => {
      try {
        const mod = await loadExternalModule("/teleport-map.js");
        const loadData = mod.loadData as ((base: string) => Promise<unknown>) | undefined;
        const createMap = mod.createMap as
          | ((el: HTMLElement, data: unknown, opts: Record<string, unknown>) => Promise<{ destroy?: () => void; dispose?: () => void }>)
          | undefined;
        if (!loadData || !createMap) throw new Error("Teleport map module did not expose expected API.");
        const data = await loadData("/map/");
        if (cancelled || !hostRef.current) return;
        const instance = await createMap(hostRef.current, data, {
          onPick: (x: number, y: number, z?: number) => pickRef.current?.({ x, y, z }),
          onClick: (pt: { x?: number; y?: number; z?: number }) => {
            if (typeof pt?.x === "number" && typeof pt?.y === "number") {
              pickRef.current?.({ x: pt.x, y: pt.y, z: pt.z });
            }
          },
        });
        dispose = () => { instance?.destroy?.(); instance?.dispose?.(); };
        if (!cancelled) setStatus("ready");
      } catch (reason) {
        if (!cancelled) {
          setError(reason instanceof Error ? reason.message : "Could not initialize interactive map.");
          setStatus("error");
        }
      }
    })();

    return () => { cancelled = true; dispose?.(); };
  }, []);

  return (
    <div className="relative min-h-[380px] overflow-hidden rounded-xl border border-border bg-surface-2">
      {status === "loading" ? (
        <div className="absolute inset-0 z-10 flex items-center justify-center gap-2 bg-surface-2/90 text-xs text-muted-foreground">
          <LoaderCircle className="size-4 animate-spin" /> Loading Leonida map…
        </div>
      ) : null}
      {status === "error" ? (
        <div className="p-4 text-xs text-warn">
          Interactive map could not start in this browser ({error}). You can still enter X / Y / Z coordinates directly above.
        </div>
      ) : null}
      <div ref={hostRef} className="h-[380px] w-full" />
    </div>
  );
}

export function Wardrobe3DHost({ slot, character }: { slot: string; character: string }) {
  const hostRef = useRef<HTMLDivElement>(null);
  const [status, setStatus] = useState<"loading" | "ready" | "error">("loading");
  const [error, setError] = useState("");

  useEffect(() => {
    let cancelled = false;
    let mod: DynamicModule | null = null;

    (async () => {
      try {
        const resolved = await resolveAssets3d();
        if (cancelled || !hostRef.current) return;
        if (!resolved.ok) {
          setError(resolved.reason);
          setStatus("error");
          return;
        }
        WARDROBE_CSS.forEach(ensureStylesheet);
        const viewerMod = await loadExternalModule("/viewer3d.js");
        mod = await loadExternalModule("/wardrobe/index.js");
        const mount = mod.mount as ((root: HTMLElement, host: Record<string, unknown>) => Promise<void>) | undefined;
        if (!mount) throw new Error("Wardrobe viewer module did not expose mount().");

        const m3dState = { assets: resolved.info.assets, manifest: resolved.manifest };
        const hostBridge: Record<string, unknown> = {
          contract: 1,
          version: "2.0.0",
          demo: false,
          file: () => slot,
          who: () => (character === "jason" ? "jason" : "lucia"),
          api: (path: string, body?: unknown) => apiJson(path, body !== undefined ? { body } : undefined),
          T: (s: string) => s,
          esc: (s: string) => String(s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c] || c)),
          lang: () => document.documentElement.lang || "en",
          experimental: () => true,
          platform: () => "ps5",
          models3d: () => m3dState,
          loadModels3d: async () => m3dState,
          viewerModule: async () => viewerMod,
          quality: () => "web",
          setQuality: () => {},
          guard: async () => () => {},
          toast: () => {},
          lost: () => false,
          outfitEditor: async () => apiJson(`/api/outfit-editor?file=${encodeURIComponent(slot)}`).catch(() => null),
          editorDraft: () => ({ slots: {} }),
          stageSlot: () => {},
          lastCheck: () => null,
          outfitSlots: () => [],
          takeEdit: () => null,
          charLooks: () => null,
          useCharLook: () => false,
          goTo: () => {},
          npcLook: () => null,
          pickModel: async () => {},
          wearNow: () => false,
          wornNow: () => null,
          close: () => {},
        };

        await mount(hostRef.current, hostBridge);
        if (!cancelled) setStatus("ready");
      } catch (reason) {
        if (!cancelled) {
          setError(reason instanceof Error ? reason.message : "Could not mount 3D Wardrobe viewer.");
          setStatus("error");
        }
      }
    })();

    return () => {
      cancelled = true;
      try { (mod?.unmount as (() => void) | undefined)?.(); } catch { /* ignore */ }
    };
  }, [slot, character]);

  if (status === "error") return <Unavailable3DCard title="3D Wardrobe viewer" reason={error} />;
  return (
    <div className="relative min-h-[440px] overflow-hidden rounded-xl border border-border bg-surface-2">
      {status === "loading" ? (
        <div className="absolute inset-0 z-10 flex items-center justify-center gap-2 bg-surface-2/90 text-xs text-muted-foreground">
          <LoaderCircle className="size-4 animate-spin" /> Checking 3D Wardrobe assets…
        </div>
      ) : null}
      <div ref={hostRef} className="min-h-[440px] w-full" />
    </div>
  );
}

export function Garage3DHost({ modelUrl }: { modelUrl?: string | null }) {
  const hostRef = useRef<HTMLDivElement>(null);
  const [status, setStatus] = useState<"loading" | "ready" | "error">("loading");
  const [error, setError] = useState("");

  useEffect(() => {
    let cancelled = false;
    let dispose: (() => void) | undefined;

    (async () => {
      try {
        const resolved = await resolveAssets3d();
        if (cancelled || !hostRef.current) return;
        if (!resolved.ok) {
          setError(resolved.reason);
          setStatus("error");
          return;
        }
        const mod = await loadExternalModule("/viewer3d.js");
        const ViewerCtor = (mod.Showroom || mod.Viewer) as
          | (new (el: HTMLElement, opts?: Record<string, unknown>) => { load?: (u: string) => Promise<void>; dispose?: () => void })
          | undefined;
        if (!ViewerCtor) throw new Error("viewer3d.js did not expose Showroom/Viewer.");
        const viewer = new ViewerCtor(hostRef.current, {});
        dispose = () => viewer.dispose?.();
        if (modelUrl && viewer.load) await viewer.load(modelUrl);
        if (!cancelled) setStatus("ready");
      } catch (reason) {
        if (!cancelled) {
          setError(reason instanceof Error ? reason.message : "Could not start 3D Garage viewer.");
          setStatus("error");
        }
      }
    })();

    return () => { cancelled = true; dispose?.(); };
  }, [modelUrl]);

  if (status === "error") return <Unavailable3DCard title="3D Garage showroom" reason={error} />;
  return (
    <div className="relative min-h-[340px] overflow-hidden rounded-xl border border-border bg-surface-2">
      {status === "loading" ? (
        <div className="absolute inset-0 z-10 flex items-center justify-center gap-2 bg-surface-2/90 text-xs text-muted-foreground">
          <LoaderCircle className="size-4 animate-spin" /> Checking 3D Showroom assets…
        </div>
      ) : null}
      <div ref={hostRef} className="h-[340px] w-full" />
    </div>
  );
}
