from app.utils.fingerprints import text_fingerprint
from app.utils.url_normalization import normalize_url


def test_url_normalization_removes_tracking_and_fragment_but_keeps_semantic_query():
    assert normalize_url("HTTPS://Example.com/story/?utm_source=mail&id=4#section") == "https://example.com/story?id=4"


def test_text_fingerprint_ignores_case_and_whitespace():
    assert text_fingerprint("A useful   idea") == text_fingerprint(" a USEFUL\nidea ")
    assert text_fingerprint("") is None
