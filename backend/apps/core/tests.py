def test_health_check_works_without_database(client):
    # No django_db mark: pytest-django fails the test if the view runs a query.
    assert client.get("/health/").status_code == 200
