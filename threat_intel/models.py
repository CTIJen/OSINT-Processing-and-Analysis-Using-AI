"""
Data models for threat intelligence processing.

This module contains dataclasses representing:
- Feed items from RSS/Atom feeds
- Validated threat intelligence stories
- Deduplicated story clusters
- Processing context for dependency injection
- Checkpoints for recovery
"""

import dataclasses
import datetime as dt
import hashlib
import json
import logging
from pathlib import Path
from typing import Any, Dict, List, Optional

from .utils.rate_limiter import RateLimiter
from .utils.cache import CacheManager

DEFAULT_USER_AGENT = "Mozilla/5.0 (compatible; ThreatIntelHunter/1.0)"


@dataclasses.dataclass
class FeedItem:
    """Raw item from an RSS/Atom feed."""
    feed_name: str
    title: str
    link: str
    published: Optional[dt.datetime]
    summary: str
    full_text_included: bool = False
    
    def stable_id(self) -> str:
        """Generate a stable, unique ID based on link and title."""
        h = hashlib.sha256()
        h.update((self.link or "").encode("utf-8"))
        h.update(b"|")
        h.update((self.title or "").encode("utf-8"))
        return h.hexdigest()[:16]


@dataclasses.dataclass
class ValidatedStory:
    """A threat intelligence story validated by AI."""
    # From feed item
    id: str
    feed_name: str
    title: str
    link: str
    published: Optional[str]  # ISO string
    
    # From AI validation
    is_substantive: bool
    actor: Optional[str]
    why_relevant: Optional[str]
    ttps: List[str]
    hunting_guidance: List[str]
    confidence: float
    notes: Optional[str] = None


@dataclasses.dataclass
class DedupedStory:
    """A cluster of related stories after deduplication."""
    cluster_title: str
    actor: Optional[str]
    campaign_summary: str
    ttps: List[str]
    hunting_guidance: List[str]
    sources: List[Dict[str, str]]
    confidence: float


@dataclasses.dataclass
class ProcessingContext:
    """
    Encapsulates dependencies for processing operations.
    Enables dependency injection and easier testing.
    """
    rate_limiter: Optional[RateLimiter] = None
    cache_manager: Optional[CacheManager] = None
    user_agent: str = DEFAULT_USER_AGENT
    logger: Optional[logging.Logger] = None
    
    @classmethod
    def from_config(
        cls,
        cfg: Dict[str, Any],
        logger: Optional[logging.Logger] = None,
        disable_cache: bool = False
    ) -> 'ProcessingContext':
        """Create ProcessingContext from configuration dictionary."""
        # Rate limiter
        rate_limit = cfg.get("openai", {}).get("requests_per_minute", 60)
        rate_limiter = RateLimiter(rate_limit)
        
        # User agent
        user_agent = cfg.get("http", {}).get("user_agent", DEFAULT_USER_AGENT)
        
        # Cache manager
        cache_manager = None
        if not disable_cache:
            cache_config = cfg.get("cache", {})
            cache_dir = cache_config.get("directory", ".cache")
            cache_max_size_mb = cache_config.get("max_size_mb", 500)
            cache_max_age_hours = cache_config.get("max_age_hours", 24)
            cache_max_entries = cache_config.get("max_entries", 10000)
            cache_manager = CacheManager(
                cache_dir, cache_max_size_mb, cache_max_age_hours, cache_max_entries
            )
        
        return cls(
            rate_limiter=rate_limiter,
            cache_manager=cache_manager,
            user_agent=user_agent,
            logger=logger
        )


@dataclasses.dataclass
class Checkpoint:
    """
    Checkpoint for resuming interrupted processing runs.
    Saves incremental progress to avoid re-processing on failure.
    """
    timestamp: str
    stage: str  # "feeds", "validation", "deduplication", "complete"
    feeds_fetched: List[Dict[str, Any]]
    validated_stories: List[Dict[str, Any]]
    deduped_clusters: List[Dict[str, Any]]
    config_snapshot: Dict[str, Any]
    
    def save(self, path: Path):
        """Save checkpoint to disk with restrictive permissions."""
        path.parent.mkdir(parents=True, mode=0o700, exist_ok=True)
        with open(path, 'w', encoding='utf-8') as f:
            json.dump(dataclasses.asdict(self), f, indent=2)
        # Set restrictive permissions (owner read/write only)
        path.chmod(0o600)
    
    @classmethod
    def load(cls, path: Path) -> Optional['Checkpoint']:
        """Load checkpoint from disk."""
        if not path.exists():
            return None
        try:
            with open(path, 'r', encoding='utf-8') as f:
                data = json.load(f)
                return cls(**data)
        except Exception:
            return None
    
    @classmethod
    def create_initial(cls, config: Dict[str, Any]) -> 'Checkpoint':
        """Create initial checkpoint before processing starts."""
        return cls(
            timestamp=dt.datetime.now(dt.timezone.utc).isoformat(),
            stage="start",
            feeds_fetched=[],
            validated_stories=[],
            deduped_clusters=[],
            config_snapshot=config
        )
