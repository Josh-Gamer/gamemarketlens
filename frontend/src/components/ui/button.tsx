// Adapted from shadcn/ui Base UI button (MIT); GameMarketLens variants and sizing.
import { Button as ButtonPrimitive } from "@base-ui/react/button";
import { cva, type VariantProps } from "class-variance-authority";
import { cn } from "./utils";

export const buttonVariants = cva("gml-button inline-flex items-center justify-center gap-2", {
  variants: {
    variant: {
      default: "gml-button-primary", contained: "gml-button-primary",
      outline: "gml-button-outline", outlined: "gml-button-outline",
      secondary: "gml-button-secondary", ghost: "gml-button-ghost",
      text: "gml-button-ghost", destructive: "gml-button-destructive",
      link: "gml-button-link"
    },
    size: { default: "gml-button-normal", small: "gml-button-small", sm: "gml-button-small", lg: "gml-button-large", icon: "gml-button-icon" }
  },
  defaultVariants: { variant: "outline", size: "default" }
});
type Props = Omit<ButtonPrimitive.Props, "className"> & VariantProps<typeof buttonVariants> & {
  className?: string; color?: "primary" | "secondary" | "error" | "inherit";
};
export function Button({ className, variant, size, color, ...props }: Props) {
  return <ButtonPrimitive data-slot="button" className={cn(buttonVariants({
    variant: color === "error" ? "destructive" : variant, size
  }), className)} {...props} />;
}
export default Button;
