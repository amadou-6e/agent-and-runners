import * as Radix from "@radix-ui/react-popover";
import { forwardRef, type ComponentPropsWithoutRef, type ElementRef } from "react";

export const Popover = Radix.Root;
export const PopoverTrigger = Radix.Trigger;
export const PopoverContent = forwardRef<
  ElementRef<typeof Radix.Content>, ComponentPropsWithoutRef<typeof Radix.Content>
>(function PopoverContent({className = "", sideOffset = 5, ...props}, ref) {
  return <Radix.Portal><Radix.Content ref={ref} sideOffset={sideOffset}
    className={`z-50 rounded-md border bg-popover text-popover-foreground shadow-md ${className}`}
    {...props} /></Radix.Portal>;
});
