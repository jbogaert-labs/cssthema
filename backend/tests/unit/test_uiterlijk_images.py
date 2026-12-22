"""Uiterlijk van LookForge: alleen PNG, JPEG of WebP, op de eerste bytes, binnen de grens."""

import pytest

from cssthema.services import uiterlijk

PNG = b"\x89PNG\r\n\x1a\n" + b"\0" * 32
JPEG = b"\xff\xd8\xff\xe0" + b"\0" * 32
WEBP = b"RIFF\x24\0\0\0WEBPVP8 " + b"\0" * 32


def test_sniff_knows_png_jpeg_and_webp() -> None:
    assert uiterlijk.sniff(PNG) == "image/png"
    assert uiterlijk.sniff(JPEG) == "image/jpeg"
    assert uiterlijk.sniff(WEBP) == "image/webp"


@pytest.mark.parametrize(
    "data",
    [
        b'<svg xmlns="http://www.w3.org/2000/svg"><script>alert(1)</script></svg>',
        b"<?xml version='1.0'?><svg/>",
        b"GIF89a" + b"\0" * 20,
        b"RIFF\x24\0\0\0WAVEfmt ",
        b"<html><img src=x onerror=alert(1)></html>",
    ],
)
def test_refuses_everything_else(data: bytes) -> None:
    with pytest.raises(uiterlijk.ImageRefusedError) as refused:
        uiterlijk.check_image("logo", data)
    assert refused.value.code == "unsupported"


def test_refuses_empty_and_too_large() -> None:
    with pytest.raises(uiterlijk.ImageRefusedError) as empty:
        uiterlijk.check_image("logo", b"")
    assert empty.value.code == "empty"
    big = PNG + b"\0" * (1024 * 1024)
    with pytest.raises(uiterlijk.ImageRefusedError) as large:
        uiterlijk.check_image("logo", big)
    assert large.value.code == "too_large"
    # Een achtergrond mag tot 5 MB.
    assert uiterlijk.check_image("achtergrond", big) == "image/png"


def test_normalize_accent() -> None:
    assert uiterlijk.normalize_accent("#3B82F6") == "#3b82f6"
    assert uiterlijk.normalize_accent("") is None
    assert uiterlijk.normalize_accent(None) is None
    for bad in ("3b82f6", "#3b82f", "#3b82f6aa", "red", "#zzzzzz", "url(x)"):
        with pytest.raises(ValueError):
            uiterlijk.normalize_accent(bad)
