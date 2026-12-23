"""Code uit opgeslagen HTML halen met een parser, niet met reguliere expressies.

Het document wordt opnieuw opgebouwd uit de tokens van `html.parser`: elke tag wordt met
genormaliseerde, ge-escapete attributen opnieuw geschreven. Zo leest de browser het resultaat
precies zoals de opschoning het zag; losse varianten (`<img src=x"onerror=…>`, onvolledige tags,
`jav&#x61;script:`, een `<` in een attribuut) komen er niet meer door.

Weg: scripts, ingebedde documenten (`iframe`, `object`, `embed`, …), `<base>`, `<meta
http-equiv>`, links die code laden, SVG-animaties die een attribuut zetten, commentaar, `on*`-
handlers, `srcdoc`, en `javascript:`-, `vbscript:`- en `data:text/html`-URL's (worden `#`).
De opmaak (tags, classes, stijlen, tekst) blijft.
"""

import re
from html import escape
from html.parser import HTMLParser

# Met inhoud weg.
_DROP_WITH_CONTENT = frozenset({"script", "iframe", "frame", "noembed", "noframes"})
# Alleen de tag weg; wat erin staat (bv. de fallback van <object>) blijft.
_DROP_TAG = frozenset(
    {
        "object",
        "embed",
        "applet",
        "param",
        "base",
        "frameset",
        "portal",
        "fencedframe",
        # SVG: kunnen een href of handler op een ander element zetten.
        "animate",
        "set",
        "animatemotion",
        "animatetransform",
        "handler",
        "listener",
    }
)
_URL_ATTRS = frozenset(
    {
        "href",
        "xlink:href",
        "src",
        "action",
        "formaction",
        "data",
        "poster",
        "background",
        "codebase",
        "cite",
        "longdesc",
        "ping",
        "lowsrc",
        "dynsrc",
        "manifest",
        "usemap",
    }
)
_DROP_ATTRS = frozenset({"srcdoc"})
_SAFE_LINK_RELS = frozenset({"stylesheet", "icon", "shortcut", "apple-touch-icon", "mask-icon"})
_TAG_NAME_RE = re.compile(r"[a-z][a-z0-9-]*\Z")
_ATTR_NAME_RE = re.compile(r"[a-z_:][a-z0-9_:.-]*\Z")
_DOCTYPE_RE = re.compile(r'doctype[A-Za-z0-9 "./:-]*\Z', re.I)
# Wat een browser negeert vóór het schema: ASCII-witruimte en stuurtekens.
_URL_NOISE_RE = re.compile(r"[\x00-\x20\x7f]+")
_BAD_SCHEMES = ("javascript:", "vbscript:", "data:text/html", "data:application/xhtml")


def _bad_url(value: str) -> bool:
    return _URL_NOISE_RE.sub("", value).lower().startswith(_BAD_SCHEMES)


def _attr(name: str, value: str | None) -> str:
    return f" {name}" if value is None else f' {name}="{escape(value, quote=True)}"'


class _Cleaner(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.out: list[str] = []
        self.skip: list[str] = []  # open elementen waarvan de inhoud wegvalt
        self.raw: str | None = None  # open <style>

    def _tag(self, tag: str, attrs: list[tuple[str, str | None]], closed: bool) -> None:
        if self.skip:
            if tag in _DROP_WITH_CONTENT and not closed:
                self.skip.append(tag)
            return
        if tag in _DROP_WITH_CONTENT:
            if not closed:
                self.skip.append(tag)
            return
        if tag in _DROP_TAG or not _TAG_NAME_RE.match(tag):
            return
        names = {name for name, _ in attrs}
        if tag == "meta" and "http-equiv" in names:
            return
        if tag == "link":
            rels = {r for n, v in attrs if n == "rel" for r in (v or "").lower().split()}
            if not rels & _SAFE_LINK_RELS or rels & {"preload", "modulepreload", "import"}:
                return
        kept: list[str] = []
        seen: set[str] = set()
        for name, value in attrs:
            if name in seen or not _ATTR_NAME_RE.match(name):
                continue
            seen.add(name)
            if name.startswith("on") or name in _DROP_ATTRS:
                continue
            if value is not None and name in _URL_ATTRS and _bad_url(value):
                value = "#"
            if value is not None and name == "srcset" and _bad_url(value):
                continue
            kept.append(_attr(name, value))
        self.out.append(f"<{tag}{''.join(kept)}{' /' if closed else ''}>")
        if tag == "style" and not closed:
            self.raw = tag

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self._tag(tag, attrs, closed=False)

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self._tag(tag, attrs, closed=True)

    def handle_endtag(self, tag: str) -> None:
        if self.skip:
            if tag == self.skip[-1]:
                self.skip.pop()
            return
        if tag == self.raw:
            self.raw = None
        if tag in _DROP_WITH_CONTENT or tag in _DROP_TAG or not _TAG_NAME_RE.match(tag):
            return
        self.out.append(f"</{tag}>")

    def handle_data(self, data: str) -> None:
        if self.skip:
            return
        if self.raw is not None:
            # CSS: geen `<`, zodat een <style> in SVG (waar het geen ruwe tekst is) geen tags
            # kan openen; `\3c ` is in CSS hetzelfde teken.
            self.out.append(data.replace("<", "\\3c "))
        else:
            self.out.append(escape(data, quote=False))

    def handle_decl(self, decl: str) -> None:
        if not self.out and _DOCTYPE_RE.match(decl):
            self.out.append(f"<!{decl}>")

    # Commentaar, processing instructions en CDATA vallen weg.
    def handle_comment(self, data: str) -> None:
        return

    def handle_pi(self, data: str) -> None:
        return

    def unknown_decl(self, data: str) -> None:
        return


def clean_html(html: str) -> str:
    """De HTML zonder code; opmaak en tekst blijven."""
    cleaner = _Cleaner()
    cleaner.feed(html)
    cleaner.close()
    return "".join(cleaner.out)
