import { forwardRef, type ButtonHTMLAttributes } from "react";

type Props = ButtonHTMLAttributes<HTMLButtonElement> & {
  variant?: string; size?: string; ignoreTitleCase?: boolean;
};

export const Button = forwardRef<HTMLButtonElement, Props>(function Button(
  { className = "", variant = "default", size, ignoreTitleCase, type = "button", ...props }, ref,
) {
  const tone = variant === "outline" ? "border bg-background"
    : variant === "ghost" ? "hover:bg-muted"
    : variant === "destructive" ? "bg-destructive text-destructive-foreground"
    : "bg-primary text-primary-foreground";
  const spacing = size === "icon" ? "h-8 w-8" : "min-h-8 px-3 py-1.5";
  return <button ref={ref} type={type} className={`inline-flex items-center justify-center gap-2 rounded-md text-sm font-medium disabled:opacity-50 ${tone} ${spacing} ${className}`} {...props} />;
});
