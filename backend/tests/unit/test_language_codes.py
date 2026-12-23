"""A regional code (nl-BE) counts as its language, for the installation default too."""

from cssthema import locales
from cssthema.config import Settings


def test_regional_default_reads_as_the_language() -> None:
    assert locales.request_language(None, "nl-BE") == "nl"
    assert locales.request_language(None, "en_GB") == "en"
    assert locales.request_language("nl-BE,nl;q=0.9", "en") == "nl"


def test_default_language_setting_is_normalised(settings: Settings) -> None:
    assert settings.model_copy(update={"default_language": "x"})  # fixture works
    for raw, expected in (("nl-BE", "nl"), ("NL", "nl"), ("en_GB", "en"), ("", "")):
        assert Settings._language_lower_case(raw) == expected
