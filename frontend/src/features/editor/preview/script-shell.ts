/**
 * Herkent een snapshot die alleen de lege startpagina van een JavaScript-app bevat: de server
 * haalt een pagina op zonder scripts uit te voeren, dus van een app die alles pas na een
 * API-antwoord opbouwt, blijft alleen een opstartscherm over (een logo, een draaiend wieltje,
 * `<div id="root">`). Dan toont de preview een melding met de weg via de eigen browser.
 */
const IGNORED = "script, style, noscript, template, link, meta";
// Wat een echte pagina bijna altijd heeft en een opstartscherm niet.
const CONTENT =
  "a[href], button, input, select, textarea, form, table, ul, ol, nav, main, header, footer, article, section, h1, h2, h3, p";
const MAX_ELEMENTS = 20;
const MAX_TEXT = 60;

// De inhoudszone van een app-kader (menu en kop staan er wel, de inhoud nog niet).
const MAIN = "main, [role=main], #content, #main, .content, .main-content";
const MAX_MAIN_TEXT = 20;
const MAX_MAIN_ELEMENTS = 6;

/** Wat de server ophaalde: een opstartscherm, een aanmeldpagina, of gewoon een pagina. */
export type SnapshotKind = "shell" | "login" | null;

function emptyMain(body: HTMLElement): boolean {
  const main = body.querySelector(MAIN);
  if (!main) return false;
  const text = (main.textContent ?? "").replace(/\s+/g, " ").trim();
  return text.length <= MAX_MAIN_TEXT && main.querySelectorAll("*").length <= MAX_MAIN_ELEMENTS;
}

/**
 * `shell`: alleen het opstartscherm, of een kader waarvan de inhoud pas na JavaScript komt.
 * `login`: de aanmeldpagina (een wachtwoordveld), dus niet de pagina na het aanmelden.
 */
export function snapshotKind(html: string): SnapshotKind {
  const doc = new DOMParser().parseFromString(html, "text/html");
  const body = doc.body;
  if (!body) return null;
  for (const node of body.querySelectorAll(IGNORED)) node.remove();
  if (body.querySelector('input[type="password" i]')) return "login";
  if (emptyMain(body)) return "shell";
  return bareShell(body) ? "shell" : null;
}

export function looksLikeScriptShell(html: string): boolean {
  return snapshotKind(html) === "shell";
}

function bareShell(body: HTMLElement): boolean {
  if (body.querySelector(CONTENT)) return false;
  if (body.querySelectorAll("*").length > MAX_ELEMENTS) return false;
  const text = (body.textContent ?? "").replace(/\s+/g, " ").trim();
  return text.length <= MAX_TEXT;
}
