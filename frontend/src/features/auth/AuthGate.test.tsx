import { screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { json, problem } from "@/api/testing/fetch-mock";
import { createServer, renderPage } from "@/features/themes/testing";
import { AuthGate } from "./AuthGate";

describe("AuthGate: a visit from outside TRUSTED_PROXIES", () => {
  it("shows the seen address, the file, the command and the rule for API keys", async () => {
    const server = createServer().on("GET", "/api/v1/auth/me", () =>
      problem(403, "proxy_required", { seen_address: "203.0.113.7" }),
    );
    renderPage(
      <AuthGate>
        <p>dashboard</p>
      </AuthGate>,
      { server },
    );
    const screenBox = await screen.findByTestId("unknown-network");
    expect(screen.queryByText("dashboard")).toBeNull();
    expect(screen.getByTestId("seen-address")).toHaveTextContent("203.0.113.7");
    expect(screenBox).toHaveTextContent("/opt/cssthema/.env");
    expect(screenBox).toHaveTextContent(
      "sudo sed -i 's/^TRUSTED_PROXIES=.*/&,203.0.113.7/' /opt/cssthema/.env && cd /opt/cssthema && sudo docker compose up -d",
    );
    expect(screenBox).toHaveTextContent("/etc/cssthema/cssthema.env");
    expect(screenBox).toHaveTextContent("API-keys volgen dezelfde regel");
    // A 403 is shown at once and not retried in a loop.
    await new Promise((resolve) => setTimeout(resolve, 200));
    expect(server.callsTo("GET", "/api/v1/auth/me").length).toBeLessThanOrEqual(2);
    expect(screen.getByTestId("unknown-network")).toBeInTheDocument();
  });

  it("never puts anything but an IP address in a command", async () => {
    const server = createServer().on("GET", "/api/v1/auth/me", () =>
      problem(403, "proxy_required", { seen_address: "1.2.3.4/ ; rm -rf /" }),
    );
    renderPage(
      <AuthGate>
        <p>dashboard</p>
      </AuthGate>,
      { server },
    );
    const screenBox = await screen.findByTestId("unknown-network");
    expect(screen.getByTestId("seen-address")).toHaveTextContent("(adres onbekend)");
    expect(screenBox).not.toHaveTextContent("rm -rf");
    expect(screenBox).not.toHaveTextContent("sed -i");
  });

  it("shows the dashboard for any other answer", async () => {
    const server = createServer().on("GET", "/api/v1/auth/me", () =>
      json({ mode: "geen", user: null }),
    );
    renderPage(
      <AuthGate>
        <p>dashboard</p>
      </AuthGate>,
      { server },
    );
    expect(await screen.findByText("dashboard")).toBeInTheDocument();
    expect(screen.queryByTestId("unknown-network")).toBeNull();
  });
});
