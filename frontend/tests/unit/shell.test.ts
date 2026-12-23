import { describe, expect, it } from "vitest";
import { isNavItemActive, isWideRoute, mainNav } from "@/app/nav";
import { routeCommand } from "@/app/shell-command";

describe("routeCommand()", () => {
  it.each([
    ["/", "lookforge dashboard"],
    ["", "lookforge dashboard"],
    ["/themes", "lookforge themes"],
    ["/themes/", "lookforge themes"],
    ["/palettes", "lookforge palettes"],
    ["/import", "lookforge import"],
    ["/editor/proxmox", "lookforge edit proxmox"],
    ["/editor/proxmox/versions", "lookforge versions proxmox"],
    ["/services/proxmox", "lookforge services proxmox"],
    ["/editor/caf%C3%A9", "lookforge edit café"],
    ["/editor/%E0%A4%A", "lookforge edit %E0%A4%A"],
  ])("%s → %s", (path, command) => {
    expect(routeCommand(path)).toBe(command);
  });
});

describe("navigatie", () => {
  const item = (to: string) => mainNav.find((n) => n.to === to)!;

  it("bevat precies dashboard, thema's, paletten, hosts, themaset, services, import, beheer en (admin) gebruikers", () => {
    expect(mainNav.map((n) => n.to)).toEqual([
      "/",
      "/themes",
      "/palettes",
      "/hosts",
      "/themaset",
      "/services",
      "/import",
      "/settings",
      "/users",
    ]);
    expect(mainNav.map((n) => n.emoji)).toEqual([
      "📊",
      "🎨",
      "🖌️",
      "🌐",
      "🌗",
      "📸",
      "📥",
      "🔐",
      "👥",
    ]);
    expect(mainNav.filter((n) => n.adminOnly).map((n) => n.to)).toEqual(["/users"]);
  });

  it("markeert dashboard alleen exact op /", () => {
    expect(isNavItemActive(item("/"), "/")).toBe(true);
    expect(isNavItemActive(item("/"), "/themes")).toBe(false);
  });

  it("markeert thema's op /themes, eronder en in de editor", () => {
    expect(isNavItemActive(item("/themes"), "/themes")).toBe(true);
    expect(isNavItemActive(item("/themes"), "/themes/x")).toBe(true);
    expect(isNavItemActive(item("/themes"), "/editor/abc/versions")).toBe(true);
    expect(isNavItemActive(item("/themes"), "/themesx")).toBe(false);
    expect(isNavItemActive(item("/palettes"), "/editor/abc")).toBe(false);
  });

  it("maakt alleen de editor breed", () => {
    expect(isWideRoute("/editor/abc")).toBe(true);
    expect(isWideRoute("/editor")).toBe(false);
    expect(isWideRoute("/themes")).toBe(false);
  });
});
