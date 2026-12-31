import pytest


@pytest.fixture(autouse=True)
def isolated(monkeypatch, tmp_path):
    """Every test gets the offline model, sample weather and its own empty database."""
    monkeypatch.setenv("LLM_PROVIDER", "offline")
    monkeypatch.setenv("WEATHER_MODE", "sample")
    monkeypatch.setenv("HELPDESK_DB", str(tmp_path / "test.db"))
