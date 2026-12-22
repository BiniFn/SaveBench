import * as React from "react";
import { cn } from "@/lib/utils";

const TabsContext = React.createContext<{
  value: string;
  setValue: (next: string) => void;
} | null>(null);

export function Tabs({
  value: controlledValue,
  defaultValue = "",
  onValueChange,
  className,
  ...props
}: React.HTMLAttributes<HTMLDivElement> & {
  value?: string;
  defaultValue?: string;
  onValueChange?: (next: string) => void;
}) {
  const [internal, setInternal] = React.useState(defaultValue);
  const value = controlledValue !== undefined ? controlledValue : internal;
  const setValue = React.useCallback(
    (next: string) => {
      if (controlledValue === undefined) setInternal(next);
      onValueChange?.(next);
    },
    [controlledValue, onValueChange],
  );

  return (
    <TabsContext.Provider value={{ value, setValue }}>
      <div className={cn("flex flex-col", className)} {...props} />
    </TabsContext.Provider>
  );
}

export function TabsList({ className, ...props }: React.HTMLAttributes<HTMLDivElement>) {
  return (
    <div
      role="tablist"
      className={cn(
        "inline-flex min-h-9 flex-wrap items-center gap-1 rounded-md bg-surface-2 p-1 text-muted-foreground",
        className,
      )}
      {...props}
    />
  );
}

export function TabsTrigger({
  value,
  active,
  className,
  onClick,
  ...props
}: React.ButtonHTMLAttributes<HTMLButtonElement> & { value?: string; active?: boolean }) {
  const ctx = React.useContext(TabsContext);
  const isSelected = active !== undefined ? active : value !== undefined && ctx?.value === value;
  return (
    <button
      type="button"
      role="tab"
      aria-selected={isSelected}
      onClick={(event) => {
        if (value !== undefined && ctx) ctx.setValue(value);
        onClick?.(event);
      }}
      className={cn(
        "inline-flex items-center justify-center rounded px-3 py-1 text-xs font-medium transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring",
        isSelected ? "bg-surface-3 text-foreground shadow-sm" : "hover:text-foreground",
        className,
      )}
      {...props}
    />
  );
}

export function TabsContent({
  value,
  className,
  ...props
}: React.HTMLAttributes<HTMLDivElement> & { value: string }) {
  const ctx = React.useContext(TabsContext);
  if (ctx && ctx.value !== value) return null;
  return <div role="tabpanel" className={cn("outline-none", className)} {...props} />;
}
