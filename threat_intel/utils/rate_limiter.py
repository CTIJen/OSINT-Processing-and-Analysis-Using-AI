"""
Rate limiter for API calls using token bucket algorithm.
"""

import threading
import time


DEFAULT_REQUESTS_PER_MINUTE = 60


class RateLimiter:
    """Thread-safe rate limiter using token bucket algorithm."""
    
    def __init__(self, requests_per_minute: int = DEFAULT_REQUESTS_PER_MINUTE):
        """
        Initialize rate limiter.
        
        Args:
            requests_per_minute: Maximum requests allowed per minute
        """
        self.requests_per_minute = requests_per_minute
        self.min_interval = 60.0 / requests_per_minute
        self._lock = threading.Lock()
        self._last_request_time = 0.0
    
    def acquire(self):
        """
        Block until a request can be made within rate limits.
        Call this before making an API request.
        """
        with self._lock:
            now = time.time()
            time_since_last = now - self._last_request_time
            
            if time_since_last < self.min_interval:
                sleep_time = self.min_interval - time_since_last
                time.sleep(sleep_time)
            
            self._last_request_time = time.time()
    
    def __repr__(self) -> str:
        return f"RateLimiter(requests_per_minute={self.requests_per_minute})"
