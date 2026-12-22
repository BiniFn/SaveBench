import { cn } from "@/lib/utils";

export function Progress({
  value,
  max = 100,
  tone = "default",
  label,
  className,
}: {
  value: number;
  max?: number;
  tone?: "default" | "good" | "warn" | "bad";
  label?: string;
  className?: string;
}) {
  const safeMax = max > 0 ? max : 100;
  const pct = Math.min(100, Math.max(0, (value / safeMax) * 100));
  return (
    <div
      role="progressbar"
      aria-label={label}
      aria-valuenow={Math.round(pct)}
      aria-valuemin={0}
      aria-valuemax={100}
      className={cn("h-2 w-full overflow-hidden rounded-full bg-surface-3", className)}
    >
      <div
        className={cn(
          "h-full rounded-full transition-[width] duration-200",
          tone === "good" && "bg-good",
          tone === "warn" && "bg-warn",
          tone === "bad" && "bg-danger",
          tone === "default" && "bg-foreground/85",
        )}
        style={{ width: `${pct}%` }}
      />
    </div>
  );
}
