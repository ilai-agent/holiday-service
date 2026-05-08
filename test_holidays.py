import pytest
from fastapi.testclient import TestClient
from main import app

client = TestClient(app)


def test_israel_public_holidays_only():
    """IL holidays come back in Hebrew. Verify Passover present, Lag B'Omer absent."""
    response = client.get("/api/holidays?year=2026&country=IL")
    assert response.status_code == 200
    data = response.json()
    holiday_names = [h["name"] for h in data]
    assert any("פסח" in name for name in holiday_names)
    assert not any("ל\"ג בעומר" in name or "Lag B'Omer" in name for name in holiday_names)


def test_us_observed_holidays():
    """In 2026, July 4th is Saturday — observed Friday July 3rd."""
    response = client.get("/api/holidays?year=2026&country=US")
    assert response.status_code == 200
    data = response.json()
    observed = next((h for h in data if h["name"] == "Independence Day (observed)"), None)
    assert observed is not None
    assert observed["date"] == "2026-07-03"


def test_europe_regional_differences():
    res_bavaria = client.get("/api/holidays?year=2026&country=DE&subdiv=BY")
    bavaria_holidays = [h["name"] for h in res_bavaria.json()]
    assert any("Heilige Drei Könige" in name for name in bavaria_holidays)

    res_berlin = client.get("/api/holidays?year=2026&country=DE&subdiv=BE")
    berlin_holidays = [h["name"] for h in res_berlin.json()]
    assert not any("Heilige Drei Könige" in name for name in berlin_holidays)


def test_unsupported_country():
    response = client.get("/api/holidays?year=2026&country=ZZ")
    assert response.status_code == 400


def test_date_range_filters_inclusive():
    """Range query: only holidays inside [from_date, to_date] are returned."""
    response = client.get(
        "/api/holidays?country=US&from_date=2026-07-01&to_date=2026-07-31"
    )
    assert response.status_code == 200
    data = response.json()
    assert len(data) >= 1
    for h in data:
        assert "2026-07-01" <= h["date"] <= "2026-07-31"
    # Independence Day (observed) on 2026-07-03 must be in the July range
    assert any(h["date"] == "2026-07-03" for h in data)


def test_date_range_spans_multiple_years():
    """Range can cross calendar years — both years' holidays returned."""
    response = client.get(
        "/api/holidays?country=US&from_date=2025-12-20&to_date=2026-01-10"
    )
    assert response.status_code == 200
    data = response.json()
    dates = [h["date"] for h in data]
    assert any(d.startswith("2025-12") for d in dates)  # Christmas 2025
    assert any(d.startswith("2026-01") for d in dates)  # New Year 2026


def test_missing_year_and_range_returns_400():
    response = client.get("/api/holidays?country=IL")
    assert response.status_code == 400


def test_partial_range_returns_400():
    response = client.get("/api/holidays?country=IL&from_date=2026-01-01")
    assert response.status_code == 400


def test_inverted_range_returns_400():
    response = client.get(
        "/api/holidays?country=IL&from_date=2026-12-31&to_date=2026-01-01"
    )
    assert response.status_code == 400
