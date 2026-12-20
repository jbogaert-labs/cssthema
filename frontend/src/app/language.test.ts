import { describe, expect, it } from "vitest";
import { pickLocale } from "./language";
import { navigatorLocale } from "./ui-store";

describe("pickLocale", () => {
  it("account, dan browser, dan installatie; onbekende talen tellen niet", () => {
    expect(pickLocale("en", "nl", "nl")).toBe("en");
    expect(pickLocale(null, "nl", "en")).toBe("nl");
    expect(pickLocale(undefined, null, "en")).toBe("en");
    expect(pickLocale("xx", null, "nl")).toBe("nl");
    expect(pickLocale(null, null, "xx")).toBeNull();
  });
});

describe("browser language", () => {
  it("follows the browser language when nothing was chosen, before the installation default", () => {
    expect(pickLocale(null, null, "en", "nl")).toBe("nl");
    expect(pickLocale(null, "en", "en", "nl")).toBe("en");
    expect(pickLocale("en", null, "en", "nl")).toBe("en");
    expect(pickLocale(null, null, "nl", null)).toBe("nl");
  });

  it("takes the first supported language from navigator.languages", () => {
    expect(navigatorLocale(["nl-BE", "en-US"])).toBe("nl");
    expect(navigatorLocale(["fr-BE", "EN"])).toBe("en");
    expect(navigatorLocale(["fr", "de"])).toBeNull();
    expect(navigatorLocale([])).toBeNull();
  });
});
