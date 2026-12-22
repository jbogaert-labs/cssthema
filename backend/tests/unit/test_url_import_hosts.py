"""A host name with an empty or too long label is refused, not a server error."""

import asyncio

import pytest

from cssthema.services import url_import
from cssthema.services.errors import ServiceError


@pytest.mark.parametrize("url", ["https://a..b/", f"https://{'x' * 70}.example.com/"])
def test_bad_labels_are_refused(url: str) -> None:
    with pytest.raises(ServiceError):
        asyncio.run(url_import.check_url(url))
