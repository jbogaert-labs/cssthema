import { fireEvent, screen, waitFor } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { json } from "@/api/testing/fetch-mock";
import { createServer, renderPage, toastTexts } from "@/features/themes/testing";
import { AppearanceSection } from "./AppearanceSection";

const base = {
  accent: null,
  background_on: true,
  logo_url: null,
  background_url: null,
  has_background: false,
};

function open() {
  fireEvent.click(screen.getByText("Uiterlijk van LookForge"));
}

describe("AppearanceSection (Beheer)", () => {
  it("bewaart een accent en toont knoptekst en links per modus", async () => {
    const server = createServer()
      .on("GET", "/api/v1/plugins/uit", () => json([]))
      .on("GET", "/api/v1/settings/appearance", () => json(base))
      .on("PUT", "/api/v1/settings/appearance", () => json({ ...base, accent: "#1d4ed8" }));
    renderPage(<AppearanceSection />, { server });
    expect(await screen.findByTestId("appearance-status")).toHaveTextContent("standaard");
    open();
    fireEvent.change(screen.getByTestId("appearance-hex"), { target: { value: "#1D4ED8" } });
    const preview = screen.getByTestId("appearance-preview");
    expect(preview).toHaveTextContent("Link in donker:");
    expect(preview).toHaveTextContent("Link in licht: #1d4ed8");
    fireEvent.click(screen.getByTestId("appearance-accent-save"));
    await waitFor(() =>
      expect(server.callsTo("PUT", "/api/v1/settings/appearance")[0]?.body).toEqual({
        accent: "#1d4ed8",
        background_on: true,
      }),
    );
    expect(await screen.findByTestId("appearance-status")).toHaveTextContent("eigen");
  });

  it("weigert een SVG of een te groot bestand al in de browser", async () => {
    const server = createServer()
      .on("GET", "/api/v1/plugins/uit", () => json([]))
      .on("GET", "/api/v1/settings/appearance", () => json(base));
    renderPage(<AppearanceSection />, { server });
    await screen.findByTestId("appearance-status");
    open();
    const svg = new File(["<svg/>"], "logo.svg", { type: "image/svg+xml" });
    fireEvent.change(screen.getByTestId("appearance-file-logo"), { target: { files: [svg] } });
    await waitFor(() =>
      expect(toastTexts().map((item) => item.text)).toContain("Alleen PNG, JPEG of WebP."),
    );
    const big = new File([new Uint8Array(1024 * 1024 + 1)], "logo.png", { type: "image/png" });
    fireEvent.change(screen.getByTestId("appearance-file-logo"), { target: { files: [big] } });
    await waitFor(() =>
      expect(toastTexts().map((item) => item.text)).toContain("Een logo is hoogstens 1 MB."),
    );
    expect(server.callsTo("PUT", "/api/v1/settings/appearance/logo")).toHaveLength(0);
  });

  it("zet de achtergrond uit zonder de foto weg te gooien", async () => {
    const withPhoto = {
      ...base,
      has_background: true,
      background_url: "/api/v1/appearance/achtergrond?v=1",
    };
    const server = createServer()
      .on("GET", "/api/v1/plugins/uit", () => json([]))
      .on("GET", "/api/v1/settings/appearance", () => json(withPhoto))
      .on("PUT", "/api/v1/settings/appearance", () =>
        json({ ...withPhoto, background_on: false, background_url: null }),
      );
    renderPage(<AppearanceSection />, { server });
    await screen.findByTestId("appearance-status");
    open();
    fireEvent.click(screen.getByTestId("appearance-bg-on"));
    await waitFor(() =>
      expect(server.callsTo("PUT", "/api/v1/settings/appearance")[0]?.body).toEqual({
        accent: null,
        background_on: false,
      }),
    );
    expect(server.callsTo("DELETE", "/api/v1/settings/appearance/achtergrond")).toHaveLength(0);
  });

  it("verdwijnt als de plugin uit staat", async () => {
    const server = createServer().on("GET", "/api/v1/plugins/uit", () => json(["uiterlijk"]));
    renderPage(<AppearanceSection />, { server });
    await waitFor(() => expect(server.callsTo("GET", "/api/v1/plugins/uit")).toHaveLength(1));
    expect(screen.queryByTestId("appearance-settings")).toBeNull();
  });
});
