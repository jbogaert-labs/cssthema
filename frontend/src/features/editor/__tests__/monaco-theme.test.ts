import { act, renderHook } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { contrastRatio } from "@/features/palettes/lib/contrast";
import { setCtTheme } from "@/lib/ct-thema";
import { MONACO_LIGHT_THEME_NAME, MONACO_THEME_NAME, monacoLightTheme } from "../monaco/theme";
import { useMonacoThemeName } from "../monaco/use-theme-name";

const channels = (hex: string) => [1, 3, 5].map((at) => Number.parseInt(hex.slice(at, at + 2), 16));

function rgb(hex: string): [number, number, number] {
  const [r, g, b] = channels(hex.startsWith("#") ? hex : `#${hex}`);
  return [r!, g!, b!];
}

describe("editor theme", () => {
  afterEach(() => {
    vi.unstubAllGlobals();
    setCtTheme(null);
  });

  it("follows the theme of the dashboard, also while the editor is open", () => {
    const { result } = renderHook(() => useMonacoThemeName());
    expect(result.current).toBe(MONACO_THEME_NAME);
    act(() => setCtTheme("licht"));
    expect(result.current).toBe(MONACO_LIGHT_THEME_NAME);
    act(() => setCtTheme("terminal"));
    expect(result.current).toBe(MONACO_THEME_NAME);
  });

  it.each([
    [true, MONACO_LIGHT_THEME_NAME],
    [false, MONACO_THEME_NAME],
  ])("Automatic follows the system (light: %s)", (matches, name) => {
    vi.stubGlobal("matchMedia", () => ({ matches }));
    const { result } = renderHook(() => useMonacoThemeName());
    act(() => setCtTheme("auto"));
    expect(result.current).toBe(name);
  });

  it("is readable in light: every text color has at least 4.5:1", () => {
    const background = rgb(monacoLightTheme.colors["editor.background"]!);
    for (const { token, foreground } of monacoLightTheme.rules) {
      expect(contrastRatio(rgb(foreground!), background), token).toBeGreaterThanOrEqual(4.5);
    }
    const line = rgb(monacoLightTheme.colors["editorLineNumber.foreground"]!);
    expect(contrastRatio(line, background)).toBeGreaterThanOrEqual(4.5);
  });
});
