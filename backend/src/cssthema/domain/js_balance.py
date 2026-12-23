"""Ruwe syntaxcontrole van een script: kloppen de haakjes, strings en commentaar?

Alle scripts van een host staan in één bundel (`/host/<host>.js`). Een runtimefout blijft in
zijn eigen `try`, maar een syntaxfout (een afgebroken bestand, een `}` te weinig) zou de hele
bundel stilleggen. Dit vindt de meest voorkomende gevallen zonder JavaScript-parser: `()`, `[]`
en `{}` in balans, strings, template literals en commentaar afgesloten.

Bewust voorzichtig: waar een `/` zowel een deling als het begin van een reguliere expressie kan
zijn en de context het niet beslist, geeft de controle het op en keurt het script goed. Een
script dat hier afgekeurd wordt, is dus echt stuk.
"""

from dataclasses import dataclass

_CLOSE = {")": "(", "]": "[", "}": "{"}
_REGEX_AFTER_KEYWORDS = frozenset(
    {
        "return",
        "typeof",
        "instanceof",
        "in",
        "of",
        "new",
        "delete",
        "void",
        "throw",
        "case",
        "do",
        "else",
        "yield",
        "await",
    }
)
_REGEX_AFTER_PUNCT = frozenset("(,=:[!&|?{;+-*%<>~^")


@dataclass(frozen=True, slots=True)
class Problem:
    line: int
    text: str


def check(source: str) -> Problem | None:
    """Het eerste probleem, of None als het script in orde lijkt (of niet te beoordelen is)."""
    stack: list[tuple[str, int]] = []  # open haakjes; "`" = template, "${" = expressie erin
    i = 0
    n = len(source)
    line = 1
    last = ""  # laatste betekenisvolle teken of woord, voor deling vs. regex
    while i < n:
        c = source[i]
        if c == "\n":
            line += 1
            i += 1
            continue
        if c in " \t\r\f\v\ufeff":
            i += 1
            continue
        if stack and stack[-1][0] == "`":
            # Binnen een template literal: tekst tot ` of ${.
            if c == "\\":
                i += 2
                continue
            if c == "`":
                stack.pop()
                last = "x"
                i += 1
                continue
            if source.startswith("${", i):
                stack.append(("${", line))
                last = "("
                i += 2
                continue
            i += 1
            continue
        if source.startswith("//", i):
            end = source.find("\n", i)
            i = n if end < 0 else end
            continue
        if source.startswith("/*", i):
            end = source.find("*/", i + 2)
            if end < 0:
                return Problem(line, "comment is not closed")
            line += source.count("\n", i, end)
            i = end + 2
            continue
        if c in "\"'":
            j = i + 1
            while j < n and source[j] != c:
                if source[j] == "\\":
                    j += 1
                elif source[j] == "\n":
                    return Problem(line, "string is not closed")
                j += 1
            if j >= n:
                return Problem(line, "string is not closed")
            i = j + 1
            last = "x"
            continue
        if c == "`":
            stack.append(("`", line))
            i += 1
            continue
        if c == "/":
            if last == "" or last in _REGEX_AFTER_PUNCT or last in _REGEX_AFTER_KEYWORDS:
                # Reguliere expressie: tot de afsluitende / (niet in een [klasse]).
                j = i + 1
                in_class = False
                while j < n:
                    d = source[j]
                    if d == "\\":
                        j += 2
                        continue
                    if d == "\n":
                        return None  # toch geen regex? niet te beoordelen
                    if d == "[":
                        in_class = True
                    elif d == "]":
                        in_class = False
                    elif d == "/" and not in_class:
                        break
                    j += 1
                if j >= n:
                    return None
                i = j + 1
                last = "x"
                continue
            if last in ")]x" or last.isalnum() or last in "_$":
                last = "/"
                i += 1
                continue
            return None  # na `}`: blok of object, niet te beslissen
        if c in "([{":
            stack.append((c, line))
            last = c
            i += 1
            continue
        if c in ")]}":
            if c == "}" and stack and stack[-1][0] == "${":
                stack.pop()
                last = "x"
                i += 1
                continue
            if not stack or stack[-1][0] != _CLOSE[c]:
                return Problem(line, f"'{c}' without a matching opening")
            stack.pop()
            last = c
            i += 1
            continue
        if c.isalnum() or c in "_$":
            j = i
            while j < n and (source[j].isalnum() or source[j] in "_$"):
                j += 1
            last = source[i:j]
            i = j
            continue
        last = c
        i += 1
    if stack:
        opened, at = stack[-1]
        what = "template literal" if opened == "`" else f"'{opened}'"
        return Problem(at, f"{what} is not closed")
    return None
