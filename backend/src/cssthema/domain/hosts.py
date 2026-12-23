"""Hosts: which themes and scripts a proxy host gets through `/host/<hostname>.css|.js`.

Every proxy host in NPM gets the same `sub_filter` rule with `$host` (the host name of the
request). LookForge looks up the binding and combines the bound themes (or CSS files) into one
stylesheet, and the scripts into one script. The binding `*` applies to every host without a
binding of its own.

Pure: no I/O. Names are limited so that they fit safely in a CSS or JS comment.
"""

import base64
import hashlib
import json
import re
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from urllib.parse import urlsplit

import tinycss2
from tinycss2.ast import AtRule

from cssthema import locales
from cssthema.domain import js_syntax
from cssthema.domain.css.compiler import split_leading_statements

DEFAULT_HOST = "*"
MAX_STYLES = 20
MAX_SCRIPTS = 10
MAX_IMPORT_CHARS = 1024 * 1024

_LABEL = r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?"
HOSTNAME_RE = re.compile(rf"^(?=.{{1,253}}$){_LABEL}(?:\.{_LABEL})*$")
# A theme slug or the name of a file in css-files (without `.css`), as nginx serves them; no
# `/`, no `..` and no `*/`, so safe in a comment.
STYLE_NAME_RE = re.compile(r"^[A-Za-z0-9](?:[A-Za-z0-9_-]|\.(?!\.)){0,126}$")
SCRIPT_NAME_RE = re.compile(r"^[a-z0-9][a-z0-9-]{0,62}[a-z0-9]$")

_URL_ATTR_RE = re.compile(r"""(?:href|src)\s*=\s*["']([^"'\s>]+)["']""", re.IGNORECASE)
_HOST_LIST_SPLIT = re.compile(r"[\s,;]+")
# A real domain name ends in letters (`.be`, `.local`), not in `1.5` or `v2.0`.
_TLD_RE = re.compile(r"[a-z][a-z-]*[a-z]")


def normalize_hostname(raw: str) -> str:
    """`https://Proxmox100.example.com/` → `proxmox100.example.com`; `*` stays `*`.

    Raises ValueError for an invalid name.
    """
    value = raw.strip().lower()
    if value == DEFAULT_HOST:
        return value
    if "://" in value:
        value = urlsplit(value).hostname or ""
    else:
        value = value.split("/", 1)[0].split(":", 1)[0]
    value = value.rstrip(".")
    if not HOSTNAME_RE.fullmatch(value):
        raise ValueError("Geen geldige hostnaam (bv. proxmox.jouwdomein.be, of * voor alle hosts).")
    return value


def normalize_style_name(raw: str) -> str:
    value = raw.strip().removesuffix(".css")
    if not STYLE_NAME_RE.fullmatch(value):
        raise ValueError(
            f"'{raw.strip()[:80]}' is geen geldige naam van een thema of CSS-bestand "
            "(letters, cijfers, - _ en ., zonder .css)."
        )
    return value


def normalize_script_name(raw: str) -> str:
    value = raw.strip().removesuffix(".js")
    if not SCRIPT_NAME_RE.fullmatch(value):
        raise ValueError(
            f"'{raw.strip()[:80]}' is geen geldige scriptnaam (kleine letters, cijfers en -)."
        )
    return value


def normalize_names(raw: Iterable[str], *, kind: str) -> list[str]:
    """Normalises and removes duplicates, keeping the given order."""
    normalize = normalize_style_name if kind == "styles" else normalize_script_name
    limit = MAX_STYLES if kind == "styles" else MAX_SCRIPTS
    names = list(dict.fromkeys(normalize(item) for item in raw if item.strip()))
    if len(names) > limit:
        raise ValueError(f"Hoogstens {limit} namen.")
    return names


def edit_names(names: Sequence[str], action: str, name: str, replacement: str | None) -> list[str]:
    """Bulk action on a list: `add` (at the end, like a colour variant), `remove`, or
    `replace` (in the place of the old one; if the new one was there already, it stays once)."""
    if action == "add":
        return list(names) if name in names else [*names, name]
    if action == "remove":
        return [item for item in names if item != name]
    if action == "replace" and replacement:
        return list(dict.fromkeys(replacement if item == name else item for item in names))
    raise ValueError(f"Onbekende actie: {action}")


