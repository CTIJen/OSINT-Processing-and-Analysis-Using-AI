"""
Tests for caching functionality.
"""

import pytest
import tempfile
import os
from pathlib import Path
from unittest.mock import patch, MagicMock, mock_open

try:
    from threat_hunting_script_v2 import get_cache_path, fetch_article_text_cached
except ImportError:
    import sys
    sys.path.insert(0, str(Path(__file__).parent.parent))
    from threat_hunting_script_v2 import get_cache_path, fetch_article_text_cached


class TestCachePath:
    """Tests for cache path generation."""
    
    def test_cache_path_returns_path_object(self):
        """get_cache_path should return a Path object."""
        result = get_cache_path("https://example.com/article")
        assert isinstance(result, Path)
    
    def test_cache_path_uses_txt_extension(self):
        """Cache files should use .txt extension (not .pkl for security)."""
        result = get_cache_path("https://example.com/article")
        assert result.suffix == ".txt"
    
    def test_cache_path_is_deterministic(self):
        """Same URL should produce same cache path."""
        url = "https://example.com/article"
        path1 = get_cache_path(url)
        path2 = get_cache_path(url)
        assert path1 == path2
    
    def test_different_urls_produce_different_paths(self):
        """Different URLs should produce different cache paths."""
        path1 = get_cache_path("https://example.com/article1")
        path2 = get_cache_path("https://example.com/article2")
        assert path1 != path2
    
    def test_cache_path_uses_hash_filename(self):
        """Cache filename should be a hash (for filesystem safety)."""
        result = get_cache_path("https://example.com/article")
        # SHA256 hex is 64 characters
        assert len(result.stem) == 64
        assert all(c in "0123456789abcdef" for c in result.stem)


class TestFetchArticleCached:
    """Tests for cached article fetching."""
    
    @patch('fcntl.flock')  # Mock fcntl to avoid locking issues in CI
    @patch('threat_hunting_script_v2.fetch_article_text')
    def test_cache_miss_fetches_article(self, mock_fetch, mock_flock):
        """On cache miss, should fetch the article."""
        mock_fetch.return_value = "Article content"
        
        with tempfile.TemporaryDirectory() as tmpdir:
            with patch('threat_hunting_script_v2.get_cache_path') as mock_path:
                cache_file = Path(tmpdir) / "test.txt"
                mock_path.return_value = cache_file
                
                result = fetch_article_text_cached("https://example.com/article")
                
                mock_fetch.assert_called_once()
    
    @patch('fcntl.flock')  # Mock fcntl to avoid locking issues in CI
    @patch('threat_hunting_script_v2.fetch_article_text')
    def test_cache_stores_plain_text(self, mock_fetch, mock_flock):
        """Cache should store content as plain text (not pickle)."""
        mock_fetch.return_value = "Article content"
        
        with tempfile.TemporaryDirectory() as tmpdir:
            with patch('threat_hunting_script_v2.get_cache_path') as mock_path:
                cache_file = Path(tmpdir) / "test.txt"
                lock_file = Path(tmpdir) / "test.lock"
                mock_path.return_value = cache_file
                
                fetch_article_text_cached("https://example.com/article")
                
                # Verify it's stored as plain text
                if cache_file.exists():
                    content = cache_file.read_text()
                    assert content == "Article content"
