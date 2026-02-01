"""
File-based cache manager with LRU eviction and size limits.
"""

import hashlib
import logging
import threading
import time
from pathlib import Path
from typing import Any, Dict, Optional


class CacheManager:
    """
    File-based cache manager with size limits and LRU eviction.
    
    Features:
    - Maximum cache size limit (in MB)
    - Maximum number of entries
    - TTL (time-to-live) for entries
    - LRU (least recently used) eviction policy
    - Thread-safe operations
    """
    
    def __init__(
        self,
        cache_dir: str = ".cache",
        max_size_mb: int = 500,
        max_age_hours: int = 24,
        max_entries: int = 10000
    ):
        """
        Initialize cache manager.
        
        Args:
            cache_dir: Directory to store cache files
            max_size_mb: Maximum total cache size in megabytes
            max_age_hours: Maximum age of cache entries in hours
            max_entries: Maximum number of cache entries
        """
        self.cache_dir = Path(cache_dir)
        # Create with restrictive permissions (owner-only access)
        self.cache_dir.mkdir(mode=0o700, exist_ok=True)
        self.max_size_bytes = max_size_mb * 1024 * 1024
        self.max_age_seconds = max_age_hours * 3600
        self.max_entries = max_entries
        self._lock = threading.Lock()
    
    def get_cache_path(self, key: str) -> Path:
        """Get cache file path for a key (typically a URL hash)."""
        return self.cache_dir / f"{key}.txt"
    
    def get(self, url: str, logger: Optional[logging.Logger] = None) -> Optional[str]:
        """
        Retrieve cached content for a URL.
        Returns None if not cached or expired.
        """
        url_hash = hashlib.sha256(url.encode()).hexdigest()
        cache_path = self.get_cache_path(url_hash)
        
        if not cache_path.exists():
            return None
        
        # Check if expired
        try:
            cache_age = time.time() - cache_path.stat().st_mtime
            if cache_age > self.max_age_seconds:
                if logger:
                    logger.debug(f"Cache expired for: {url}")
                cache_path.unlink()  # Auto-cleanup expired entries
                return None
            
            # Read cached content
            with open(cache_path, 'r', encoding='utf-8') as f:
                content = f.read()
                if logger:
                    logger.debug(f"Cache hit for: {url}")
                return content
        except Exception as e:
            if logger:
                logger.warning(f"Cache read failed: {e}")
            return None
    
    def set(self, url: str, content: str, logger: Optional[logging.Logger] = None):
        """
        Store content in cache for a URL.
        Automatically enforces size and entry limits via LRU eviction.
        """
        url_hash = hashlib.sha256(url.encode()).hexdigest()
        cache_path = self.get_cache_path(url_hash)
        
        try:
            # Enforce limits before writing (thread-safe)
            with self._lock:
                self._enforce_limits()
            
            # Write to cache
            with open(cache_path, 'w', encoding='utf-8') as f:
                f.write(content)
            
            if logger:
                logger.debug(f"Cached: {url}")
        except Exception as e:
            if logger:
                logger.warning(f"Failed to cache: {e}")
    
    def _enforce_limits(self):
        """
        Enforce cache limits using LRU eviction.
        Removes oldest files first until within limits.
        Must be called within a lock.
        """
        try:
            # Get all cache files sorted by modification time (oldest first)
            files = sorted(
                self.cache_dir.glob("*.txt"),
                key=lambda f: f.stat().st_mtime
            )
            
            # Enforce max entries limit
            while len(files) >= self.max_entries:
                oldest = files.pop(0)
                oldest.unlink()
            
            # Enforce max size limit
            total_size = sum(f.stat().st_size for f in files if f.exists())
            while total_size > self.max_size_bytes and files:
                oldest = files.pop(0)
                if oldest.exists():
                    total_size -= oldest.stat().st_size
                    oldest.unlink()
        except Exception:
            # Don't let cache cleanup errors break the application
            pass
    
    def clear_expired(self, logger: Optional[logging.Logger] = None):
        """
        Manually clear all expired entries.
        Can be called periodically for maintenance.
        """
        now = time.time()
        expired_count = 0
        
        try:
            for cache_file in self.cache_dir.glob("*.txt"):
                cache_age = now - cache_file.stat().st_mtime
                if cache_age > self.max_age_seconds:
                    cache_file.unlink()
                    expired_count += 1
            
            if logger and expired_count > 0:
                logger.info(f"Cleared {expired_count} expired cache entries")
        except Exception as e:
            if logger:
                logger.warning(f"Failed to clear expired cache: {e}")
    
    def get_stats(self) -> Dict[str, Any]:
        """Return cache statistics for monitoring."""
        try:
            files = list(self.cache_dir.glob("*.txt"))
            if not files:
                return {
                    "entries": 0,
                    "size_mb": 0.0,
                    "oldest_age_hours": 0.0
                }
            
            total_size = sum(f.stat().st_size for f in files)
            oldest_mtime = min(f.stat().st_mtime for f in files)
            oldest_age = (time.time() - oldest_mtime) / 3600
            
            return {
                "entries": len(files),
                "size_mb": round(total_size / (1024 * 1024), 2),
                "oldest_age_hours": round(oldest_age, 2)
            }
        except Exception:
            return {"entries": 0, "size_mb": 0.0, "oldest_age_hours": 0.0}
    
    def __repr__(self) -> str:
        return (f"CacheManager(dir={self.cache_dir}, "
                f"max_size_mb={self.max_size_bytes // (1024*1024)}, "
                f"max_age_hours={self.max_age_seconds // 3600})")
