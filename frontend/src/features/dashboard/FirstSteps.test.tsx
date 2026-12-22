import { screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { json } from "@/api/testing/fetch-mock";
import { makeDashboard, makeHost } from "@/api/testing/fixtures";
import { isLocalBaseUrl } from "@/features/hosts/lib/base-url";
import { createServer, renderPage } from "@/features/themes/testing";
import { DashboardPage } from "./DashboardPage";

function meta(publicBaseUrl: string) {
  return json({
    name: "cssthema",
    version: "test",
    environment: "test",
    public_base_url: publicBaseUrl,
    css_max_bytes: 1024 * 1024,
    ai_enabled: false,
  });
}

describe("isLocalBaseUrl", () => {
  it("herkent localhost en loopback, niet een echt domein", () => {
    expect(isLocalBaseUrl("http://localhost:8080")).toBe(true);
    expect(isLocalBaseUrl("http://127.0.0.1:8080")).toBe(true);
    expect(isLocalBaseUrl("http://[::1]:8080")).toBe(true);
    expect(isLocalBaseUrl("https://css.example.com")).toBe(false);
    expect(isLocalBaseUrl("")).toBe(false);
    expect(isLocalBaseUrl("geen url")).toBe(false);
  });
});

describe("Dashboard van een nieuwe installatie", () => {
  it("waarschuwt voor localhost en toont de eerste stappen", async () => {
    const server = createServer()
      .on("GET", "/api/v1/meta", () => meta("http://localhost:8080"))
      .on("GET", "/api/v1/dashboard", () => json(makeDashboard()));
    renderPage(<DashboardPage />, { server });
    expect(await screen.findByTestId("local-base-url")).toHaveTextContent("/opt/cssthema/.env");
    const steps = await screen.findByTestId("first-steps");
    expect(steps.querySelectorAll("li:not([data-done])")).toHaveLength(4);
  });

  it("toont niets meer als het adres en de hosts er zijn", async () => {
    const server = createServer()
      .on("GET", "/api/v1/meta", () => meta("https://css.example.com"))
      .on("GET", "/api/v1/hosts", () =>
        json([makeHost({ hostname: "*" }), makeHost({ hostname: "app.example.com" })]),
      )
      .on("GET", "/api/v1/dashboard", () => json(makeDashboard()));
    renderPage(<DashboardPage />, { server });
    await screen.findByText("Recent gewijzigd");
    expect(screen.queryByTestId("local-base-url")).toBeNull();
    expect(screen.queryByTestId("first-steps")).toBeNull();
  });
});
