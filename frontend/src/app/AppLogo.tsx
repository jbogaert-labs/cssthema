import { cn } from "@/lib/utils";
import { useLogoUrl } from "./appearance";

/** Het logo uit Beheer › Uiterlijk van LookForge, of niets als er geen is. */
export function AppLogo({ className }: { className?: string }) {
  const url = useLogoUrl();
  if (!url) return null;
  return (
    <img
      src={url}
      alt="LookForge"
      data-testid="app-logo"
      className={cn("block h-8 w-auto max-w-[160px] shrink-0 object-contain", className)}
    />
  );
}
