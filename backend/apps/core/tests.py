import pytest
from django.core.cache import cache
from django.urls import reverse

CLOUDFLARE = "172.70.0.1"


@pytest.fixture(autouse=True)
def clear_throttle_counts():
    cache.clear()
    yield
    cache.clear()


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

    assert {call_api("203.0.113.1") for _ in range(60)} == {200}
    assert call_api("203.0.113.1") == 429
    assert call_api("203.0.113.2") == 200


def test_login_page_is_under_the_admin_url(client, settings):
    assert reverse("two_factor:login").startswith(f"/{settings.ADMIN_URL}")
    assert client.get("/account/login/").status_code == 404