# --- combining --------------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class Part:
    """One theme or script in the bundle; `content` is None when it was not found."""

    name: str
    content: str | None
    source: str = ""  # "bestand" (file), "thema" (theme) or "" (not found)


def build_css(hostname: str, matched: str | None, parts: Sequence[Part], *, enabled: bool) -> str:
    """One stylesheet from the parts, in order.

    Each part used to have its own `<link>`; now they follow each other, so they are kept apart:
    a leading BOM is dropped (it would belong to the first selector), an unclosed comment or
    block is closed (it would swallow the next part, such as the colour variant), and `@import`
    at the top of a part moves to the start of the bundle (the browser ignores it later on).
    """
    imports: list[str] = []
    lines: list[str] = []
    for part in parts:
        if part.content is None:
            lines.append(f'/* cssthema: "{part.name}" niet gevonden */\n')
            continue
        head, css = _leading_imports(part.content.removeprefix("﻿"))
        if head:
            imports.append(f'/* cssthema: @import uit "{part.name}" naar boven gehaald */\n')
            imports.append(head)
        lines.append(f"/* --- {part.name} ({part.source}) --- */\n")
        lines.append(css if css.endswith("\n") else css + "\n")
        lines.append(_seal(part.name, css))
    return _header(hostname, matched, enabled=enabled) + "".join(imports) + "".join(lines)


def _leading_imports(css: str) -> tuple[str, str]:
    """(`@import` rules at the top, rest): the rest keeps `@charset`/`@layer`/`@namespace`."""
    if "@import" not in css.lower():
        return "", css
    head, rest = split_leading_statements(css)
    imports: list[str] = []
    kept: list[str] = []
    for node in tinycss2.parse_stylesheet(head, skip_comments=False):
        if isinstance(node, AtRule) and node.lower_at_keyword == "import":
            imports.append(node.serialize() + "\n")
        else:
            kept.append(node.serialize())
    return "".join(imports), "".join(kept) + rest


# Skip comments, strings and escapes; only count { and }. A string stops (as in CSS) at the
# end of the line.
_CSS_BLOCK_RE = re.compile(
    r"""(?P<comment>/\*.*?(?P<end>\*/|\Z))|"(?:\\.|[^"\\\n])*"?|'(?:\\.|[^'\\\n])*'?|\\.|[{}]""",
    re.DOTALL,
)


def _seal(name: str, css: str) -> str:
    """What has to follow a part so it does not touch the next one: a missing `*/` and `}`, or an
    empty rule that catches one `}` too many (otherwise the first rule of the next part would be
    lost). Empty when the part is fine."""
    depth = 0
    stray = False
    open_comment = False
    for match in _CSS_BLOCK_RE.finditer(css):
        piece = match.group()
        if match.group("comment") is not None:
            open_comment = not match.group("end")
        elif piece == "{":
            if depth == 0:
                stray = False  # this rule already caught the extra }
            depth += 1
        elif piece == "}":
            if depth:
                depth -= 1
            else:
                stray = True
    problems = []
    closing = ""
    if open_comment:
        closing += "*/"
        problems.append("commentaar niet afgesloten")
    if depth:
        closing += "}" * depth
        problems.append(f"{depth} keer }} ontbrak")
    if stray:
        closing += ":not(*){}"
        problems.append("} te veel")
    if not problems:
        return ""
    return f'{closing}\n/* cssthema: "{name}" aangevuld ({", ".join(problems)}) */\n'


