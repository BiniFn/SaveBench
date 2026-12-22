import { useEffect, useRef, useState } from "react";
import { LoaderCircle } from "lucide-react";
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

async function loadExternalModule(url: string): Promise<DynamicModule> {
  // Runtime same-origin ES module import; Vite does not bundle these battle-tested viewers.
  return (await import(/* @vite-ignore */ url)) as DynamicModule;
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

  useEffect(() => {
    pickRef.current = onPick;
  }, [onPick]);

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
        dispose = () => {
          instance?.destroy?.();
          instance?.dispose?.();
        };
        if (!cancelled) setStatus("ready");
      } catch (reason) {
        if (!cancelled) {
          setError(reason instanceof Error ? reason.message : "Could not initialize interactive map.");
          setStatus("error");
        }
      }
    })();

    return () => {
      cancelled = true;
      dispose?.();
    };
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

export function Wardrobe3DHost({
  slot,
  character,
}: {
  slot: string;
  character: string;
}) {
  const hostRef = useRef<HTMLDivElement>(null);
  const [status, setStatus] = useState<"loading" | "ready" | "error">("loading");
  const [error, setError] = useState("");

  useEffect(() => {
    let cancelled = false;
    let mod: DynamicModule | null = null;
    WARDROBE_CSS.forEach(ensureStylesheet);

    (async () => {
      try {
        const models = await apiJson<{ available?: boolean; reason?: string; error?: string }>("/api/models3d").catch(
          (): { available?: boolean; reason?: string; error?: string } => ({
            available: false,
            reason: "3D model service did not respond.",
          }),
        );
        if (!hostRef.current || cancelled) return;
        if (models.available === false) {
          setError(models.reason || models.error || "3D garment models are not configured or cached locally yet.");
          setStatus("error");
          return;
        }
        mod = await loadExternalModule("/wardrobe/index.js");
        const mount = mod.mount as ((root: HTMLElement, host: Record<string, unknown>) => Promise<void>) | undefined;
        if (!mount) throw new Error("Wardrobe viewer module did not expose mount().");
        await mount(hostRef.current, {
          slot,
          character,
          getSlot: () => slot,
          getCharacter: () => character,
          modelsInfo: models,
        });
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
      try {
        (mod?.unmount as (() => void) | undefined)?.();
      } catch {
        /* ignore cleanup errors */
      }
    };
  }, [slot, character]);

  return (
    <div className="relative min-h-[420px] overflow-hidden rounded-xl border border-border bg-surface-2">
      {status === "loading" ? (
        <div className="absolute inset-0 z-10 flex items-center justify-center gap-2 bg-surface-2/90 text-xs text-muted-foreground">
          <LoaderCircle className="size-4 animate-spin" /> Initializing 3D Wardrobe viewer…
        </div>
      ) : null}
      {status === "error" ? (
        <div className="p-4 text-xs text-muted-foreground">
          <strong className="text-foreground">3D preview unavailable right now</strong>
          <p className="mt-1">{error}</p>
        </div>
      ) : null}
      <div ref={hostRef} className="min-h-[420px] w-full" />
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
        const models = await apiJson<{ available?: boolean; reason?: string; error?: string }>("/api/models3d").catch(
          (): { available?: boolean; reason?: string; error?: string } => ({
            available: false,
            reason: "3D vehicle model cache is not available.",
          }),
        );
        if (cancelled || !hostRef.current) return;
        if (models.available === false) {
          setError(models.reason || models.error || "3D vehicle models are not configured or cached locally yet.");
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

    return () => {
      cancelled = true;
      dispose?.();
    };
  }, [modelUrl]);

  return (
    <div className="relative min-h-[340px] overflow-hidden rounded-xl border border-border bg-surface-2">
      {status === "loading" ? (
        <div className="absolute inset-0 z-10 flex items-center justify-center gap-2 bg-surface-2/90 text-xs text-muted-foreground">
          <LoaderCircle className="size-4 animate-spin" /> Initializing 3D Garage showroom…
        </div>
      ) : null}
      {status === "error" ? (
        <div className="p-4 text-xs text-muted-foreground">
          <strong className="text-foreground">3D vehicle showroom unavailable</strong>
          <p className="mt-1">{error}</p>
        </div>
      ) : null}
      <div ref={hostRef} className="h-[340px] w-full" />
    </div>
  );
}
