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
