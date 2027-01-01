import * as Radix from "@radix-ui/react-popover";
import { forwardRef, type ComponentPropsWithoutRef, type ElementRef } from "react";
import { twMerge } from "tailwind-merge";

export const Popover = Radix.Root;
export const PopoverTrigger = Radix.Trigger;
export const PopoverContent = forwardRef<
  ElementRef<typeof Radix.Content>, ComponentPropsWithoutRef<typeof Radix.Content>
>(function PopoverContent({className, align = "center", sideOffset = 4, ...props}, ref) {
  return <Radix.Portal><Radix.Content ref={ref} sideOffset={sideOffset}
    align={align}
    className={twMerge("agent-trace-viewer z-50 w-72 rounded-md border bg-popover p-4 text-popover-foreground shadow-md outline-none data-[state=open]:animate-in data-[state=closed]:animate-out data-[state=open]:fade-in-0 data-[state=closed]:fade-out-0 data-[state=open]:zoom-in-95 data-[state=closed]:zoom-out-95", className)}
    {...props} /></Radix.Portal>;
});
