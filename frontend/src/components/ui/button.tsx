import * as React from "react";
import { Slot } from "@radix-ui/react-slot";
import { cva, type VariantProps } from "class-variance-authority";
import { cn } from "@/lib/utils";

const buttonVariants = cva(
  "inline-flex items-center justify-center gap-2 whitespace-nowrap rounded-lg text-sm font-semibold transition-all duration-150 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-emerald-500/50 focus-visible:ring-offset-2 disabled:pointer-events-none disabled:opacity-50 cursor-pointer",
  {
    variants: {
      variant: {
        default:
          "bg-[var(--gr-forest-800)] text-white shadow-xs hover:bg-[var(--gr-forest-700)] active:bg-[var(--gr-forest-900)]",
        emerald:
          "bg-[var(--gr-emerald-600)] text-white shadow-xs hover:bg-[var(--gr-emerald-500)]",
        navy:
          "bg-[var(--gr-navy-900)] text-white shadow-xs hover:bg-[var(--gr-navy-800)]",
        outline:
          "border border-[var(--gr-border-strong)] bg-white text-[var(--gr-text-primary)] shadow-xs hover:bg-[var(--gr-surface-muted)]",
        ghost:
          "text-[var(--gr-text-secondary)] hover:bg-[var(--gr-surface-muted)] hover:text-[var(--gr-text-primary)]",
        danger:
          "bg-[var(--gr-danger-fg)] text-white shadow-xs hover:bg-red-800",
      },
      size: {
        sm: "h-8 px-3 text-xs",
        md: "h-9.5 px-4 text-sm",
        lg: "h-11 px-5 text-sm",
        icon: "h-9 w-9 p-0",
      },
    },
    defaultVariants: {
      variant: "default",
      size: "md",
    },
  },
);

export interface ButtonProps
  extends React.ButtonHTMLAttributes<HTMLButtonElement>,
    VariantProps<typeof buttonVariants> {
  asChild?: boolean;
}

const Button = React.forwardRef<HTMLButtonElement, ButtonProps>(
  ({ className, variant, size, asChild = false, ...props }, ref) => {
    const Comp = asChild ? Slot : "button";
    return (
      <Comp
        ref={ref}
        className={cn(buttonVariants({ variant, size, className }))}
        {...props}
      />
    );
  },
);
Button.displayName = "Button";

export { Button, buttonVariants };
