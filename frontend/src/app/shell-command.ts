import { useEffect } from "react";
import { useUiStore } from "./ui-store";

function decode(segment: string): string {
  try {
    return decodeURIComponent(segment);
  } catch {
    return segment;
  }
}

/**
 * Commando in de terminalbalk voor een route: `/` → `lookforge dashboard`, `/themes` →
 * `lookforge themes`, `/editor/<id>` → `lookforge edit <id>`, `/editor/<id>/versions` →
 * `lookforge versions <id>`, anders `lookforge <segmenten…>`.
 */
export function routeCommand(pathname: string): string {
  const segments = pathname.split("/").filter(Boolean).map(decode);
  const [first, second, third] = segments;
  if (!first) return "lookforge dashboard";
  if (first === "editor" && second) {
    return third === "versions" ? `lookforge versions ${second}` : `lookforge edit ${second}`;
  }
  return `lookforge ${segments.join(" ")}`;
}

/**
 * Laat een pagina het commando in de terminalbalk overschrijven zolang ze gemount is,
 * bv. `useShellCommand(theme && \`lookforge edit ${theme.slug}\`)` zodra de slug bekend is.
 */
export function useShellCommand(command: string | null | undefined | false): void {
  const setCommandOverride = useUiStore((state) => state.setCommandOverride);
  useEffect(() => {
    if (!command) return;
    setCommandOverride(command);
    return () => setCommandOverride(null);
  }, [command, setCommandOverride]);
}
