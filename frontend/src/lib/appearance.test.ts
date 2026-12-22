import { describe, expect, it } from "vitest";
import {
  appearanceVariables,
  contrast,
  parseHex,
  parseRgb,
  readableOn,
  textOn,
  toHex,
} from "./appearance";

const BLACK = { r: 0, g: 0, b: 0 };
const WHITE = { r: 255, g: 255, b: 255 };

describe("appearance", () => {
  it("kiest zwart of wit op een knop volgens de luminantie (0,179)", () => {
    expect(textOn(parseHex("#ffcc00")!)).toBe("#000000");
    expect(textOn(parseHex("#1d4ed8")!)).toBe("#ffffff");
    // Net onder en net boven de drempel.
    expect(textOn(parseHex("#757575")!)).toBe("#ffffff");
    expect(textOn(parseHex("#777777")!)).toBe("#000000");
  });

  it("houdt links en randen op minstens 4,5:1 in elke modus", () => {
    for (const accent of ["#1d4ed8", "#ffcc00", "#3b82f6", "#7a7a7a", "#ff0000", "#000000"]) {
      const color = parseHex(accent)!;
      for (const background of [BLACK, WHITE, parseHex("#101010")!, parseHex("#f5f5f5")!]) {
        expect(contrast(readableOn(color, background), background)).toBeGreaterThanOrEqual(4.5);
      }
    }
    // Een accent dat het al haalt, blijft zoals het is.
    expect(toHex(readableOn(parseHex("#ffcc00")!, BLACK))).toBe("#ffcc00");
    // Op zwart wordt een donkerblauw lichter, op wit een geel donkerder.
    expect(toHex(readableOn(parseHex("#1d4ed8")!, BLACK))).not.toBe("#1d4ed8");
    expect(contrast(readableOn(parseHex("#ffcc00")!, WHITE), WHITE)).toBeGreaterThanOrEqual(4.5);
  });

  it("leest kleuren van getComputedStyle", () => {
    expect(parseRgb("rgb(16, 16, 16)")).toEqual({ r: 16, g: 16, b: 16 });
    expect(parseRgb("rgba(0, 0, 0, 0)")).toBeNull();
    expect(parseRgb("#ffffff")).toEqual(WHITE);
  });

  it("zet niets zonder keuze, en alles met een accent en achtergrond", () => {
    expect(appearanceVariables(null, BLACK)).toEqual({});
    expect(
      appearanceVariables({ accent: null, background_url: null, logo_url: null }, BLACK),
    ).toEqual({});
    const vars = appearanceVariables(
      { accent: "#1D4ED8", background_url: "/api/v1/appearance/achtergrond?v=1", logo_url: null },
      BLACK,
    );
    expect(vars["--ct-accent"]).toBe("#1d4ed8");
    expect(vars["--ct-accent-fg"]).toBe("#ffffff");
    expect(vars["--lf-selection"]).toBe("color-mix(in srgb, #1d4ed8 22%, var(--ct-bg))");
    expect(vars["--lf-bg-image"]).toBe('url("/api/v1/appearance/achtergrond?v=1")');
    expect(contrast(parseHex(vars["--lf-accent-text"]!)!, BLACK)).toBeGreaterThanOrEqual(4.5);
  });
});
