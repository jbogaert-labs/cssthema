"""Het gepubliceerde OpenAPI-document beschrijft alles in het Engels."""

from typing import Any

from fastapi.openapi.utils import get_openapi

from cssthema.locales.openapi_text import catalog, source_texts
from cssthema.main import create_app

# FastAPI maakt een `summary` uit de functienaam (`Get Theme`) en vaste antwoordteksten:
# die zijn al Engels.
_GENERATED = {"Successful Response", "Validation Error"}


def _raw_spec() -> dict[str, Any]:
    app = create_app()
    return get_openapi(
        title=app.title,
        version=app.version,
        description=app.description,
        routes=app.routes,
    )


def _generated_summary(text: str) -> bool:
    words = text.split(" ")
    return all((w[:1].isupper() and w[1:].islower()) or w[1:].isdigit() for w in words)


def test_every_description_has_an_english_text() -> None:
    texts = source_texts(_raw_spec())
    missing = sorted(
        t for t in texts if t not in catalog() and t not in _GENERATED and not _generated_summary(t)
    )
    assert missing == [], f"add these to locales/openapi/en.json: {missing}"


def test_catalog_has_no_unused_texts() -> None:
    unused = sorted(set(catalog()) - source_texts(_raw_spec()))
    assert unused == [], f"remove these from locales/openapi/en.json: {unused}"


def test_published_spec_is_translated() -> None:
    dutch = {source for source, english in catalog().items() if source != english}
    assert source_texts(create_app().openapi()) & dutch == set()
