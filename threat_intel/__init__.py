"""
Threat Intelligence Processing Package

A modular threat intelligence monitoring and analysis system.

Modules:
- models: Data models (FeedItem, ValidatedStory, DedupedStory, etc.)
- utils: Utility modules (rate_limiter, cache, http)
- processing: Processing modules (validation, deduplication)
- output: Output generation (markdown, STIX)
"""

__version__ = "2.1.0"

# Import main classes for convenience
from .models import (
    FeedItem,
    ValidatedStory,
    DedupedStory,
    ProcessingContext,
    Checkpoint
)

from .utils.rate_limiter import RateLimiter
from .utils.cache import CacheManager

__all__ = [
    "FeedItem",
    "ValidatedStory",
    "DedupedStory",
    "ProcessingContext",
    "Checkpoint",
    "RateLimiter",
    "CacheManager",
]
