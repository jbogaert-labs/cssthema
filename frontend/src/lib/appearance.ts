/**
 * Uiterlijk van LookForge (Beheer): een eigen accent, achtergrondfoto en logo voor het dashboard.
 *
 * - Knoppen krijgen het accent; de tekst erop is zwart of wit volgens de WCAG-luminantie
 *   (drempel 0,179: daarboven is zwart leesbaarder).
 * - Links, de focusrand en de rand van de kaart krijgen een versie van het accent met minstens
 *   4,5:1 contrast tegen de achtergrond van de huidige modus (donker, licht, hoog contrast ...):
 *   lichter op een donkere, donkerder op een lichte achtergrond.
 * - De selectie is 22% accent gemengd met de achtergrond.
 * - Met een achtergrondfoto: het paneel 90% dekkend met 12 px vervaging, de bovenbalk 82%.
 *
 * Zonder keuze zet dit niets op de pagina: LookForge ziet eruit zoals altijd.
 */

export interface Rgb {
  r: number;
  g: number;
  b: number;
}

export const BUTTON_TEXT_THRESHOLD = 0.179;
export const MIN_CONTRAST = 4.5;

export function parseHex(value: string): Rgb | null {
  const match = /^#([0-9a-f]{6})$/i.exec(value.trim());
  if (!match) return null;
  const n = Number.parseInt(match[1]!, 16);
  return { r: (n >> 16) & 255, g: (n >> 8) & 255, b: n & 255 };
}

/** `rgb(1, 2, 3)` of `rgba(…)` zoals `getComputedStyle` ze geeft; doorzichtig telt als niets. */
export function parseRgb(value: string): Rgb | null {
  const match = /^rgba?\(([^)]+)\)$/.exec(value.trim());
  if (!match) return parseHex(value);
  const parts = match[1]!
    .split(/[\s,/]+/)
    .filter(Boolean)
    .map(Number);
  if (parts.length < 3 || parts.slice(0, 3).some((n) => !Number.isFinite(n))) return null;
  if (parts[3] !== undefined && parts[3] < 0.5) return null;
  return { r: parts[0]!, g: parts[1]!, b: parts[2]! };
}

export function toHex({ r, g, b }: Rgb): string {
  const part = (n: number) =>
    Math.max(0, Math.min(255, Math.round(n)))
      .toString(16)
      .padStart(2, "0");
  return `#${part(r)}${part(g)}${part(b)}`;
}

/** Relatieve luminantie volgens WCAG 2.x. */
export function luminance({ r, g, b }: Rgb): number {
  const channel = (value: number) => {
    const c = value / 255;
    return c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4;
  };
  return 0.2126 * channel(r) + 0.7152 * channel(g) + 0.0722 * channel(b);
}

export function contrast(a: Rgb, b: Rgb): number {
  const [hi, lo] = [luminance(a), luminance(b)].sort((x, y) => y - x) as [number, number];
  return (hi + 0.05) / (lo + 0.05);
}

/** Zwart of wit op een knop met deze kleur. */
export function textOn(accent: Rgb): string {
  return luminance(accent) > BUTTON_TEXT_THRESHOLD ? "#000000" : "#ffffff";
}

function mix(a: Rgb, b: Rgb, t: number): Rgb {
  return { r: a.r + (b.r - a.r) * t, g: a.g + (b.g - a.g) * t, b: a.b + (b.b - a.b) * t };
}

/**
 * Het accent met minstens `min` contrast tegen `background`: zo weinig mogelijk naar wit (op een
 * donkere achtergrond) of zwart (op een lichte) geschoven. Haalt het accent het al, dan blijft het.
 */
export function readableOn(accent: Rgb, background: Rgb, min = MIN_CONTRAST): Rgb {
  if (contrast(accent, background) >= min) return accent;
  const target = luminance(background) > BUTTON_TEXT_THRESHOLD ? { r: 0, g: 0, b: 0 } : WHITE;
  let low = 0;
  let high = 1;
  for (let i = 0; i < 20; i++) {
    const t = (low + high) / 2;
    if (contrast(mix(accent, target, t), background) >= min) high = t;
    else low = t;
  }
  // Afgerond op hele kanalen kan het net onder de grens zakken: dan een stapje verder.
  const round = (c: Rgb): Rgb => ({ r: Math.round(c.r), g: Math.round(c.g), b: Math.round(c.b) });
  let t = high;
  let result = round(mix(accent, target, t));
  while (contrast(result, background) < min && t < 1) {
    t = Math.min(1, t + 0.005);
    result = round(mix(accent, target, t));
  }
  return result;
}

const WHITE: Rgb = { r: 255, g: 255, b: 255 };

export interface AppearanceSettings {
  accent?: string | null;
  background_url?: string | null;
  logo_url?: string | null;
}

/** Wat op `<html>` komt: CSS-variabelen en attributen. Leeg zonder keuze. */
export function appearanceVariables(
  settings: AppearanceSettings | null | undefined,
  background: Rgb | null,
): Record<string, string> {
  const vars: Record<string, string> = {};
  const accent = settings?.accent ? parseHex(settings.accent) : null;
  if (accent) {
    const hex = toHex(accent);
    const readable = toHex(readableOn(accent, background ?? { r: 0, g: 0, b: 0 }));
    vars["--ct-accent"] = hex;
    vars["--ct-accent-fg"] = textOn(accent);
    vars["--ui-btn"] = hex;
    vars["--ui-btn-text"] = textOn(accent);
    vars["--ui-btn-h"] = `color-mix(in oklab, ${hex} 82%, var(--ct-fg))`;
    vars["--lf-accent-text"] = readable;
    vars["--lf-selection"] = `color-mix(in srgb, ${hex} 22%, var(--ct-bg))`;
  }
  if (settings?.background_url) vars["--lf-bg-image"] = `url("${settings.background_url}")`;
  return vars;
}
