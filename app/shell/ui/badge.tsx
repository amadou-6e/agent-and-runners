import type { ComponentProps } from "react";

export function Badge({ className = "", variant, size, ...props }: ComponentProps<"span"> & { variant?: string; size?: "tag" }) {
  const tone = variant === "successStatic" ? "bg-accent-emerald text-accent-emerald-foreground"
    : variant === "errorStatic" ? "bg-error-background text-error-foreground" : "bg-muted text-muted-foreground";
  return <span className={`inline-flex rounded-full border px-2 py-0.5 text-xs ${tone} ${className}`} {...props} />;
}
