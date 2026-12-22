import { describe, expect, it } from "vitest";
import { looksLikeScriptShell, snapshotKind } from "./script-shell";

describe("looksLikeScriptShell", () => {
  it("recognises an empty app root and a boot screen", () => {
    expect(looksLikeScriptShell('<html><body><div id="root"></div></body></html>')).toBe(true);
    expect(
      looksLikeScriptShell(
        '<body><div class="boot"><img src="logo.svg" alt=""><div class="spin"></div></div>' +
          "<noscript>You need to enable JavaScript to run this app.</noscript></body>",
      ),
    ).toBe(true);
    expect(looksLikeScriptShell("<body><div>Loading…</div></body>")).toBe(true);
  });

  it("leaves real pages alone", () => {
    expect(
      looksLikeScriptShell('<body><form><input name="u"><button>Sign in</button></form></body>'),
    ).toBe(false);
    expect(looksLikeScriptShell("<body><h1>Dashboard</h1></body>")).toBe(false);
    expect(
      looksLikeScriptShell(`<body><div>${"Some longer text on the page. ".repeat(5)}</div></body>`),
    ).toBe(false);
    const many = "<div><span>x</span></div>".repeat(15);
    expect(looksLikeScriptShell(`<body>${many}</body>`)).toBe(false);
  });
});

describe("snapshotKind", () => {
  it("recognises an app frame whose content only comes after JavaScript", () => {
    const frame =
      '<body><header><a href="/">AI report</a></header><nav><ul>' +
      '<li><a href="/a">Reports</a></li><li><a href="/b">Settings</a></li></ul></nav>' +
      '<main id="app"><div class="spinner"></div></main></body>';
    expect(snapshotKind(frame)).toBe("shell");
  });

  it("recognises a sign-in page", () => {
    expect(
      snapshotKind(
        '<body><form><input name="user"><input type="password" name="pw">' +
          "<button>Sign in</button></form></body>",
      ),
    ).toBe("login");
  });

  it("leaves a filled page alone", () => {
    expect(
      snapshotKind(
        '<body><nav><a href="/">Home</a></nav><main><h1>Movies</h1>' +
          "<p>Twelve new films were added this week to the library.</p></main></body>",
      ),
    ).toBeNull();
  });
});
