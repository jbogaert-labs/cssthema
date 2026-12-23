"""Syntaxcontrole van een script met een echte JavaScript-parser (tree-sitter).

Alle scripts van een host staan in één bundel (`/host/<host>.js`). Een runtimefout blijft in
zijn eigen `try`, maar één syntaxfout (een afgebroken bestand, `var = 5;`) zou de hele bundel
stilleggen. Een script met een syntaxfout blijft daarom uit de bundel en de hostcontrole meldt
het. De parser kent modern JavaScript (optional chaining, class fields, template literals,
reguliere expressies na een haakje).
"""

from dataclasses import dataclass
from functools import lru_cache

import tree_sitter_javascript
from tree_sitter import Language, Node, Parser

_PARSER = Parser(Language(tree_sitter_javascript.language()))


@dataclass(frozen=True, slots=True)
class Problem:
    line: int
    text: str


def check(source: str) -> Problem | None:
    """De eerste syntaxfout, of None als het script te parsen is."""
    return _check(source)


@lru_cache(maxsize=256)
def _check(source: str) -> Problem | None:
    root = _PARSER.parse(source.encode("utf-8")).root_node
    if not root.has_error:
        return None
    node = _first_error(root) or root
    line = node.start_point[0] + 1
    if node.is_missing:
        return Problem(line, f"missing {node.type}")
    return Problem(line, "syntax error")


def _first_error(node: Node) -> Node | None:
    if node.type == "ERROR" or node.is_missing:
        return node
    for child in node.children:
        if child.has_error or child.is_missing:
            found = _first_error(child)
            if found is not None:
                return found
    return None