def build_js(hostname: str, matched: str | None, parts: Sequence[Part], *, enabled: bool) -> str:
    lines = [_header(hostname, matched, enabled=enabled)]
    for part in parts:
        if part.content is None:
            lines.append(f'/* cssthema: script "{part.name}" niet gevonden */\n')
            continue
        # A syntax error would stop the whole bundle: such a script stays out, with a message in
        # the console, and the other scripts run as usual.
        problem = js_syntax.check(part.content)
        if problem is not None:
            reason = json.dumps(f"script {part.name} left out: line {problem.line}, {problem.text}")
            lines.append(
                f'/* cssthema: script "{part.name}" weggelaten (syntaxfout) */\n'
                f'console.error("cssthema:", {reason});\n'
            )
            continue
        # Every script in its own try: an error in one does not stop the next (as with separate
        # <script> tags). As a result, top-level `let`/`const`/`class` are no longer global for
        # the other scripts; `var` and functions still are.
        lines.append(f"/* --- {part.name} --- */\ntry {{\n")
        lines.append(part.content if part.content.endswith("\n") else part.content + "\n")
        lines.append(f'}} catch (e) {{ console.error("cssthema: script {part.name}", e); }}\n')
    return "".join(lines)


def build_excluded(hostname: str) -> str:
    """Bundle (CSS or JS) for a host that never gets anything: like a binding that is off."""
    return (
        f"/* cssthema: {hostname} staat uit (nooit injecteren: dashboard, CSS-domein of "
        "EXCLUDED_HOSTS) */\n"
    )


def _header(hostname: str, matched: str | None, *, enabled: bool) -> str:
    if matched is None:
        return f"/* cssthema: geen koppeling voor {hostname} en geen standaard (*) */\n"
    if not enabled:
        return f"/* cssthema: {hostname} staat uit (koppeling {matched}) */\n"
    return f"/* cssthema: {hostname} (koppeling {matched}) */\n"


# --- importing from an NPM config -------------------------------------------------------------


@dataclass(slots=True)
class ImportedHost:
    hostname: str
    styles: list[str] = field(default_factory=list)
    scripts: list[str] = field(default_factory=list)
    # Only from a JSON export; None = leave it as it is.
    enabled: bool | None = None
    note: str | None = None


@dataclass(frozen=True, slots=True)
class SkippedLine:
    line: int
    reason: str


def parse_npm_config(text: str) -> tuple[list[ImportedHost], list[SkippedLine]]:
    """Reads `# <host name>` comments and the `sub_filter` rules below them.

    This works with `npm-sub_filter-per-dienst.conf` and with pasted Advanced blocks with the
    host name as a comment above them. A comment with several host names (`# a.be, b.be`)
    applies to all of them. Of every `href`/`src` in a `sub_filter` only the file name counts:
    `https://css.x.be/alg-proxmox.css`, `/alg-thema/algemeen.js`.
    """
    hosts: dict[str, ImportedHost] = {}
    skipped: list[SkippedLine] = []
    current: list[str] = []
    for number, raw_line in enumerate(text.splitlines(), start=1):
        line = raw_line.strip()
        if line.startswith("#"):
            names = _hostnames_in_comment(line[1:])
            if names:
                current = names
            continue
        if not line.startswith("sub_filter ") and not line.startswith("sub_filter\t"):
            continue
        styles, scripts = _names_in_sub_filter(line)
        if not styles and not scripts:
            continue
        if not current:
            skipped.append(SkippedLine(number, "sub_filter zonder # hostnaam erboven"))
            continue
        for hostname in current:
            host = hosts.setdefault(hostname, ImportedHost(hostname))
            host.styles = list(dict.fromkeys([*host.styles, *styles]))[:MAX_STYLES]
            host.scripts = list(dict.fromkeys([*host.scripts, *scripts]))[:MAX_SCRIPTS]
    return list(hosts.values()), skipped


def _hostnames_in_comment(comment: str) -> list[str]:
    """Host names at the start of a comment (`# a.be, b.be  (CSP: ...)`, or `# *`); else empty."""
    names: list[str] = []
    for token in _HOST_LIST_SPLIT.split(comment.strip()):
        if not token:
            continue
        if token == DEFAULT_HOST and not names:
            names.append(DEFAULT_HOST)  # `# *`: the binding for hosts without a rule of their own
            continue
        try:
            name = normalize_hostname(token)
        except ValueError:
            break
        if (
            "." not in name
            or name.endswith((".css", ".js"))
            or token.startswith("http")
            or not _TLD_RE.fullmatch(name.rsplit(".", 1)[1])
        ):
            break
        names.append(name)
    return names


