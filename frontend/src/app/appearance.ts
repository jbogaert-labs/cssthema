import { useEffect, useLayoutEffect, useRef, useState } from "react";
import { useMeta } from "@/api/queries/security";
import { appearanceVariables, parseRgb, type Rgb } from "@/lib/appearance";

/** De achtergrond van de huidige modus, zoals de browser hem uitrekent. */
function currentBackground(): Rgb | null {
  const probe = document.createElement("span");
  probe.style.cssText = "position:absolute;visibility:hidden;color:var(--ct-bg)";
  document.body.append(probe);
  const color = getComputedStyle(probe).color;
  probe.remove();
  return parseRgb(color);
}

/** Telt op bij elke andere modus: ander ct-thema op <html>, of het toestel wisselt licht/donker. */
function useModeChanges(): number {
  const [tick, setTick] = useState(0);
  useEffect(() => {
    const bump = () => setTick((value) => value + 1);
    const observer = new MutationObserver(bump);
    observer.observe(document.documentElement, {
      attributes: true,
      attributeFilter: ["data-ct-thema"],
    });
    const media = window.matchMedia?.("(prefers-color-scheme: dark)");
    media?.addEventListener?.("change", bump);
    return () => {
      observer.disconnect();
      media?.removeEventListener?.("change", bump);
    };
  }, []);
  return tick;
}

/**
 * Past het uiterlijk van Beheer toe op <html> (ook op het aanmeldscherm). Zonder keuze, of met de
 * plugin uit, staat er niets en ziet LookForge eruit zoals altijd.
 */
export function useAppearance(): void {
  const meta = useMeta();
  const appearance = meta.data?.appearance ?? null;
  const mode = useModeChanges();
  const applied = useRef<string[]>([]);

  useLayoutEffect(() => {
    const root = document.documentElement;
    for (const name of applied.current) root.style.removeProperty(name);
    const vars = appearanceVariables(appearance, appearance?.accent ? currentBackground() : null);
    for (const [name, value] of Object.entries(vars)) root.style.setProperty(name, value);
    applied.current = Object.keys(vars);
    root.toggleAttribute("data-lf-accent", "--ct-accent" in vars);
    root.toggleAttribute("data-lf-bg", "--lf-bg-image" in vars);
  }, [appearance, mode]);
}

/** Het logo uit Beheer, of niets. */
export function useLogoUrl(): string | null {
  return useMeta().data?.appearance?.logo_url ?? null;
}
