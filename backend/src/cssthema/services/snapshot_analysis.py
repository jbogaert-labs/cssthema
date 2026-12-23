"""DOM-analyse van een snapshot opslaan: componenten, hints en de herkende app op de rij."""

from dataclasses import dataclass

from cssthema.db.models import DomSnapshot, Service
from cssthema.db.models.enums import ServiceType
from cssthema.domain import dom_analysis, fingerprints
from cssthema.domain.dom_analysis import DomAnalysis


def apply(snapshot: DomSnapshot, analysis: DomAnalysis, *, keep_frameworks: bool = False) -> None:
    """Zet de velden van de analyse op de snapshot."""
    snapshot.components = [*analysis.components, {"structure": analysis.structure}]
    if not keep_frameworks or not snapshot.framework_hints:
        snapshot.framework_hints = analysis.frameworks[:20]
    snapshot.class_count = len(analysis.classes)
    snapshot.id_count = len(analysis.ids)
    snapshot.has_shadow_dom = snapshot.has_shadow_dom or analysis.has_shadow_dom
    if analysis.variables and not snapshot.css_variables:
        snapshot.css_variables = analysis.variables


@dataclass(frozen=True, slots=True)
class Prepared:
    """Alles wat uit de HTML en de CSS volgt; vraagt rekentijd, geen database."""

    analysis: DomAnalysis
    app: fingerprints.Detection | None


def prepare(html: str, stylesheets: list[str], url: str) -> Prepared:
    analysis = dom_analysis.analyse(html, stylesheets)
    return Prepared(analysis, fingerprints.detect(html, url, analysis))


def store(
    snapshot: DomSnapshot,
    prepared: Prepared,
    *,
    keep_frameworks: bool = False,
    service: Service | None = None,
) -> None:
    apply(snapshot, prepared.analysis, keep_frameworks=keep_frameworks)
    # Welke app (2.8): op de snapshot, en als type van de dienst als die nog generiek is.
    found = prepared.app
    info = dict(snapshot.capture_info or {})
    if found:
        info["app"] = found.key
    else:
        info.pop("app", None)
    snapshot.capture_info = info
    if found and service is not None and service.type == ServiceType.GENERIC:
        service.type = ServiceType(fingerprints.service_type(found.key))