def _names_in_sub_filter(line: str) -> tuple[list[str], list[str]]:
    styles: list[str] = []
    scripts: list[str] = []
    for url in _URL_ATTR_RE.findall(line):
        basename = urlsplit(url).path.rsplit("/", 1)[-1]
        if "$" in basename:
            continue  # already the rule with $host
        try:
            if basename.endswith(".css"):
                styles.append(normalize_style_name(basename))
            elif basename.endswith(".js"):
                scripts.append(normalize_script_name(basename))
        except ValueError:
            continue
    return styles, scripts


# --- the rule for NPM -------------------------------------------------------------------------


def _t(text: str) -> str:
    """Comment in the NPM block in the language of the request (the Dutch text stays word for word
    the same as in scripts/npm/regel.py)."""
    return locales.translate_current(text)


SNIPPET_START = "# cssthema"
SNIPPET_END = "# /cssthema"
OWN_DOMAIN_PREFIX = "/alg-thema"

# Empty Accept-Encoding, only for HTML navigations: otherwise the app compresses and sub_filter
# finds no </head>. `proxy_set_header` at server level does not work in NPM: its own
# `location /` (include proxy.conf) sets its own proxy_set_header lines and so inherits nothing.
# `more_set_input_headers` (headers-more, part of OpenResty) is inherited by that location. The
# app's JS, CSS and JSON stay compressed.
_ACCEPT_ENCODING_LINES = (
    "set $ct_ae $http_accept_encoding;\n"
    'if ($http_accept ~* "text/html") { set $ct_ae ""; }\n'
    'more_set_input_headers "Accept-Encoding: $ct_ae";\n'
)


# $host comes from the visitor's Host header: nginx lowercases it but lets quotes and < >
# through. Only a plain host name goes into the page; anything else gets no theme.
# INVALID_HOST is always in Settings.never_inject_hosts: no binding, never a bundle.
INVALID_HOST = "invalid.invalid"
HOST_CHECK_LINES = (
    "set $ct_host $host;\n"
    f'if ($host !~ "^[a-z0-9]([a-z0-9.-]*[a-z0-9])?$") {{ set $ct_host "{INVALID_HOST}"; }}\n'
)


def _tags(base: str, *, script: bool) -> str:
    tags = f'<link rel="stylesheet" href="{base}/host/$ct_host.css">'
    if script:
        tags += f'<script src="{base}/host/$ct_host.js" defer></script>'
    return tags + "</head>"


def snippet(public_base_url: str) -> str:
    """The block for Advanced (server level) of every proxy host; the same everywhere.

    Never inside a `location /`: NPM would then replace its own location (and the Access List).
    The markers `# cssthema…` and `# /cssthema` let scripts find the block again.
    """
    base = public_base_url.rstrip("/")
    return (
        f"{SNIPPET_START}: {_t('zelfde regel in elke proxy host')}\n"
        f"{HOST_CHECK_LINES}"
        f"sub_filter '</head>' '{_tags(base, script=True)}';\n"
        "sub_filter_once on;\n"
        f"{_ACCEPT_ENCODING_LINES}"
        f"{SNIPPET_END}\n"
    )


def snippet_own_domain(public_base_url: str, *, script: bool = False) -> str:
    """Variant through `/alg-thema/` on the app's own domain, for apps whose CSP refuses the CSS
    domain. CSS only by default: a script runs *same-origin* there and would get around the CSP
    of a password vault (Vaultwarden). The location only passes GET/HEAD, without the app's
    cookies or Authorization.
    """
    base = public_base_url.rstrip("/")
    label = "CSS en script" if script else "alleen CSS"
    comment = _t(f"zelfde regel in elke proxy host (eigen domein, {label})")
    return (
        f"{SNIPPET_START}: {comment}\n"
        f"{HOST_CHECK_LINES}"
        f"sub_filter '</head>' '{_tags(OWN_DOMAIN_PREFIX, script=script)}';\n"
        "sub_filter_once on;\n"
        f"{_ACCEPT_ENCODING_LINES}"
        f"{_own_domain_location(base)}"
        f"{SNIPPET_END}\n"
    )


