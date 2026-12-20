/**
 * Haalt stijlregels zonder declaraties weg (`a { }`, ook met alleen commentaar of witruimte
 * erin), en daarna at-rules die daardoor leeg werden (R13-2). Geeft de nieuwe CSS en hoeveel
 * regels er weg zijn. Strings en commentaar buiten de lege blokken blijven zoals ze waren.
 *
 * Een lineaire scanner in plaats van één reguliere expressie: die liep kwadratisch (en erger)
 * terug op grote stylesheets en hing de browser op bij een thema van een paar honderd kB.
 */
export function removeEmptyRules(css: string): { css: string; removed: number } {
  let removed = 0;
  let current = css;
  // Elke ronde haalt de lege blokken weg; een at-rule die daardoor leeg wordt, volgt in de
  // volgende ronde. Het aantal rondes is hoogstens de nestingsdiepte + 1.
  for (;;) {
    const pass = removePass(current);
    if (pass.removed === 0) break;
    removed += pass.removed;
    current = pass.css;
  }
  return { css: current.replace(/\n{3,}/g, "\n\n"), removed };
}

const WHITESPACE = /\s/;

/** Einde (exclusief) van het commentaar dat op `start` begint, of het einde van de tekst. */
function commentEnd(css: string, start: number): number {
  const end = css.indexOf("*/", start + 2);
  return end < 0 ? css.length : end + 2;
}

/** Einde (exclusief) van de string die op `start` begint, of het einde van de tekst. */
function stringEnd(css: string, start: number): number {
  const quote = css[start];
  let i = start + 1;
  while (i < css.length) {
    const ch = css.charAt(i);
    if (ch === "\\") i += 2;
    else if (ch === quote || ch === "\n") return i + 1;
    else i++;
  }
  return css.length;
}

/**
 * Als het blok dat op `open` (een `{`) begint alleen witruimte en commentaar bevat: de index
 * van zijn `}`; anders -1.
 */
function emptyBlockEnd(css: string, open: number): number {
  let i = open + 1;
  while (i < css.length) {
    const ch = css.charAt(i);
    if (ch === "}") return i;
    if (ch === "/" && css[i + 1] === "*") {
      const end = css.indexOf("*/", i + 2);
      if (end < 0) return -1;
      i = end + 2;
    } else if (WHITESPACE.test(ch)) {
      i++;
    } else {
      return -1;
    }
  }
  return -1;
}

function removePass(css: string): { css: string; removed: number } {
  let removed = 0;
  let out = "";
  // Begin van de selector/prelude: net na het laatste `;`, `{` of `}` (of het begin).
  let segStart = 0;
  // Een prelude met een string of commentaar laten we staan (zoals vroeger).
  let plain = true;
  // Tot hier is `css` al naar `out` gekopieerd.
  let copied = 0;
  let i = 0;
  while (i < css.length) {
    const ch = css.charAt(i);
    if (ch === "/" && css[i + 1] === "*") {
      plain = false;
      i = commentEnd(css, i);
    } else if (ch === '"' || ch === "'") {
      plain = false;
      i = stringEnd(css, i);
    } else if (ch === ";" || ch === "}") {
      i++;
      segStart = i;
      plain = true;
    } else if (ch === "{") {
      const close = plain && i > segStart ? emptyBlockEnd(css, i) : -1;
      if (close >= 0) {
        // Witruimte vóór het blok behouden tot en met de laatste regelovergang (inspringing
        // weg); de selector zelf moet minstens één teken hebben.
        let spaceEnd = segStart;
        while (spaceEnd < i && WHITESPACE.test(css.charAt(spaceEnd))) spaceEnd++;
        if (spaceEnd === i) spaceEnd--;
        const space = css.slice(segStart, spaceEnd);
        const newline = space.lastIndexOf("\n");
        out += css.slice(copied, segStart) + (newline >= 0 ? space.slice(0, newline) : "");
        removed++;
        i = close + 1;
        copied = i;
        // Een blok direct na een weggehaald blok volgt in de volgende ronde, met de witruimte
        // die nu bleef staan als zijn eigen inspringing.
        segStart = i;
        plain = false;
      } else {
        i++;
        segStart = i;
        plain = true;
      }
    } else {
      i++;
    }
  }
  return { css: out + css.slice(copied), removed };
}
