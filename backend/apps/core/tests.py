import pytest
from django.urls import reverse

CLOUDFLARE = "172.70.0.1"


def visitor(ip):
    """Headers as they arrive when two visitors share one Cloudflare address."""
    return {"HTTP_X_REAL_IP": ip, "HTTP_X_FORWARDED_FOR": CLOUDFLARE, "REMOTE_ADDR": "100.64.0.1"}


def test_health_check_works_without_database(client):
    # No django_db mark: pytest-django fails the test if the view runs a query.
    assert client.get("/health/").status_code == 200


@pytest.mark.django_db
def test_login_lockout_counts_each_visitor_separately(client):
    form = {"login_view-current_step": "auth", "auth-username": "admin", "auth-password": "wrong"}

    def log_in(ip):
        return client.post(reverse("two_factor:login"), form, **visitor(ip)).status_code

    assert [log_in("203.0.113.1") for _ in range(5)] == [200, 200, 200, 200, 429]
    assert log_in("203.0.113.2") == 200


@pytest.mark.django_db
def test_api_rate_limit_counts_each_visitor_separately(client):
    def call_api(ip):
        return client.get("/api/settings/", **visitor(ip)).status_code

    assert {call_api("203.0.113.1") for _ in range(120)} == {200}
    assert call_api("203.0.113.1") == 429
    assert call_api("203.0.113.2") == 200


def test_login_page_is_under_the_admin_url(client, settings):
    assert reverse("two_factor:login").startswith(f"/{settings.ADMIN_URL}")
    assert client.get("/account/login/").status_code == 404


# Prevents: a mistyped or hostile URL causing a 500 and filling the logs with errors.
# The last case only fails on PostgreSQL, so it is really checked by CI.
@pytest.mark.django_db
@pytest.mark.parametrize(
    "path, params",
    [
        ("works", {"year_min": "0"}),
        ("works", {"year_min": "99999"}),
        ("works", {"year_max": "-1"}),
        ("works", {"year_max": "9" * 30}),
        ("works", {"concepts_in": "²"}),
        ("works", {"concepts_in": "9" * 30}),
        ("works", {"concepts_in": ",".join(str(i) for i in range(100))}),
        ("works", {"cycle": "9" * 30}),
        ("works", {"publisher": "9" * 30}),
        ("works", {"publication": "9" * 30}),
        ("works", {"publication_series": "9" * 30}),
        ("works", {"page": "9" * 30}),
        ("works", {"search": "a" * 500}),
        ("works", {"search": "word " * 1200}),
        ("concepts", {"search": "word " * 1200}),
        ("persons", {"search": "word " * 1200}),
        ("posts", {"search": "word " * 1200}),
        ("persons", {"role": "\0"}),
        ("works", {"concept": "robots," * 1200}),
        ("works", {"concept_not": "robots," * 1200}),
        ("works", {"media": "\0"}),
        ("works/facets", {"year_min": "abc"}),
        ("works/facets", {"search": "word " * 1200}),
    ],
    ids=lambda value: str(value)[:30].encode("unicode_escape").decode(),
)
def test_odd_url_never_crashes(client, path, params):
    client.raise_request_exception = False
    assert client.get(f"/api/{path}/", params).status_code < 500


# Prevents: a mistyped year showing "failed to load" instead of an empty list
def test_impossible_year_finds_nothing(client, library):
    assert client.get("/api/works/", {"year_min": "99999"}).json()["count"] == 0


# Prevents: internal notes leaking to the public through any API page
def test_internal_notes_stay_private(client, library):
    for path in (
        "works/",
        f"works/{library.story.pk}/",
        "persons/",
        f"persons/{library.author.pk}/",
        "concepts/",
        "concepts/all/",
        f"concepts/{library.concept.slug}/",
        "catalogues/",
    ):
        response = client.get(f"/api/{path}")
        assert response.status_code == 200, path
        assert "PRIVATE" not in response.content.decode(), path
