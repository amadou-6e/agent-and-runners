import * as Radix from "@radix-ui/react-dialog";
import { X } from "lucide-react";
import type { ComponentProps } from "react";
import { twMerge } from "tailwind-merge";

export const Dialog = Radix.Root;
export const DialogTrigger = Radix.Trigger;
export function DialogTitle({ className, ...props }: ComponentProps<typeof Radix.Title>) {
  return <Radix.Title className={twMerge("text-lg font-semibold leading-none tracking-tight", className)} {...props} />;
}
export function DialogDescription({ className, ...props }: ComponentProps<typeof Radix.Description>) {
  return <Radix.Description className={twMerge("text-sm text-muted-foreground", className)} {...props} />;
}
export function DialogContent({ className, children, ...props }: ComponentProps<typeof Radix.Content>) {
  return (
    <Radix.Portal>
      <Radix.Overlay className="fixed inset-0 z-40 bg-black/50 backdrop-blur-sm data-[state=open]:animate-in data-[state=open]:fade-in-0" />
      <Radix.Content className={twMerge("fixed left-1/2 top-1/2 z-50 flex w-[calc(100%-2rem)] max-w-lg -translate-x-1/2 -translate-y-1/2 flex-col gap-4 rounded-xl border bg-background p-6 shadow-lg", className)} {...props}>
        {children}
        <Radix.Close aria-label="Close" className="absolute right-2 top-2 flex size-8 items-center justify-center rounded-sm text-muted-foreground hover:bg-accent hover:text-foreground">
          <X size={18} aria-hidden="true" />
        </Radix.Close>
      </Radix.Content>
    </Radix.Portal>
  );
}
export function DialogHeader({ className, ...props }: ComponentProps<"div">) {
  return <div className={twMerge("flex flex-col space-y-1 text-left", className)} {...props} />;
}
export function DialogFooter({ className, ...props }: ComponentProps<"div">) {
  return <div className={twMerge("flex justify-end gap-2", className)} {...props} />;
}
