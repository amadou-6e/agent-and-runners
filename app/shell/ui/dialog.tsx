import * as Radix from "@radix-ui/react-dialog";
import type { ComponentProps } from "react";

export const Dialog = Radix.Root;
export const DialogTrigger = Radix.Trigger;
export const DialogTitle = Radix.Title;
export const DialogDescription = Radix.Description;
export function DialogContent({ className = "", ...props }: ComponentProps<typeof Radix.Content>) {
  return <Radix.Portal>
    <Radix.Overlay className="fixed inset-0 z-50 bg-black/50" />
    <Radix.Content className={`fixed left-1/2 top-1/2 z-50 w-[min(90%,32rem)] -translate-x-1/2 -translate-y-1/2 rounded-lg border bg-background p-5 shadow-lg ${className}`} {...props} />
  </Radix.Portal>;
}
export function DialogHeader(props: ComponentProps<"div">) { return <div className="mb-4 space-y-2" {...props} />; }
export function DialogFooter(props: ComponentProps<"div">) { return <div className="flex justify-end gap-2" {...props} />; }
