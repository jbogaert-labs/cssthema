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

export function looksLikeScriptShell(html: string): boolean {
  const doc = new DOMParser().parseFromString(html, "text/html");
  const body = doc.body;
  if (!body) return false;
  for (const node of body.querySelectorAll(IGNORED)) node.remove();
  if (body.querySelector(CONTENT)) return false;
  if (body.querySelectorAll("*").length > MAX_ELEMENTS) return false;
  const text = (body.textContent ?? "").replace(/\s+/g, " ").trim();
  return text.length <= MAX_TEXT;
}
