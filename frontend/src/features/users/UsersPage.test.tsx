import { fireEvent, screen, waitFor, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { json } from "@/api/testing/fetch-mock";
import { createServer, renderPage, toastTexts } from "@/features/themes/testing";
import { UsersPage } from "./UsersPage";
import type { UserRow } from "./queries";

function user(overrides: Partial<UserRow>): UserRow {
  return {
    id: "00000000-0000-0000-0000-000000000001",
    email: "alex@example.be",
    display_name: "Alex",
    role: "admin",
    source: "lokaal",
    follows_groups: false,
    is_active: true,
    mfa: true,
    sso_linked: false,
    last_login_at: null,
    is_me: true,
    ...overrides,
  };
}

const ME = user({});
const SAM = user({
  id: "00000000-0000-0000-0000-000000000002",
  email: "sam@example.be",
  display_name: "Sam",
  role: "editor",
  is_me: false,
});
const KIM = user({
  id: "00000000-0000-0000-0000-000000000003",
  email: "kim@example.be",
  display_name: "Kim",
  role: "viewer",
  mfa: false,
  is_me: false,
});
const SSO = user({
  id: "00000000-0000-0000-0000-000000000004",
  email: "sso@example.be",
  display_name: "Sso",
  source: "oidc",
  mfa: null,
  is_me: false,
});

function server() {
  return createServer()
    .on("GET", "/api/v1/users", () => json([ME, SAM, KIM, SSO]))
    .on("GET", "/api/v1/users/logins", () => json([]));
}

function row(name: string): HTMLElement {
  const cell = screen.getAllByText(name)[0]!;
  return cell.closest("tr")!;
}

describe("UsersPage accounts", () => {
  it("shows the server command and account buttons only for other local accounts", async () => {
    renderPage(<UsersPage />, { path: "/users", server: server() });
    await screen.findByText("Sam");
    expect(screen.getByTestId("account-command")).toHaveTextContent(
      "docker compose exec api cssthema-account new <email> --role viewer",
    );
    expect(within(row("Alex")).queryByRole("button", { name: /eenmalig wachtwoord/ })).toBeNull();
    expect(
      within(row("Sam")).getByRole("button", { name: "Geef Sam een eenmalig wachtwoord" }),
    ).toBeInTheDocument();
    expect(within(row("Sam")).getByRole("button", { name: "MFA van Sam resetten" })).toBeVisible();
    // Kim has no MFA yet: nothing to reset. An Authentik user has neither.
    expect(within(row("Kim")).queryByRole("button", { name: /MFA van Kim/ })).toBeNull();
    expect(within(row("Sso")).queryByRole("button", { name: /Sso/ })).toBeNull();
  });

  it("creates a viewer by default and shows the one-time password once", async () => {
    const api = server().on("POST", "/api/v1/users", (request) =>
      json(
        {
          user: user({
            id: "00000000-0000-0000-0000-000000000009",
            email: (request.body as { email: string }).email,
            role: "viewer",
            is_me: false,
            mfa: false,
          }),
          one_time_password: "tijdelijk-wachtwoord",
          valid_hours: 24,
        },
        { status: 201 },
      ),
    );
    renderPage(<UsersPage />, { path: "/users", server: api });
    fireEvent.click(await screen.findByRole("button", { name: "+ Nieuwe gebruiker" }));
    const dialog = within(await screen.findByRole("dialog"));
    fireEvent.click(dialog.getByRole("button", { name: "Aanmaken" }));
    expect(dialog.getByText("Geef een e-mailadres.")).toBeInTheDocument();
    fireEvent.change(dialog.getByLabelText("E-mailadres"), {
      target: { value: " nieuw@example.be " },
    });
    fireEvent.click(dialog.getByRole("button", { name: "Aanmaken" }));
    await waitFor(() => expect(api.callsTo("POST", "/api/v1/users")).toHaveLength(1));
    expect(api.callsTo("POST", "/api/v1/users")[0]?.body).toEqual({
      email: "nieuw@example.be",
      role: "viewer",
      display_name: null,
    });
    const shown = await screen.findByTestId("one-time-password");
    expect(shown).toHaveTextContent("tijdelijk-wachtwoord");
    expect(shown).toHaveTextContent("24 uur geldig");
    expect(toastTexts()).toContainEqual({
      tone: "ok",
      text: "Account nieuw@example.be aangemaakt.",
    });
  });

  it("asks before a one-time password and before an MFA reset", async () => {
    const api = server()
      .on("POST", "/api/v1/users/:id/password", () =>
        json({ user: SAM, one_time_password: "nog-een-1234", valid_hours: 24 }),
      )
      .on("POST", "/api/v1/users/:id/mfa-reset", () => json({ ...SAM, mfa: false }));
    renderPage(<UsersPage />, { path: "/users", server: api });
    await screen.findByText("Sam");

    fireEvent.click(screen.getByRole("button", { name: "Geef Sam een eenmalig wachtwoord" }));
    expect(api.callsTo("POST", "/api/v1/users/:id/password")).toHaveLength(0);
    let confirm = within(await screen.findByRole("dialog"));
    expect(confirm.getByText(/MFA blijft zoals het is/)).toBeInTheDocument();
    fireEvent.click(confirm.getByRole("button", { name: "Wachtwoord wijzigen" }));
    expect(await screen.findByTestId("one-time-password")).toHaveTextContent("nog-een-1234");
    expect(api.callsTo("POST", "/api/v1/users/:id/password")[0]?.url.pathname).toBe(
      `/api/v1/users/${SAM.id}/password`,
    );
    fireEvent.click(screen.getByRole("button", { name: "Klaar" }));

    fireEvent.click(screen.getByRole("button", { name: "MFA van Sam resetten" }));
    confirm = within(await screen.findByRole("dialog"));
    fireEvent.click(confirm.getByRole("button", { name: "MFA resetten" }));
    await waitFor(() => expect(api.callsTo("POST", "/api/v1/users/:id/mfa-reset")).toHaveLength(1));
    await waitFor(() =>
      expect(toastTexts()).toContainEqual({ tone: "ok", text: "MFA van Sam gereset." }),
    );
  });
});
