import { forwardRef, type ButtonHTMLAttributes } from "react";
import { Slot } from "@radix-ui/react-slot";
import { twMerge } from "tailwind-merge";

type Props = ButtonHTMLAttributes<HTMLButtonElement> & {
  variant?: "default" | "outline" | "ghost" | "destructive";
  size?: "default" | "icon" | "sm";
  ignoreTitleCase?: boolean;
  asChild?: boolean;
};

const variants = {
  default: "bg-primary text-primary-foreground hover:bg-primary-hover",
  outline: "border border-control hover:bg-muted hover:text-accent-foreground",
  ghost: "text-foreground hover:bg-accent hover:text-accent-foreground",
  destructive: "bg-destructive text-destructive-foreground hover:bg-destructive/90",
};

export const Button = forwardRef<HTMLButtonElement, Props>(function Button(
  { className, variant = "default", size, asChild, ignoreTitleCase, children, type = "button", ...props }, ref,
) {
  const Component = asChild ? Slot : "button";
  const label = typeof children === "string" && !ignoreTitleCase
    ? children.split(" ").map(word => word.charAt(0).toUpperCase() + word.slice(1).toLowerCase()).join(" ")
    : children;
  return (
    <Component
      ref={ref}
      type={asChild ? undefined : type}
      className={twMerge(
        "inline-flex items-center justify-center gap-2 whitespace-nowrap rounded-md text-sm font-medium ring-offset-background transition-all focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-ring focus-visible:ring-offset-2 disabled:pointer-events-none disabled:opacity-70 [&_svg]:pointer-events-none [&_svg]:size-4 [&_svg]:shrink-0",
        variants[variant],
        size === "icon" ? "p-1" : size === "sm" ? "h-8 px-3 py-1" : "h-10 px-4 py-2",
        className,
      )}
      {...props}
    >
      {label}
    </Component>
  );
});
