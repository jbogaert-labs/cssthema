"""Uploaded pages are stored without code, also for end tags that browsers accept loosely."""

from cssthema.services import page_upload


def test_script_end_tag_with_attributes_is_removed() -> None:
    html = '<p>a</p><script>alert(1)</script foo="bar"><p>b</p>'
    assert page_upload._strip_code(html) == "<p>a</p><p>b</p>"


def test_script_end_tag_with_whitespace_and_upper_case() -> None:
    html = "<p>a</p><SCRIPT type=module>alert(1)</SCRIPT\t\n bar><p>b</p>"
    assert page_upload._strip_code(html) == "<p>a</p><p>b</p>"


def test_unclosed_script_tag_is_removed() -> None:
    html = '<p>a</p><script src="https://example.com/x.js">'
    assert "<script" not in page_upload._strip_code(html).lower()


def test_markup_without_code_is_kept() -> None:
    html = '<div class="card"><a href="/x">link</a></div>'
    assert page_upload._strip_code(html) == html
