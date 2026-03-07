"""Tests for chromadb_tool."""

import os
import sys
import tempfile
import pytest
from unittest.mock import patch, MagicMock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def test_collections_defined():
    from tools.chromadb_tool import COLLECTIONS
    assert "designs" in COLLECTIONS
    assert "references" in COLLECTIONS
    assert "prompts" in COLLECTIONS


def test_store_and_search(tmp_path):
    """Test store + search with a real ChromaDB instance."""
    try:
        import chromadb
    except ImportError:
        pytest.skip("chromadb not installed")

    with patch("tools.chromadb_tool.config") as mock_config:
        mock_config.chromadb_path = str(tmp_path)
        from tools.chromadb_tool import store_design, search_similar

        scene = {
            "name": "Test Lamp",
            "description": "A minimalist desk lamp",
            "parts": [{"name": "base", "shape": "cylinder"}],
        }
        doc_id = store_design(scene, description="minimalist desk lamp")
        assert isinstance(doc_id, str)
        assert len(doc_id) == 16

        results = search_similar("desk lamp", n_results=3)
        assert len(results) >= 1
        assert results[0]["description"] == "minimalist desk lamp"


def test_store_design_uses_scene_description(tmp_path):
    """If no description provided, falls back to scene description."""
    try:
        import chromadb
    except ImportError:
        pytest.skip("chromadb not installed")

    with patch("tools.chromadb_tool.config") as mock_config:
        mock_config.chromadb_path = str(tmp_path)
        from tools.chromadb_tool import store_design, search_similar

        scene = {"name": "Chair", "description": "ergonomic office chair", "parts": []}
        store_design(scene)
        results = search_similar("office chair")
        assert len(results) >= 1


def test_list_collections(tmp_path):
    try:
        import chromadb
    except ImportError:
        pytest.skip("chromadb not installed")

    with patch("tools.chromadb_tool.config") as mock_config:
        mock_config.chromadb_path = str(tmp_path)
        from tools.chromadb_tool import list_collections
        result = list_collections()
        assert "designs" in result
        assert "references" in result
        assert "prompts" in result
        assert "count" in result["designs"]


def test_clear_collection(tmp_path):
    try:
        import chromadb
    except ImportError:
        pytest.skip("chromadb not installed")

    with patch("tools.chromadb_tool.config") as mock_config:
        mock_config.chromadb_path = str(tmp_path)
        from tools.chromadb_tool import store_design, clear_collection

        store_design({"name": "X", "parts": []}, description="test")
        count = clear_collection("designs")
        assert count >= 1


def test_no_chromadb_raises():
    """Test that missing chromadb raises RuntimeError."""
    import tools.chromadb_tool as mod
    original = mod.HAS_CHROMA
    mod.HAS_CHROMA = False
    try:
        with pytest.raises(RuntimeError, match="chromadb not installed"):
            mod._get_client()
    finally:
        mod.HAS_CHROMA = original
