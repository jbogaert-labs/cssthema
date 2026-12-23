import { fireEvent, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { json } from "@/api/testing/fetch-mock";
import { createServer, renderPage } from "@/features/themes/testing";
import { useAuthState } from "@/features/auth/queries";
import { ensureSession, peekSession, resetSessions } from "@/features/editor/autosave/sessions";
import { createMemoryBuffer } from "@/features/editor/autosave/buffer";
import { Toaster } from "@/components/ui";
import { LogoutButton } from "./ShellControls";

const me = {
  mode: "oidc",
  user: {
    id: "00000000-0000-0000-0000-000000000001",
    email: "alex@example.be",
    display_name: "Alex",
    role: "admin",
  },
  must_change_password: false,
  mfa_setup_required: false,
};

describe("LogoutButton (R3-6)", () => {
  afterEach(() => vi.unstubAllGlobals());

  it("stuurt een Authentik-gebruiker door naar het afmelden bij Authentik", async () => {
    const target = "https://auth.example.be/application/o/cssthema/end-session/";
    const api = createServer()
      .on("GET", "/api/v1/auth/me", () => json(me))
      .on("POST", "/api/v1/auth/logout", () => json({ redirect_to: target }));
    renderPage(<LogoutButton />, { server: api });
    const button = await screen.findByRole("button", { name: "Afmelden" });
    const assign = vi.fn();
    const real = window.location;
    vi.stubGlobal("location", { href: real.href, origin: real.origin, assign });
    fireEvent.click(button);
    await waitFor(() => expect(assign).toHaveBeenCalledWith(target));
  });

  function Who() {
    return <p>{useAuthState().data?.user?.email ?? "niemand"}</p>;
  }

  it("zegt niet dat je afgemeld bent als de server niet antwoordt", async () => {
    const api = createServer()
      .on("GET", "/api/v1/auth/me", () => json(me))
      .on("POST", "/api/v1/auth/logout", () => new Response("<html></html>", { status: 502 }));
    renderPage(
      <>
        <LogoutButton />
        <Who />
        <Toaster />
      </>,
      { server: api },
    );
    fireEvent.click(await screen.findByRole("button", { name: "Afmelden" }));
    expect(await screen.findByText(/Afmelden is niet gelukt/)).toBeInTheDocument();
    expect(screen.getByText("alex@example.be")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Afmelden" })).toBeEnabled();
  });

  it("slaat eerst op wat in de editor openstaat en vergeet daarna de teksten", async () => {
    const order: string[] = [];
    const api = createServer()
      .on("GET", "/api/v1/auth/me", () => json(me))
      .on("POST", "/api/v1/auth/logout", () => {
        order.push("logout");
        return json({ redirect_to: null });
      });
    const session = ensureSession("t1", {
      draft: { css: "a{}", lock_version: 1, updated_at: "2026-12-23T10:00:00Z" },
      save: async ({ css }) => {
        order.push(css);
        return {
          data: { updated_at: "2026-12-23T10:01:00Z" } as never,
          etag: '"lv-2"',
          lockVersion: 2,
        };
      },
      buffer: createMemoryBuffer(),
    });
    session.edit("a{b}");
    renderPage(
      <>
        <LogoutButton />
        <Who />
      </>,
      { server: api },
    );
    fireEvent.click(await screen.findByRole("button", { name: "Afmelden" }));
    expect(await screen.findByText("niemand")).toBeInTheDocument();
    expect(order).toEqual(["a{b}", "logout"]);
    expect(peekSession("t1")).toBeUndefined();
    resetSessions();
  });
});
