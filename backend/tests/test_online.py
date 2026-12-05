import pytest

from app.online import client, config, factcheck, gdelt, search
from app.online.client import OnlineError, RateLimited


@pytest.fixture (autouse = True)
def clean_cache ():
    # the services memoize answers; each test starts from an empty cache
    client.clear_cache ()
    yield
    client.clear_cache ()


def _article (title, url, domain = "example.com"):
    return {"title": title, "url": url, "domain": domain, "seendate": "20261201T120000Z",
            "language": "English", "sourcecountry": "United States"}


def _review (title, url, rating = "False"):
    return {"title": title, "url": url, "reviewDate": "2026-11-30",
            "textualRating": rating, "publisher": {"name": "Example Checker"}}


# --- query planning ---

def test_gdelt_query_keeps_the_entity_and_the_number_and_drops_filler_words ():
    query = gdelt.build_query ("The Eiffel Tower was completed in 1889.")
    assert "Eiffel Tower" in query
    assert "1889" in query
    assert "was" not in query.split ()
    assert len (query.split ()) <= 6


def test_gdelt_query_marks_urdu_at_the_end ():
    query = gdelt.build_query ("The Eiffel Tower was completed in 1889.", is_urdu = True)
    assert query.endswith ("sourcelang:urdu")
    assert "Eiffel Tower" in query


# --- GDELT ---

def test_gdelt_search_maps_articles_to_link_only_coverage (monkeypatch):
    monkeypatch.setattr (gdelt, "_wait_for_slot", lambda: None)
    monkeypatch.setattr (gdelt, "get_json", lambda url, params, timeout: {"articles": [
        _article ("Tower turns 137", "https://news.example.com/tower?utm_source=x"),
        _article ("Tower turns 137", "https://news.example.com/tower?utm_source=x"),
    ]})
    result = gdelt.search ("The Eiffel Tower was completed in 1889.")
    assert result ["error"] is None
    assert len (result ["items"]) == 1
    item = result ["items"] [0]
    assert item ["kind"] == "coverage"
    assert item ["url"] == "https://news.example.com/tower"
    assert item ["publisher"] == "example.com"
    assert "not used for the verdict" in item ["note"]


def test_gdelt_search_reports_rate_limiting_without_raising (monkeypatch):
    monkeypatch.setattr (gdelt, "_wait_for_slot", lambda: None)

    def refuse (url, params, timeout):
        raise RateLimited ("the service asked for fewer requests (HTTP 429)")

    monkeypatch.setattr (gdelt, "get_json", refuse)
    result = gdelt.search ("Some claim.")
    assert result ["items"] == []
    assert "rate-limiting" in result ["error"]


def test_gdelt_search_reports_unreachable_service_without_raising (monkeypatch):
    monkeypatch.setattr (gdelt, "_wait_for_slot", lambda: None)

    def unreachable (url, params, timeout):
        raise OnlineError ("ConnectError while contacting the service")

    monkeypatch.setattr (gdelt, "get_json", unreachable)
    result = gdelt.search ("Some claim.")
    assert result ["items"] == []
    assert "unavailable" in result ["error"]


# --- Google Fact Check Tools ---

def test_factcheck_without_a_key_makes_no_request_and_says_so (monkeypatch):
    monkeypatch.delenv ("FACTLENS_GOOGLE_FACTCHECK_KEY", raising = False)

    def must_not_be_called (url, params, timeout):
        raise AssertionError ("no request may be made without a key")

    monkeypatch.setattr (factcheck, "get_json", must_not_be_called)
    result = factcheck.search ("Some claim.")
    assert result ["items"] == []
    assert "not configured" in result ["error"]


def test_factcheck_maps_reviews_to_linked_context (monkeypatch):
    monkeypatch.setenv ("FACTLENS_GOOGLE_FACTCHECK_KEY", "test-key")
    monkeypatch.setattr (factcheck, "get_json", lambda url, params, timeout: {"claims": [
        {"text": "some claim", "languageCode": "en", "claimReview": [
            _review ("Eiffel Tower fact check", "https://checker.example.com/eiffel", "False"),
        ]},
    ]})
    result = factcheck.search ("Some claim.")
    assert result ["error"] is None
    item = result ["items"] [0]
    assert item ["kind"] == "fact_check"
    assert item ["rating"] == "False"
    assert item ["publisher"] == "Example Checker"
    assert "clear rating is used by enhanced mode" in item ["note"]


def test_factcheck_error_never_contains_the_api_key (monkeypatch):
    monkeypatch.setenv ("FACTLENS_GOOGLE_FACTCHECK_KEY", "secret-key-value")
    monkeypatch.setattr (factcheck, "get_json", lambda url, params, timeout: (_ for _ in ()).throw (
        OnlineError ("the service answered HTTP 403")))
    result = factcheck.search ("Some claim.")
    assert "secret-key-value" not in (result ["error"] or "")
    assert "HTTP 403" in result ["error"]


# --- combined search ---

def test_search_online_merges_services_with_fact_checks_first (monkeypatch):
    monkeypatch.setattr (search.gdelt, "search", lambda claim, is_urdu = False: {
        "items": [{"kind": "coverage", "title": "coverage", "url": "https://a.example.com"}], "error": None, "elapsed_ms": 1})
    monkeypatch.setattr (search.factcheck, "search", lambda claim, is_urdu = False: {
        "items": [{"kind": "fact_check", "title": "review", "url": "https://b.example.com"}], "error": "a note", "elapsed_ms": 1})
    result = search.search_online ("Some claim.", services = ["gdelt", "factcheck"])
    assert result ["checked"] is True
    assert [item ["kind"] for item in result ["items"]] == ["fact_check", "coverage"]
    assert result ["fact_checks"] [0] ["title"] == "review"
    assert result ["coverage"] [0] ["title"] == "coverage"
    assert result ["errors"] == ["a note"]


def test_search_online_ignores_unknown_services (monkeypatch):
    monkeypatch.setenv ("FACTLENS_ONLINE_SERVICES", "nonsense")
    result = search.search_online ("Some claim.")
    assert result ["checked"] is False
    assert result ["items"] == []
    assert "not configured" in result ["errors"] [0]


def test_search_online_keeps_the_good_service_when_the_other_fails (monkeypatch):
    calls = []

    def failing (claim, is_urdu = False):
        calls.append ("factcheck")
        raise RuntimeError ("boom")

    monkeypatch.setattr (search.factcheck, "search", failing)
    monkeypatch.setattr (search.gdelt, "search", lambda claim, is_urdu = False: {
        "items": [{"kind": "coverage", "title": "coverage", "url": "https://a.example.com"}], "error": None, "elapsed_ms": 1})
    result = search.search_online ("Some claim.", services = ["gdelt", "factcheck"])
    assert result ["checked"] is True
    assert len (result ["items"]) == 1
    assert any ("factcheck" in error for error in result ["errors"])


def test_configured_services_comes_from_the_environment (monkeypatch):
    monkeypatch.setenv ("FACTLENS_ONLINE_SERVICES", "gdelt")
    assert config.enabled_services () == ["gdelt"]
    monkeypatch.setenv ("FACTLENS_ONLINE_SERVICES", "gdelt, factcheck")
    assert config.enabled_services () == ["gdelt", "factcheck"]
