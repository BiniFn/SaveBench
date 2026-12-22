import * as React from "react";
import { cva, type VariantProps } from "class-variance-authority";
import { cn } from "@/lib/utils";

const badgeVariants = cva("inline-flex items-center rounded-full border px-2.5 py-0.5 text-[11px] font-medium tracking-wide", {
  variants: {
    variant: {
      default: "border-transparent bg-accent text-accent-foreground",
      outline: "border-border bg-transparent text-muted-foreground",
      good: "border-good/25 bg-good/10 text-good",
      warn: "border-warn/25 bg-warn/10 text-warn",
      bad: "border-danger/25 bg-danger/10 text-danger",
    },
  },
  defaultVariants: { variant: "outline" },
});
export interface BadgeProps extends React.HTMLAttributes<HTMLSpanElement>, VariantProps<typeof badgeVariants> {}
export function Badge({ className, variant, ...props }: BadgeProps) {
  return <span className={cn(badgeVariants({ variant }), className)} {...props} />;
}