# --- fixed rule per app (NPM config per host) -------------------------------------------------

# On the first tag of the block: the host check recognises the fixed rule by it, and sees from
# the fingerprint whether the block still matches the Hosts page.
PER_APP_ATTR = "data-cssthema"
PER_APP_PREFIX = "vast-"
PER_APP_RE = re.compile(r'data-cssthema\s*=\s*\\?["\']vast-([0-9a-f]{8})\\?["\']', re.IGNORECASE)

VARIANTS = ("main", "own_domain", "own_domain_script")


def script_integrity(data: bytes) -> str:
    """The SRI value (`integrity="…"`) of a script: the browser runs only this content."""
    return "sha384-" + base64.b64encode(hashlib.sha384(data).digest()).decode()


def script_url(base: str, name: str, integrity: str | None) -> str:
    """`<base>/<name>.js`, with a version that changes with the content: after a change the
    browser never takes the old file from its cache."""
    url = f"{base}/{name}.js"
    if not integrity:
        return url
    return f"{url}?v={hashlib.sha256(integrity.encode()).hexdigest()[:12]}"


def per_app_fingerprint(
    styles: Sequence[str], scripts: Sequence[str], integrity: Mapping[str, str] | None = None
) -> str:
    """8 hex characters over the themes and scripts, in order, and over the content of the scripts:
    when one changes, so does this."""
    raw = "\n".join(styles) + "\x00" + "\n".join(scripts)
    known = [f"{name}={integrity[name]}" for name in scripts if integrity and name in integrity]
    if known:
        raw += "\x00" + "\n".join(known)
    return hashlib.sha256(raw.encode()).hexdigest()[:8]


def snippet_per_app(
    public_base_url: str,
    hostname: str,
    styles: Sequence[str],
    scripts: Sequence[str],
    *,
    variant: str = "main",
    integrity: Mapping[str, str] | None = None,
) -> str:
    """The Advanced block for one proxy host, with a fixed link per theme and script.

    Same form as `snippet()` (markers, `sub_filter_once`, Accept-Encoding), but the links point
    to the separate files (`<base>/proxmox.css`, `<base>/huisstijl.css`) in the order of the
    binding, as was once done by hand. Through the app's own domain (`/alg-thema/`) the scripts
    are only added with `own_domain_script`, so a password vault never gets LookForge JavaScript.
    Empty when there is nothing to load.

    `integrity` (script name → SRI) pins the content of every script: when the file changes,
    the browser only runs it again after the block has been copied again.
    """
    if variant not in VARIANTS:
        raise ValueError(f"Onbekende variant: {variant}")
    own = variant != "main"
    base = OWN_DOMAIN_PREFIX if own else public_base_url.rstrip("/")
    with_scripts = list(scripts) if variant != "own_domain" else []
    if not styles and not with_scripts:
        return ""
    mark = f'{PER_APP_ATTR}="{PER_APP_PREFIX}{per_app_fingerprint(styles, scripts, integrity)}"'
    tags: list[str] = []
    for name in styles:
        extra = f" {mark}" if not tags else ""
        tags.append(f'<link rel="stylesheet" href="{base}/{name}.css"{extra}>')
    for name in with_scripts:
        extra = f" {mark}" if not tags else ""
        sri = (integrity or {}).get(name)
        check = f' integrity="{sri}" crossorigin="anonymous"' if sri else ""
        tags.append(f'<script src="{script_url(base, name, sri)}" defer{check}{extra}></script>')
    label = {
        "main": "vaste links",
        "own_domain": "vaste links, eigen domein, alleen CSS",
        "own_domain_script": "vaste links, eigen domein, CSS en script",
    }[variant]
    lines = [
        f"{SNIPPET_START}: {hostname} ({_t(label)})\n",
        f"# {_t('Na een wijziging op de pagina Hosts dit blok opnieuw kopiëren.')}\n",
        f"sub_filter '</head>' '{''.join(tags)}</head>';\n",
        "sub_filter_once on;\n",
        _ACCEPT_ENCODING_LINES,
    ]
    if own:
        lines.append(_own_domain_location(public_base_url.rstrip("/")))
    lines.append(f"{SNIPPET_END}\n")
    return "".join(lines)


