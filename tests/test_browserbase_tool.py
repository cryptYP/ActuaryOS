"""Tests for browserbase_tool."""

import os
import sys
import pytest
from unittest.mock import patch, MagicMock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def test_no_browserbase_raises():
    """Missing browserbase package raises RuntimeError."""
    import tools.browserbase_tool as mod
    original = mod.HAS_BROWSERBASE
    mod.HAS_BROWSERBASE = False
    try:
        with pytest.raises(RuntimeError, match="browserbase not installed"):
            mod._get_client()
    finally:
        mod.HAS_BROWSERBASE = original


def test_no_api_key_raises():
    """Missing API key raises RuntimeError."""
    import tools.browserbase_tool as mod
    if not mod.HAS_BROWSERBASE:
        pytest.skip("browserbase not installed")

    with patch.object(mod, "config") as mock_config:
        mock_config.browserbase_api_key = ""
        with pytest.raises(RuntimeError, match="BROWSERBASE_API_KEY not set"):
            mod._get_client()


def test_invalid_source_raises():
    from tools.browserbase_tool import scrape_design_inspiration
    with patch("tools.browserbase_tool._get_client") as mock:
        with pytest.raises(ValueError, match="Unknown source"):
            scrape_design_inspiration("lamp", source="invalid_site")


def test_scrape_page_structure():
    """Test scrape_page returns expected structure (mocked)."""
    from tools.browserbase_tool import scrape_page

    mock_page = MagicMock()
    mock_page.title.return_value = "Test Page"
    mock_page.inner_text.return_value = "Page content"
    mock_page.query_selector_all.return_value = []

    mock_browser = MagicMock()
    mock_browser.new_page.return_value = mock_page

    mock_session = MagicMock()
    mock_session.connect.return_value = mock_browser

    mock_client = MagicMock()
    mock_client.sessions.create.return_value = mock_session

    with patch("tools.browserbase_tool._get_client", return_value=mock_client):
        result = scrape_page("https://example.com")
        assert result["url"] == "https://example.com"
        assert result["title"] == "Test Page"
        assert "images" in result
        assert "selected" in result


def test_scrape_page_with_selectors():
    """Test scrape_page extracts CSS selectors."""
    from tools.browserbase_tool import scrape_page

    mock_el = MagicMock()
    mock_el.inner_text.return_value = "Selected text"

    mock_page = MagicMock()
    mock_page.title.return_value = "Test"
    mock_page.inner_text.return_value = "Body"
    mock_page.query_selector_all.side_effect = lambda sel: [mock_el] if sel == ".product" else []

    mock_browser = MagicMock()
    mock_browser.new_page.return_value = mock_page

    mock_session = MagicMock()
    mock_session.connect.return_value = mock_browser

    mock_client = MagicMock()
    mock_client.sessions.create.return_value = mock_session

    with patch("tools.browserbase_tool._get_client", return_value=mock_client):
        result = scrape_page("https://example.com", selectors=[".product"])
        assert ".product" in result["selected"]
        assert result["selected"][".product"] == ["Selected text"]
