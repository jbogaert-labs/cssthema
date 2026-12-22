import type { Middleware } from "openapi-fetch";

/**
 * Opnieuw bevestigen wie je bent. Wijzigen welke scripts in apps draaien vraagt de api met
 * 403 `confirmation_required` om wachtwoord en MFA-code. De client toont dan één venster
 * (`ConfirmIdentityDialog`) en stuurt hetzelfde verzoek daarna nog eens; het scherm dat de
 * wijziging deed, merkt er niets van. Annuleren geeft de oorspronkelijke fout.
 */
export const CONFIRMATION_REQUIRED = "confirmation_required";

type Prompt = () => Promise<boolean>;

let prompt: Prompt | null = null;
let open: Promise<boolean> | null = null;

/** Registreert het venster; geeft een functie terug die het weer afmeldt. */
export function setConfirmPrompt(next: Prompt): () => void {
  prompt = next;
  return () => {
    if (prompt === next) prompt = null;
  };
}

/** Eén venster tegelijk: gelijktijdige verzoeken wachten op hetzelfde antwoord. */
function ask(): Promise<boolean> {
  if (!prompt) return Promise.resolve(false);
  open ??= prompt().finally(() => {
    open = null;
  });
  return open;
}

async function needsConfirmation(response: Response): Promise<boolean> {
  if (response.status !== 403) return false;
  try {
    const body = (await response.clone().json()) as { code?: unknown } | null;
    return body?.code === CONFIRMATION_REQUIRED;
  } catch {
    return false;
  }
}

/** Alleen deze paden kunnen erom vragen; van de rest houden we geen kopie bij. */
const PATHS = /^\/api\/v1\/(?:scripts|hosts|themaset)(?:\/|$)/;

export function confirmIdentityMiddleware(
  fetcher: (request: Request) => Promise<Response>,
): Middleware {
  // De body van een verzoek kan maar één keer gelezen worden: een kopie voor de tweede keer.
  const copies = new Map<string, Request>();
  return {
    onRequest({ request, id }) {
      if (request.method !== "GET" && PATHS.test(new URL(request.url).pathname)) {
        copies.set(id, request.clone());
      }
      return undefined;
    },
    async onResponse({ response, id }) {
      const copy = copies.get(id);
      copies.delete(id);
      if (!copy || !(await needsConfirmation(response)) || !(await ask())) return undefined;
      return fetcher(copy);
    },
    onError({ id }) {
      copies.delete(id);
      return undefined;
    },
  };
}