def _own_domain_location(base: str) -> str:
    return (
        f"location ^~ {OWN_DOMAIN_PREFIX}/ {{\n"
        "    limit_except GET HEAD { deny all; }\n"
        # Only the public files (CSS, scripts, fonts, images); never the api, the health checks
        # or the LookForge dashboard through the app's domain.
        '    if ($uri !~ "\\.(css|js|woff2?|ttf|otf|svg|png|jpe?g|gif|webp|avif|ico)$") '
        "{ return 404; }\n"
        '    if ($uri ~ "^/alg-thema/(api|assets|kloon)/") { return 404; }\n'
        '    proxy_set_header Cookie "";\n'
        '    proxy_set_header Authorization "";\n'
        "    proxy_hide_header Set-Cookie;\n"
        "    proxy_connect_timeout 2s;\n"
        "    proxy_read_timeout 5s;\n"
        "    proxy_ssl_server_name on;\n"
        f"    proxy_pass {base}/;\n"
        "}\n"
    )


def per_app_marker(html: str) -> str | None:
    """The fingerprint of a fixed rule in the page, or None."""
    match = PER_APP_RE.search(html)
    return match.group(1).lower() if match else None


EXPORT_FORMAT = "cssthema-hosts"
EXPORT_VERSION = 1


def looks_like_export(text: str) -> bool:
    """Is this a JSON export of the Hosts page (instead of an NPM config)?"""
    return text.lstrip().startswith("{") and f'"{EXPORT_FORMAT}"' in text[:2000]


def parse_export(text: str) -> tuple[list[ImportedHost], list[SkippedLine]]:
    """Reads a JSON export of `GET /hosts/export`.

    `{"format": "cssthema-hosts", "version": 1, "hosts": [{"hostname", "styles", "scripts",
    "enabled", "note"}]}`. An invalid host goes to `skipped`, with its position (1 = first).
    """
    import json

    try:
        data = json.loads(text)
    except ValueError as exc:
        return [], [SkippedLine(0, f"Geen geldige JSON: {exc}")]
    if not isinstance(data, dict) or data.get("format") != EXPORT_FORMAT:
        return [], [SkippedLine(0, "Geen export van LookForge-hosts.")]
    if data.get("version") != EXPORT_VERSION:
        return [], [SkippedLine(0, f"Onbekende versie {data.get('version')!r} (verwacht 1).")]
    raw_hosts = data.get("hosts")
    if not isinstance(raw_hosts, list):
        return [], [SkippedLine(0, "Geen lijst 'hosts'.")]
    hosts: dict[str, ImportedHost] = {}
    skipped: list[SkippedLine] = []
    for index, raw in enumerate(raw_hosts, start=1):
        try:
            if not isinstance(raw, dict):
                raise ValueError("Geen object.")
            hostname = normalize_hostname(str(raw.get("hostname", "")))
            styles = normalize_names([str(n) for n in raw.get("styles") or []], kind="styles")
            scripts = normalize_names([str(n) for n in raw.get("scripts") or []], kind="scripts")
            if len(styles) > MAX_STYLES or len(scripts) > MAX_SCRIPTS:
                raise ValueError(f"Hoogstens {MAX_STYLES} thema's en {MAX_SCRIPTS} scripts.")
            enabled = raw.get("enabled")
            note = raw.get("note")
            hosts[hostname] = ImportedHost(
                hostname,
                styles,
                scripts,
                enabled=enabled if isinstance(enabled, bool) else None,
                note=str(note)[:500] if isinstance(note, str) and note else None,
            )
        except ValueError as exc:
            skipped.append(SkippedLine(index, str(exc)))
    return list(hosts.values()), skipped
