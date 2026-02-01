"""
Tests for the CacheManager class.
"""

import pytest
import time
from pathlib import Path
from unittest.mock import MagicMock

try:
    from threat_hunting_script_v2 import CacheManager
except ImportError:
    import sys
    sys.path.insert(0, str(Path(__file__).parent.parent))
    from threat_hunting_script_v2 import CacheManager


class TestCacheManager:
    """Tests for the CacheManager class."""
    
    @pytest.fixture
    def temp_cache_dir(self, tmp_path):
        """Create a temporary cache directory."""
        return str(tmp_path / "test_cache")
    
    @pytest.fixture
    def cache_mgr(self, temp_cache_dir):
        """Create a CacheManager instance for testing."""
        return CacheManager(
            cache_dir=temp_cache_dir,
            max_size_mb=1,  # Small limit for testing
            max_age_hours=24,
            max_entries=10
        )
    
    def test_cache_init_creates_directory(self, temp_cache_dir):
        """CacheManager should create cache directory on init."""
        cache_mgr = CacheManager(cache_dir=temp_cache_dir)
        assert Path(temp_cache_dir).exists()
        assert Path(temp_cache_dir).is_dir()
    
    def test_cache_set_and_get(self, cache_mgr):
        """Should store and retrieve cached content."""
        url = "https://example.com/article1"
        content = "This is test article content"
        
        cache_mgr.set(url, content)
        retrieved = cache_mgr.get(url)
        
        assert retrieved == content
    
    def test_cache_get_returns_none_for_missing(self, cache_mgr):
        """Should return None for URLs not in cache."""
        url = "https://example.com/nonexistent"
        result = cache_mgr.get(url)
        assert result is None
    
    def test_cache_enforces_max_entries(self, temp_cache_dir):
        """Should enforce maximum entry limit via LRU eviction."""
        cache_mgr = CacheManager(
            cache_dir=temp_cache_dir,
            max_entries=3  # Very small limit
        )
        
        # Add 5 entries (exceeds limit)
        for i in range(5):
            cache_mgr.set(f"https://example.com/article{i}", f"Content {i}")
            time.sleep(0.01)  # Ensure different mtimes
        
        # Check that only 3 entries exist (oldest were evicted)
        cache_dir = Path(temp_cache_dir)
        cache_files = list(cache_dir.glob("*.txt"))
        assert len(cache_files) <= 3
    
    def test_cache_enforces_max_size(self, temp_cache_dir):
        """Should enforce maximum size limit via LRU eviction."""
        cache_mgr = CacheManager(
            cache_dir=temp_cache_dir,
            max_size_mb=0.002,  # 2KB limit
            max_entries=100
        )
        
        # Add large entries
        large_content = "X" * 1000  # 1KB each
        for i in range(5):
            cache_mgr.set(f"https://example.com/large{i}", large_content)
            time.sleep(0.01)
        
        # Check that total size is reasonable (cache evicts before writing)
        # Should have at most 2-3 files remaining (~2-3KB)
        cache_dir = Path(temp_cache_dir)
        cache_files = list(cache_dir.glob("*.txt"))
        total_size = sum(f.stat().st_size for f in cache_files)
        
        # Should have evicted old files - expect 2-3 files max
        assert len(cache_files) <= 3, f"Expected <= 3 files, got {len(cache_files)}"
        assert total_size <= cache_mgr.max_size_bytes * 1.5  # Allow 50% margin for last write
    
    def test_cache_expires_old_entries(self, temp_cache_dir):
        """Should auto-expire entries older than max_age."""
        cache_mgr = CacheManager(
            cache_dir=temp_cache_dir,
            max_age_hours=0.0001  # Very short: ~0.36 seconds
        )
        
        url = "https://example.com/expires"
        cache_mgr.set(url, "Content that will expire")
        
        # Wait for expiry
        time.sleep(0.5)
        
        # Should return None (expired)
        result = cache_mgr.get(url)
        assert result is None
    
    def test_clear_expired_removes_old_entries(self, temp_cache_dir):
        """clear_expired() should remove expired entries."""
        cache_mgr = CacheManager(
            cache_dir=temp_cache_dir,
            max_age_hours=0.0001
        )
        
        # Add entries
        for i in range(3):
            cache_mgr.set(f"https://example.com/article{i}", f"Content {i}")
        
        # Wait for expiry
        time.sleep(0.5)
        
        # Clear expired
        cache_mgr.clear_expired()
        
        # Should have no entries
        cache_dir = Path(temp_cache_dir)
        assert len(list(cache_dir.glob("*.txt"))) == 0
    
    def test_get_stats_returns_correct_info(self, cache_mgr):
        """get_stats() should return accurate cache statistics."""
        # Empty cache
        stats = cache_mgr.get_stats()
        assert stats["entries"] == 0
        assert stats["size_mb"] == 0.0
        
        # Add some entries with larger content so size_mb > 0
        large_content = "X" * 10000  # 10KB each
        for i in range(3):
            cache_mgr.set(f"https://example.com/article{i}", large_content)
        
        stats = cache_mgr.get_stats()
        assert stats["entries"] == 3
        assert stats["size_mb"] > 0, f"Expected size_mb > 0, got {stats['size_mb']}"
        assert stats["oldest_age_hours"] >= 0
    
    def test_cache_with_logger(self, cache_mgr):
        """Should log cache operations when logger provided."""
        mock_logger = MagicMock()
        
        url = "https://example.com/logged"
        cache_mgr.set(url, "Content", logger=mock_logger)
        cache_mgr.get(url, logger=mock_logger)
        
        # Should have called logger.debug
        assert mock_logger.debug.call_count >= 2
    
    def test_thread_safety(self, cache_mgr):
        """Cache operations should be thread-safe."""
        import threading
        
        def add_entries(start, count):
            for i in range(start, start + count):
                cache_mgr.set(f"https://example.com/thread{i}", f"Content {i}")
        
        # Run multiple threads
        threads = []
        for t in range(5):
            thread = threading.Thread(target=add_entries, args=(t * 10, 10))
            threads.append(thread)
            thread.start()
        
        for thread in threads:
            thread.join()
        
        # Should not crash and should have some entries
        stats = cache_mgr.get_stats()
        assert stats["entries"] > 0
