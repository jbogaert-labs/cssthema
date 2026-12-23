import { create } from "zustand";
import { DEFAULT_LOCALE, isLocale, type Locale, setLocale as applyLocale } from "@/lib/i18n";
import { readStorage, writeStorage } from "@/lib/storage";

/** localStorage-sleutels (met voorvoegsel `cssthema.`). */
export const BACKGROUND_STORAGE_KEY = "background";
/** De taal die iemand in deze browser koos (knop in de balk). */
export const LOCALE_STORAGE_KEY = "locale";
/** De laatst bekende standaardtaal van de installatie, zodat de eerste render al klopt. */
export const DEFAULT_LOCALE_STORAGE_KEY = "locale.standaard";

interface UiState {
  /** Bewegende achtergrond (deeltjesnetwerk) aan; bewaard per browser. */
  backgroundEnabled: boolean;
  setBackgroundEnabled: (enabled: boolean) => void;
  /**
   * Wisselt de taal van de UI en bewaart de keuze in deze browser. Het account bewaart ze via
   * `useSetOwnLanguage`. De huidige taal zelf staat in `@/lib/i18n` (`useI18n().locale`).
   */
  setLocale: (locale: Locale) => void;
  /** Commando in de terminalbalk dat een pagina zelf zet (bv. `lookforge edit proxmox`). */
  commandOverride: string | null;
  setCommandOverride: (command: string | null) => void;
}

/** De taal die deze browser zelf koos, of null. */
export function browserLocale(): Locale | null {
  const value = readStorage(LOCALE_STORAGE_KEY);
  return isLocale(value) ? value : null;
}

/**
 * De eerste taal uit de taalinstellingen van de browser (`navigator.languages`) die dit
 * dashboard kent: `nl-BE` telt als `nl`. Null als geen enkele past.
 */
export function navigatorLocale(
  languages: readonly string[] | undefined = typeof navigator === "undefined"
    ? undefined
    : navigator.languages?.length
      ? navigator.languages
      : [navigator.language],
): Locale | null {
  for (const tag of languages ?? []) {
    const primary = tag?.split("-")[0]?.toLowerCase();
    if (isLocale(primary)) return primary;
  }
  return null;
}

function startLocale(): Locale {
  const fallback = readStorage(DEFAULT_LOCALE_STORAGE_KEY);
  return browserLocale() ?? navigatorLocale() ?? (isLocale(fallback) ? fallback : DEFAULT_LOCALE);
}

applyLocale(startLocale());

/** Globale UI-toestand van de shell. Feature-specifieke stores staan in hun feature-map. */
export const useUiStore = create<UiState>((set) => ({
  backgroundEnabled: readStorage(BACKGROUND_STORAGE_KEY) !== "off",
  setBackgroundEnabled: (enabled) => {
    writeStorage(BACKGROUND_STORAGE_KEY, enabled ? "on" : "off");
    set({ backgroundEnabled: enabled });
  },
  setLocale: (locale) => {
    applyLocale(locale);
    writeStorage(LOCALE_STORAGE_KEY, locale);
  },
  commandOverride: null,
  setCommandOverride: (commandOverride) => set({ commandOverride }),
}));
