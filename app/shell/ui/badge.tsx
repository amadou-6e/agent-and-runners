import type { ComponentProps } from "react";

export function Badge({ className = "", variant, ...props }: ComponentProps<"span"> & { variant?: string }) {
  return <span className={`inline-flex rounded-full border px-2 py-0.5 text-xs ${className}`} {...props} />;
}
