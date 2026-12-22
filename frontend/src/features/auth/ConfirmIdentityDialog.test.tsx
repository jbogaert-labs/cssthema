import { fireEvent, screen, waitFor, within } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { api, send } from "@/api/client";
import { createFetchMock, json, problem } from "@/api/testing/fetch-mock";
import { renderPage } from "@/features/themes/testing";
import { ConfirmIdentityDialog } from "./ConfirmIdentityDialog";

const me = (local_login: boolean) => ({
  mode: "oidc",
  user: { email: "a@example.be", display_name: "A", role: "admin", language: null },
  must_change_password: false,
  mfa_setup_required: false,
  sso_available: true,
  sso_linked: true,
  local_login,
});

function serverFor(local = true) {
  let confirmed = false;
  return createFetchMock()
    .on("GET", "/api/v1/auth/me", () => json(me(local)))
    .on("POST", "/api/v1/auth/confirm", ({ body }) => {
      if ((body as { code: string }).code !== "123456") {
        return problem(422, "validation_error", {
          errors: [{ loc: ["body", "code"], msg: "De MFA-code klopt niet." }],
        });
      }
      confirmed = true;
      return json({ expires_in: 600 });
    })
    .on("POST", "/api/v1/hosts", ({ body }) =>
      confirmed
        ? json(body as object)
        : problem(403, "confirmation_required", { title: "Bevestig" }),
    );
}

const create = () =>
  send(
    api.POST("/api/v1/hosts", { body: { hostname: "a.example.be", scripts: ["x-y"] } as never }),
  );

async function fill(password: string, code: string) {
  const dialog = await screen.findByRole("dialog", { name: "Bevestig dat jij het bent" });
  fireEvent.change(within(dialog).getByLabelText("Wachtwoord"), { target: { value: password } });
  fireEvent.change(within(dialog).getByLabelText("MFA-code"), { target: { value: code } });
  fireEvent.click(within(dialog).getByRole("button", { name: "Bevestigen" }));
  return dialog;
}

describe("ConfirmIdentityDialog", () => {
  beforeEach(() => vi.unstubAllGlobals());

  it("vraagt wachtwoord en code, en stuurt hetzelfde verzoek daarna opnieuw", async () => {
    const server = serverFor();
    renderPage(<ConfirmIdentityDialog />, { server });
    const result = create();
    const dialog = await fill("geheim", "000000");
    expect(await within(dialog).findByRole("alert")).toHaveTextContent("De MFA-code klopt niet.");
    await fill("geheim", "123456");
    await expect(result).resolves.toMatchObject({ data: { hostname: "a.example.be" } });
    const sent = server.callsTo("POST", "/api/v1/hosts");
    expect(sent).toHaveLength(2);
    expect(sent[1]?.body).toEqual(sent[0]?.body);
    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
  });

  it("toont één venster voor gelijktijdige verzoeken", async () => {
    renderPage(<ConfirmIdentityDialog />, { server: serverFor() });
    const results = [create(), create()];
    await fill("geheim", "123456");
    await expect(Promise.all(results)).resolves.toHaveLength(2);
  });

  it("geeft bij annuleren de fout van de api", async () => {
    const server = serverFor();
    renderPage(<ConfirmIdentityDialog />, { server });
    const result = create().catch((error: unknown) => error);
    fireEvent.click(await screen.findByRole("button", { name: "Annuleren" }));
    expect(await result).toMatchObject({ code: "confirmation_required" });
    expect(server.callsTo("POST", "/api/v1/hosts")).toHaveLength(1);
  });

  it("stuurt een account zonder eigen wachtwoord naar Authentik", async () => {
    const server = serverFor(false).on("POST", "/api/v1/auth/sso/reauth", () =>
      json({ redirect_to: "https://auth.example.be/authorize" }),
    );
    renderPage(<ConfirmIdentityDialog />, { server });
    await waitFor(() => expect(server.callsTo("GET", "/api/v1/auth/me")).toHaveLength(1));
    const assign = vi.fn();
    vi.stubGlobal("location", { ...window.location, assign });
    void create().catch(() => undefined);
    fireEvent.click(await screen.findByRole("button", { name: "Naar Authentik" }));
    await waitFor(() => expect(assign).toHaveBeenCalledWith("https://auth.example.be/authorize"));
    expect(server.callsTo("POST", "/api/v1/auth/sso/reauth")[0]?.body).toEqual({
      purpose: "scripts",
    });
  });
});
