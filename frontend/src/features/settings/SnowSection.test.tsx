import { fireEvent, screen, waitFor } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { json } from "@/api/testing/fetch-mock";
import { createServer, renderPage, toastTexts } from "@/features/themes/testing";
import { SnowSection } from "./SnowSection";
import { validDay } from "./snow-day";

const theme = (slug: string, name: string) => ({
  id: `00000000-0000-0000-0000-${slug.padStart(12, "0").slice(-12)}`,
  slug,
  name,
  service_id: null,
  status: "published",
  tags: [],
});

describe("SnowSection (Beheer)", () => {
  it("zet sneeuw aan voor een thema met periode en hoeveelheid", async () => {
    const server = createServer()
      .on("GET", "/api/v1/plugins/uit", () => json([]))
      .on("GET", "/api/v1/settings/snow", () => json({ themes: [] }))
      .on("GET", "/api/v1/themes/index", () => json([theme("wolk", "Wolk")]))
      .on("PUT", "/api/v1/settings/snow", (request) => json(request.body));
    renderPage(<SnowSection />, { server });
    expect(await screen.findByTestId("snow-status")).toHaveTextContent("uit");
    fireEvent.click(screen.getByText("Sneeuw"));
    expect(screen.getByTestId("snow-empty")).toBeInTheDocument();
    await screen.findByRole("option", { name: "Wolk" });
    fireEvent.change(screen.getByTestId("snow-add-theme"), { target: { value: "wolk" } });
    fireEvent.click(screen.getByRole("button", { name: "Toevoegen" }));
    fireEvent.change(screen.getByTestId("snow-to-wolk"), { target: { value: "02-30" } });
    expect(screen.getByTestId("snow-save")).toBeDisabled();
    fireEvent.change(screen.getByTestId("snow-to-wolk"), { target: { value: "01-31" } });
    fireEvent.change(screen.getByTestId("snow-density-wolk"), { target: { value: "0.5" } });
    fireEvent.click(screen.getByTestId("snow-save"));
    await waitFor(() => expect(server.callsTo("PUT", "/api/v1/settings/snow")).toHaveLength(1));
    expect(server.callsTo("PUT", "/api/v1/settings/snow")[0]?.body).toEqual({
      themes: [{ slug: "wolk", enabled: true, start: "12-01", end: "01-31", density: 0.5 }],
    });
    await waitFor(() => expect(toastTexts().map((item) => item.text)).toContain("Sneeuw bewaard"));
    expect(await screen.findByTestId("snow-status")).toHaveTextContent("aan voor 1");
  });

  it("verdwijnt als de plugin uit staat", async () => {
    const server = createServer().on("GET", "/api/v1/plugins/uit", () => json(["sneeuw"]));
    renderPage(<SnowSection />, { server });
    await waitFor(() => expect(server.callsTo("GET", "/api/v1/plugins/uit")).toHaveLength(1));
    expect(screen.queryByTestId("snow-settings")).toBeNull();
    expect(server.callsTo("GET", "/api/v1/settings/snow")).toHaveLength(0);
  });

  it("kent geldige dagen", () => {
    expect(validDay("02-29")).toBe(true);
    expect(validDay("12-01")).toBe(true);
    expect(validDay("02-30")).toBe(false);
    expect(validDay("13-01")).toBe(false);
    expect(validDay("1-01")).toBe(false);
  });
});
