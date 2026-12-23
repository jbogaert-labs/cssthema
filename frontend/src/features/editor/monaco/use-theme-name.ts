import { useSyncExternalStore } from "react";
import { isLightCtTheme } from "@/lib/ct-thema";
import { CT_THEME_EVENT } from "@/lib/particles";
import { MONACO_LIGHT_THEME_NAME, MONACO_THEME_NAME } from "./theme";

function subscribe(listener: () => void): () => void {
  window.addEventListener(CT_THEME_EVENT, listener);
  return () => window.removeEventListener(CT_THEME_EVENT, listener);
}

/** Het Monaco-thema dat bij het dashboard past: licht als het dashboard licht is. */
export function useMonacoThemeName(): string {
  return useSyncExternalStore(subscribe, () =>
    isLightCtTheme() ? MONACO_LIGHT_THEME_NAME : MONACO_THEME_NAME,
  );
}
