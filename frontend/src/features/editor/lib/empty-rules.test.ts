import { describe, expect, it } from "vitest";
import { removeEmptyRules } from "./empty-rules";

describe("removeEmptyRules (R13-2)", () => {
  it("haalt lege regels en daardoor lege at-rules weg", () => {
    const css = [
      "a { color: red; }",
      ".leeg { }",
      "@media print {",
      "  .x { /* later */ }",
      "}",
      "b { color: blue; }",
      "",
    ].join("\n");
    expect(removeEmptyRules(css)).toEqual({
      css: "a { color: red; }\nb { color: blue; }\n",
      removed: 3,
    });
  });

  it("laat volle regels en strings met accolades staan", () => {
    const css = 'a { content: "{ }"; }\n';
    expect(removeEmptyRules(css)).toEqual({ css, removed: 0 });
  });
});

describe("removeEmptyRules: comments and large stylesheets", () => {
  it("keeps a declaration that sits between two comments", () => {
    const css = ".x { /* a */ color: red; /* b */ }\n";
    expect(removeEmptyRules(css)).toEqual({ css, removed: 0 });
  });

  it("ignores braces inside comments and strings", () => {
    const css = '/* .a { } */\nb { content: "}"; }\nc[title="{ }"] { color: red; }\n';
    expect(removeEmptyRules(css)).toEqual({ css, removed: 0 });
  });

  it("removes a rule whose block holds only comments", () => {
    expect(removeEmptyRules("a { /* x */ /* y */ }\nb { color: red; }\n")).toEqual({
      css: "\nb { color: red; }\n",
      removed: 1,
    });
  });

  it("handles a stylesheet of several hundred kB quickly", () => {
    const rule = ".rule-with-a-fairly-long-selector .child > span:hover { color: red; }\n";
    const css = rule.repeat(6000) + ".leeg { }\n" + " ".repeat(200_000) + "a";
    const start = performance.now();
    const result = removeEmptyRules(css);
    expect(performance.now() - start).toBeLessThan(2000);
    expect(result.removed).toBe(1);
  });
});
