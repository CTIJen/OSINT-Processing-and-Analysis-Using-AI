#!/usr/bin/env python3
"""
threat_hunting_script_v2.py

Enhanced version with:
- Proper logging instead of print statements
- Robust error handling with retry logic
- Concurrent processing for better performance
- Caching to avoid redundant requests
- Progress tracking with tqdm
- Better configuration validation
- Command-line options for flexibility
- Rate limiting for OpenAI API
- Statistics and metrics tracking

Environment:
 export OPENAI_API_KEY="..."
Usage:
 python threat_hunting_script_v2.py --config config.yaml
"""

from __future__ import annotations
from dotenv import load_dotenv
load_dotenv()

import argparse
import dataclasses
import datetime as dt
import fcntl
import hashlib
import html
import json
import logging
import os
# pickle removed - using plain text for cache to avoid RCE risk
import re
import requests
import sys
import threading
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import feedparser
import trafilatura
import yaml
from dateutil import parser as date_parser
from openai import OpenAI
from tenacity import retry, stop_after_attempt, wait_exponential, retry_if_exception_type
from tqdm import tqdm
import uuid

# STIX 2.1 support
try:
    from stix2 import Bundle, ThreatActor, AttackPattern, Report, Relationship, ExternalReference
    STIX_AVAILABLE = True
except ImportError:
    STIX_AVAILABLE = False


# ----------------------------
# Constants - Prompt size limits
# ----------------------------
MAX_ARTICLE_TEXT_CHARS = 12000
MAX_SUMMARY_CHARS = 1500
MAX_DEDUP_PAYLOAD_CHARS = 22000
DEDUP_BATCH_SIZE = 15  # Max stories per dedup batch to avoid truncation
DEFAULT_REQUESTS_PER_MINUTE = 60  # Default OpenAI rate limit
DEFAULT_USER_AGENT = "Mozilla/5.0 (compatible; ThreatIntelHunter/1.0)"

# Configurable user agent (set in main())
_user_agent: str = DEFAULT_USER_AGENT


def get_user_agent() -> str:
    """Get the configured user agent string."""
    return _user_agent


def set_user_agent(user_agent: str):
    """Set the user agent string."""
    global _user_agent
    _user_agent = user_agent


# ----------------------------
# Rate Limiter
# ----------------------------
class RateLimiter:
    """Thread-safe rate limiter using token bucket algorithm."""
    
    def __init__(self, requests_per_minute: int = DEFAULT_REQUESTS_PER_MINUTE):
        self.requests_per_minute = requests_per_minute
        self.min_interval = 60.0 / requests_per_minute
        self._lock = threading.Lock()
        self._last_request_time = 0.0
    
    def acquire(self):
        """Block until a request can be made within rate limits."""
        with self._lock:
            now = time.time()
            time_since_last = now - self._last_request_time
            
            if time_since_last < self.min_interval:
                sleep_time = self.min_interval - time_since_last
                time.sleep(sleep_time)
            
            self._last_request_time = time.time()


# Global rate limiter instance (will be configured in main)
_rate_limiter: Optional[RateLimiter] = None


def get_rate_limiter() -> Optional[RateLimiter]:
    """Get the global rate limiter instance."""
    return _rate_limiter


def set_rate_limiter(requests_per_minute: int):
    """Set the global rate limiter with specified rate."""
    global _rate_limiter
    _rate_limiter = RateLimiter(requests_per_minute)


# ----------------------------
# Cache Manager with LRU Eviction
# ----------------------------
class CacheManager:
    """
    File-based cache manager with size limits and LRU eviction.
    
    Features:
    - Maximum cache size limit (in MB)
    - Maximum number of entries
    - TTL (time-to-live) for entries
    - LRU (least recently used) eviction policy
    - Thread-safe operations with file locking
    """
    
    def __init__(
        self,
        cache_dir: str = ".cache",
        max_size_mb: int = 500,
        max_age_hours: int = 24,
        max_entries: int = 10000
    ):
        self.cache_dir = Path(cache_dir)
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


# Global cache manager (initialized in main)
_cache_manager: Optional[CacheManager] = None


def get_cache_manager() -> Optional[CacheManager]:
    """Get the global cache manager (if configured)."""
    return _cache_manager


def set_cache_manager(cache_dir: str = ".cache", max_size_mb: int = 500, 
                       max_age_hours: int = 24, max_entries: int = 10000):
    """Set the global cache manager with specified settings."""
    global _cache_manager
    _cache_manager = CacheManager(cache_dir, max_size_mb, max_age_hours, max_entries)


# ----------------------------
# Processing Context (Dependency Injection)
# ----------------------------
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
        rate_limit = cfg.get("openai", {}).get("requests_per_minute", DEFAULT_REQUESTS_PER_MINUTE)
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


# ----------------------------
# Data models
# ----------------------------

@dataclasses.dataclass
class FeedItem:
    feed_name: str
    title: str
    link: str
    published: Optional[dt.datetime]
    summary: str
    full_text_included: bool = False  # If True, summary contains full article text

    def stable_id(self) -> str:
        h = hashlib.sha256()
        h.update((self.link or "").encode("utf-8"))
        h.update(b"|")
        h.update((self.title or "").encode("utf-8"))
        return h.hexdigest()[:16]


@dataclasses.dataclass
class ValidatedStory:
    # From item
    id: str
    feed_name: str
    title: str
    link: str
    published: Optional[str]  # ISO string for portability

    # From model
    is_substantive: bool
    actor: Optional[str]
    why_relevant: Optional[str]
    ttps: List[str]
    hunting_guidance: List[str]
    confidence: float

    # Helpful for analyst review
    notes: Optional[str] = None


@dataclasses.dataclass
class DedupedStory:
    cluster_title: str
    actor: Optional[str]
    campaign_summary: str
    ttps: List[str]
    hunting_guidance: List[str]
    sources: List[Dict[str, str]]  # title/link/feed/published
    confidence: float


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
        """Save checkpoint to disk."""
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, 'w', encoding='utf-8') as f:
            json.dump(dataclasses.asdict(self), f, indent=2)
        # Set restrictive permissions (owner read/write only)
        os.chmod(path, 0o600)
    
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


# ----------------------------
# Configuration Validation
# ----------------------------

def validate_config(cfg: Dict[str, Any]) -> Tuple[List[str], List[str]]:
    """Validate configuration and return tuple of (errors, warnings)."""
    errors = []
    warnings = []
    
    # Validate threat_actors
    threat_actors = cfg.get("threat_actors", [])
    if not threat_actors:
        errors.append("No threat_actors configured")
    else:
        # Check for empty strings or non-string values
        valid_actors = []
        for i, actor in enumerate(threat_actors):
            if not isinstance(actor, str):
                errors.append(f"threat_actors[{i}] must be a string, got {type(actor).__name__}")
            elif not actor.strip():
                warnings.append(f"threat_actors[{i}] is empty or whitespace-only")
            else:
                valid_actors.append(actor)
        
        if not valid_actors and threat_actors:
            errors.append("All threat_actors are empty or invalid")
    
    # Validate feeds
    feeds = cfg.get("feeds", [])
    if not feeds:
        errors.append("No feeds configured")
    else:
        valid_feeds = 0
        for i, feed in enumerate(feeds):
            if not isinstance(feed, dict):
                errors.append(f"feeds[{i}] must be an object")
                continue
            
            if not feed.get("url"):
                errors.append(f"Feed missing URL: {feed.get('name', f'feeds[{i}]')}")
            elif not feed.get("url", "").startswith(("http://", "https://")):
                warnings.append(f"Feed URL may be invalid: {feed.get('name', f'feeds[{i}]')}")
            else:
                valid_feeds += 1
        
        if valid_feeds == 0 and feeds:
            errors.append("No valid feeds configured (all missing URLs)")
    
    # Validate window_hours
    window_hours = cfg.get("window_hours", 24)
    if not isinstance(window_hours, (int, float)):
        errors.append("window_hours must be a number")
    elif window_hours <= 0:
        errors.append("window_hours must be positive")
    elif window_hours > 8760:  # More than a year
        warnings.append(f"window_hours is very large ({window_hours}h = {window_hours/24:.1f} days)")
        
    # Validate OpenAI config
    openai_cfg = cfg.get("openai", {})
    if not openai_cfg.get("model"):
        errors.append("OpenAI model not specified")
    
    max_tokens = openai_cfg.get("max_output_tokens")
    if max_tokens is not None:
        if not isinstance(max_tokens, int):
            errors.append("openai.max_output_tokens must be an integer")
        elif max_tokens <= 0:
            errors.append("openai.max_output_tokens must be positive")
            
    return errors, warnings


# ----------------------------
# Helpers
# ----------------------------

def setup_logging(out_dir: str, day: str, verbose: bool = False) -> logging.Logger:
    """Setup logging with file and console handlers."""
    log_level = logging.DEBUG if verbose else logging.INFO
    
    # Create logger
    logger = logging.getLogger("threat_hunter")
    logger.setLevel(log_level)
    logger.handlers.clear()
    
    # File handler
    Path(out_dir).mkdir(parents=True, exist_ok=True)
    log_file = Path(out_dir) / f"threat_hunt_{day}.log"
    file_handler = logging.FileHandler(log_file)
    file_handler.setLevel(logging.DEBUG)
    file_formatter = logging.Formatter(
        '%(asctime)s - %(levelname)s - %(message)s',
        datefmt='%Y-%m-%d %H:%M:%S'
    )
    file_handler.setFormatter(file_formatter)
    
    # Console handler
    console_handler = logging.StreamHandler()
    console_handler.setLevel(log_level)
    console_formatter = logging.Formatter('%(levelname)s - %(message)s')
    console_handler.setFormatter(console_formatter)
    
    logger.addHandler(file_handler)
    logger.addHandler(console_handler)
    
    return logger


def utcnow() -> dt.datetime:
    return dt.datetime.now(dt.timezone.utc)


def parse_dt_maybe(value: Any) -> Optional[dt.datetime]:
    if not value:
        return None
    try:
        # feedparser sometimes gives struct_time
        if hasattr(value, "tm_year"):
            return dt.datetime(
                value.tm_year, value.tm_mon, value.tm_mday,
                value.tm_hour, value.tm_min, value.tm_sec,
                tzinfo=dt.timezone.utc
            )
        # else string
        d = date_parser.parse(str(value))
        if d.tzinfo is None:
            d = d.replace(tzinfo=dt.timezone.utc)
        return d.astimezone(dt.timezone.utc)
    except Exception:
        return None


def load_config(path: str) -> Dict[str, Any]:
    with open(path, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)  # type: ignore[no-any-return]


def norm_lower(s: str) -> str:
    return (s or "").lower()


def get_by_path(data: Any, path: str) -> Any:
    """Fetch a nested value by dotted path (e.g., "items.0.title")."""
    if not path:
        return None
    cur: Any = data
    for part in path.split("."):
        if isinstance(cur, list):
            try:
                idx = int(part)
            except ValueError:
                return None
            if idx < 0 or idx >= len(cur):
                return None
            cur = cur[idx]
        elif isinstance(cur, dict):
            cur = cur.get(part)
        else:
            return None
    return cur


def contains_any(haystack: str, needles: List[str]) -> bool:
    hs = norm_lower(haystack)
    return any(norm_lower(n) in hs for n in needles if n)


def starts_with_any(s: str, prefixes: List[str]) -> bool:
    sl = norm_lower(s)
    return any(sl.startswith(norm_lower(p)) for p in prefixes if p)


def strip_html(text: str) -> str:
    # Cheap & safe: unescape then remove tags
    t = html.unescape(text or "")
    return re.sub(r"<[^>]+>", " ", t).strip()


def ensure_dir(path: str) -> None:
    os.makedirs(path, exist_ok=True)


# ----------------------------
# Caching
# ----------------------------

def get_cache_path(url: str, cache_dir: str = ".cache") -> Path:
    """Get cache file path for a URL."""
    Path(cache_dir).mkdir(exist_ok=True)
    url_hash = hashlib.sha256(url.encode()).hexdigest()
    return Path(cache_dir) / f"{url_hash}.txt"


def fetch_article_text_cached(
    url: str, 
    timeout_sec: int = 25,
    cache_hours: int = 24,
    logger: Optional[logging.Logger] = None,
    headers_extra: Optional[Dict[str, str]] = None
) -> str:
    """
    Fetch article with caching using the global CacheManager.
    Falls back to direct fetch if cache is not configured.
    """
    cache_mgr = get_cache_manager()
    
    # Try to get from cache if available
    if cache_mgr:
        cached_content = cache_mgr.get(url, logger)
        if cached_content is not None:
            return cached_content
    
    # Fetch fresh content
    text = fetch_article_text(url, timeout_sec, logger, headers_extra)
    
    # Save to cache if available and content is not empty
    if cache_mgr and text:
        cache_mgr.set(url, text, logger)
    
    return text


@retry(
    stop=stop_after_attempt(3),
    wait=wait_exponential(min=1, max=10),
    retry=retry_if_exception_type(requests.exceptions.RequestException)
)
def fetch_article_text(
    url: str, 
    timeout_sec: int = 25,
    logger: Optional[logging.Logger] = None,
    headers_extra: Optional[Dict[str, str]] = None
) -> str:
    """Fetch article text with retry logic."""
    headers = {
        "User-Agent": get_user_agent()
    }
    if headers_extra:
        headers.update(headers_extra)
    try:
        # SSL certificate verification enabled by default (verify=True)
        r = requests.get(url, headers=headers, timeout=timeout_sec)
        r.raise_for_status()
        html_text = r.text

        extracted = trafilatura.extract(html_text, include_comments=False, include_tables=False)
        return (extracted or "").strip()
    except requests.exceptions.RequestException as e:
        if logger:
            logger.error(f"Failed to fetch article {url}: {e}")
        raise
    except Exception as e:
        if logger:
            logger.error(f"Unexpected error fetching article {url}: {e}")
        return ""


# ----------------------------
# OpenAI calls with error handling
# ----------------------------

def openai_validate_story(
    client: OpenAI,
    model: str,
    max_output_tokens: int,
    threat_actors: List[str],
    item: FeedItem,
    article_text: str,
    logger: Optional[logging.Logger] = None,
) -> Optional[ValidatedStory]:
    """
    Validate story with proper error handling.
    Returns None if validation fails.
    """
    schema = {
        "type": "object",
        "additionalProperties": False,
        "properties": {
            "is_substantive": {"type": "boolean"},
            "actor": {"type": ["string", "null"], "enum": threat_actors + [None]},
            "why_relevant": {"type": ["string", "null"]},
            "ttps": {"type": "array", "items": {"type": "string"}, "maxItems": 12},
            "hunting_guidance": {"type": "array", "items": {"type": "string"}, "maxItems": 12},
            "confidence": {"type": "number", "minimum": 0, "maximum": 1},
            "notes": {"type": ["string", "null"]},
        },
        "required": ["is_substantive", "actor", "why_relevant", "ttps", "hunting_guidance", "confidence", "notes"],
    }

    published_iso = item.published.astimezone(dt.timezone.utc).isoformat() if item.published else None

    prompt = f"""
You are assisting a cyber threat intelligence team triaging daily news for threat hunting.

Task:
1) Determine whether this article is SUBSTANTIVELY about one of the specified threat actors' activity/campaign/TTPs.
  - If the actor is only mentioned in passing (e.g., a list of examples), set is_substantive=false.
2) If substantive, extract key TTPs stated or strongly implied by the article (max 5 bullets).
3) Provide practical hunting guidance tied to those TTPs (max 5 bullets). Keep it specific, actionable, and SOC-friendly.

Only select actor from this exact list:
{threat_actors}

Article metadata:
Title: {item.title}
Feed: {item.feed_name}
Link: {item.link}
Published (if known): {published_iso}

Content (may be partial):
Summary: {strip_html(item.summary)[:MAX_SUMMARY_CHARS]}

Extracted article text:
{article_text[:MAX_ARTICLE_TEXT_CHARS]}
""".strip()

    try:
        # Apply rate limiting if configured
        limiter = get_rate_limiter()
        if limiter:
            limiter.acquire()
        
        resp = client.chat.completions.create(
            model=model,
            messages=[
                {"role": "system", "content": "You are a cybersecurity threat intelligence analyst."},
                {"role": "user", "content": prompt}
            ],
            max_tokens=max_output_tokens,
            timeout=120,  # 2 minute timeout to prevent hanging
            response_format={
                "type": "json_schema",
                "json_schema": {
                    "name": "validated_story",
                    "schema": schema,
                    "strict": True,
                }
            },
        )

        content = resp.choices[0].message.content
        if content is None:
            raise ValueError("OpenAI returned empty response content")
        data = json.loads(content)

        return ValidatedStory(
            id=item.stable_id(),
            feed_name=item.feed_name,
            title=item.title,
            link=item.link,
            published=published_iso,
            is_substantive=bool(data["is_substantive"]),
            actor=data["actor"],
            why_relevant=data["why_relevant"],
            ttps=list(data["ttps"] or []),
            hunting_guidance=list(data["hunting_guidance"] or []),
            confidence=float(data["confidence"]),
            notes=data["notes"],
        )
    
    except json.JSONDecodeError as e:
        if logger:
            logger.error(f"Failed to parse OpenAI response for {item.title}: {e}")
        return None
    except Exception as e:
        if logger:
            logger.error(f"OpenAI API error for {item.title}: {e}")
        return None


def _dedup_single_batch(
    client: OpenAI,
    model: str,
    max_output_tokens: int,
    batch: List[ValidatedStory],
    schema: dict,
    logger: Optional[logging.Logger] = None,
) -> List[DedupedStory]:
    """Deduplicate a single batch of stories."""
    # Provide only what the model needs
    payload = []
    for s in batch:
        payload.append({
            "id": s.id,
            "actor": s.actor,
            "title": s.title,
            "link": s.link,
            "feed_name": s.feed_name,
            "published": s.published,
            "why_relevant": s.why_relevant,
            "ttps": s.ttps,
            "hunting_guidance": s.hunting_guidance,
        })

    prompt = f"""
You are deduplicating cybersecurity news validated for threat hunting.

Goal:
- Merge articles that describe the SAME campaign / incident / technique write-up.
- Keep SEPARATE clusters for DIFFERENT threat actors, campaigns, or techniques.
- Each validated story MUST appear in exactly ONE cluster.
- Prefer keeping multiple sources as citations, but produce ONE consolidated cluster per real-world item.
- Preserve and merge TTPs and hunting guidance (remove duplicates, keep concise).

CRITICAL RULES:
1. Every story in the input MUST be included in at least one output cluster.
2. Do NOT drop or skip any stories from the output.
3. If stories are about unrelated campaigns or different actors, create separate clusters.
4. Stories about the same actor but different campaigns should be in separate clusters.

Input contains {len(batch)} validated stories that must all appear in your output:
{json.dumps(payload, ensure_ascii=False)[:MAX_DEDUP_PAYLOAD_CHARS]}
""".strip()

    # Apply rate limiting if configured
    limiter = get_rate_limiter()
    if limiter:
        limiter.acquire()

    resp = client.chat.completions.create(
        model=model,
        messages=[
            {"role": "system", "content": "You are a cybersecurity threat intelligence deduplication specialist."},
            {"role": "user", "content": prompt}
        ],
        max_tokens=max_output_tokens,
        timeout=120,  # 2 minute timeout to prevent hanging
        response_format={
            "type": "json_schema",
            "json_schema": {
                "name": "dedup_clusters",
                "schema": schema,
                "strict": True,
            }
        },
    )
    content = resp.choices[0].message.content
    if content is None:
        raise ValueError("OpenAI returned empty response content")
    data = json.loads(content)

    out: List[DedupedStory] = []
    for c in data["clusters"]:
        out.append(DedupedStory(
            cluster_title=c["cluster_title"],
            actor=c["actor"],
            campaign_summary=c["campaign_summary"],
            ttps=list(c["ttps"] or []),
            hunting_guidance=list(c["hunting_guidance"] or []),
            sources=list(c["sources"] or []),
            confidence=float(c["confidence"]),
        ))
    
    return out


def openai_dedup_stories(
    client: OpenAI,
    model: str,
    max_output_tokens: int,
    validated: List[ValidatedStory],
    logger: Optional[logging.Logger] = None,
) -> List[DedupedStory]:
    """
    Deduplicate overlapping coverage of the same campaign.
    
    Handles large inputs by batching to prevent prompt truncation.
    """
    schema = {
        "type": "object",
        "additionalProperties": False,
        "properties": {
            "clusters": {
                "type": "array",
                "items": {
                    "type": "object",
                    "additionalProperties": False,
                    "properties": {
                        "cluster_title": {"type": "string"},
                        "actor": {"type": ["string", "null"]},
                        "campaign_summary": {"type": "string"},
                        "ttps": {"type": "array", "items": {"type": "string"}, "maxItems": 16},
                        "hunting_guidance": {"type": "array", "items": {"type": "string"}, "maxItems": 16},
                        "sources": {
                            "type": "array",
                            "items": {
                                "type": "object",
                                "additionalProperties": False,
                                "properties": {
                                    "title": {"type": "string"},
                                    "link": {"type": "string"},
                                    "feed_name": {"type": "string"},
                                    "published": {"type": ["string", "null"]},
                                },
                                "required": ["title", "link", "feed_name", "published"],
                            },
                            "maxItems": 10,
                        },
                        "confidence": {"type": "number", "minimum": 0, "maximum": 1},
                    },
                    "required": ["cluster_title", "actor", "campaign_summary", "ttps", "hunting_guidance", "sources", "confidence"],
                },
            }
        },
        "required": ["clusters"],
    }

    try:
        # Check if batching is needed
        if len(validated) <= DEDUP_BATCH_SIZE:
            # Single batch - process directly
            out = _dedup_single_batch(client, model, max_output_tokens, validated, schema, logger)
        else:
            # Multiple batches needed
            if logger:
                batch_count = (len(validated) + DEDUP_BATCH_SIZE - 1) // DEDUP_BATCH_SIZE
                logger.info(f"Large input ({len(validated)} stories) - splitting into {batch_count} batches of up to {DEDUP_BATCH_SIZE}")
            
            out = []
            for i in range(0, len(validated), DEDUP_BATCH_SIZE):
                batch = validated[i:i + DEDUP_BATCH_SIZE]
                batch_num = i // DEDUP_BATCH_SIZE + 1
                if logger:
                    logger.info(f"Processing dedup batch {batch_num} ({len(batch)} stories)")
                
                batch_clusters = _dedup_single_batch(client, model, max_output_tokens, batch, schema, logger)
                out.extend(batch_clusters)
        
        # Validate we didn't lose stories during deduplication
        if out:
            source_count = sum(len(cluster.sources) for cluster in out)
            if source_count < len(validated):
                if logger:
                    logger.warning(
                        f"Deduplication returned fewer sources than input: "
                        f"Started with {len(validated)} validated stories, "
                        f"got {source_count} sources across {len(out)} clusters. "
                        f"Missing stories will be recovered in main()."
                    )
        
        return out
    
    except Exception as e:
        if logger:
            logger.error(f"Failed to deduplicate stories: {e}")
        return []


# ----------------------------
# RSS ingest + filtering
# ----------------------------

def should_drop_item(
    item: FeedItem,
    global_prefilter: Dict[str, Any],
    feed_rules: Dict[str, Any],
) -> bool:
    title = item.title or ""
    link = item.link or ""

    # Global rules
    if starts_with_any(title, global_prefilter.get("drop_title_prefixes", []) or []):
        return True
    if contains_any(title, global_prefilter.get("drop_title_contains", []) or []):
        return True

    # Feed-specific rules
    if starts_with_any(title, feed_rules.get("drop_if_title_starts_with", []) or []):
        return True
    if contains_any(title, feed_rules.get("drop_if_title_contains", []) or []):
        return True
    if contains_any(link, feed_rules.get("drop_if_link_contains", []) or []):
        return True

    return False


@retry(
    stop=stop_after_attempt(3),
    wait=wait_exponential(min=1, max=10),
    retry=retry_if_exception_type(requests.exceptions.RequestException)
)
def load_feed_items(
    feed_name: str, 
    url: str,
    logger: Optional[logging.Logger] = None,
    headers_extra: Optional[Dict[str, str]] = None,
    feed_cfg: Optional[Dict[str, Any]] = None
) -> List[FeedItem]:
    """Load feed items with retry logic."""
    headers = {
        "User-Agent": get_user_agent()
    }
    if headers_extra:
        headers.update(headers_extra)
    try:
        # SSL certificate verification enabled by default (verify=True)
        r = requests.get(url, headers=headers, timeout=25)
        r.raise_for_status()

        feed_type = (feed_cfg or {}).get("feed_type", "rss").lower()
        if feed_type == "json":
            data = r.json()
            items_path = (feed_cfg or {}).get("json_items_path", "items")
            items_raw = get_by_path(data, items_path) or []
            if not isinstance(items_raw, list):
                if logger:
                    logger.error(f"JSON items path did not resolve to list: {feed_name}")
                return []

            title_path = (feed_cfg or {}).get("json_title_path", "title")
            link_path = (feed_cfg or {}).get("json_link_path", "link")
            summary_path = (feed_cfg or {}).get("json_summary_path", "summary")
            published_path = (feed_cfg or {}).get("json_published_path", "published")

            items: List[FeedItem] = []
            for e in items_raw:
                title = get_by_path(e, title_path) or ""
                link = get_by_path(e, link_path) or ""
                summary = get_by_path(e, summary_path) or ""
                published = parse_dt_maybe(get_by_path(e, published_path))

                items.append(FeedItem(
                    feed_name=feed_name,
                    title=str(title or ""),
                    link=str(link or ""),
                    published=published,
                    summary=str(summary or ""),
                    full_text_included=True,  # JSON feeds have full text in summary
                ))

            if logger:
                logger.info(f"Loaded {len(items)} items from {feed_name}")
            return items

        parsed = feedparser.parse(r.content)
        items = []

        for e in parsed.entries or []:
            title = getattr(e, "title", "") or ""
            link = getattr(e, "link", "") or ""
            summary = getattr(e, "summary", "") or getattr(e, "description", "") or ""

            published = None
            for key in ("published", "updated", "pubDate", "date"):
                if hasattr(e, key):
                    published = parse_dt_maybe(getattr(e, key))
                    if published:
                        break
            if not published:
                for key in ("published_parsed", "updated_parsed"):
                    if hasattr(e, key):
                        published = parse_dt_maybe(getattr(e, key))
                        if published:
                            break

            items.append(FeedItem(
                feed_name=feed_name,
                title=title,
                link=link,
                published=published,
                summary=summary,
            ))

        if logger:
            logger.info(f"Loaded {len(items)} items from {feed_name}")
        return items
    
    except requests.exceptions.RequestException as e:
        if logger:
            logger.error(f"Failed to fetch feed {feed_name}: {e}")
        raise
    except Exception as e:
        if logger:
            logger.error(f"Unexpected error parsing feed {feed_name}: {e}")
        return []


def within_window(published: Optional[dt.datetime], window_hours: int, now: dt.datetime) -> bool:
    if not published:
        return True
    return published >= (now - dt.timedelta(hours=window_hours))


def actor_mentioned(item: FeedItem, article_text: str, actors: List[str]) -> Optional[str]:
    blob = " ".join([
        item.title or "",
        strip_html(item.summary or ""),
        article_text or "",
    ]).lower()

    for a in actors:
        if a.lower() in blob:
            return a
    return None


# ----------------------------
# Concurrent Processing
# ----------------------------

def process_item(
    item: FeedItem,
    threat_actors: List[str],
    must_also: List[str],
    client: OpenAI,
    model: str,
    max_output_tokens: int,
    logger: Optional[logging.Logger],
    use_cache: bool = True,
    headers_extra: Optional[Dict[str, str]] = None
) -> Optional[ValidatedStory]:
    """Process a single item (fetch text, validate with OpenAI)."""
    try:
        # Fetch article text (with caching) or use summary if already included
        if item.full_text_included:
            text = item.summary  # JSON feeds have full text in summary
            if logger:
                logger.debug(f"Using embedded text for: {item.feed_name} | {item.title}")
        elif use_cache:
            text = fetch_article_text_cached(item.link, logger=logger, headers_extra=headers_extra)
        else:
            text = fetch_article_text(item.link, logger=logger, headers_extra=headers_extra)
        
        if not text:
            if logger:
                logger.debug(f"Empty extracted text: {item.feed_name} | {item.title} | {item.link}")
            return None
        
        # Check actor mention
        actor = actor_mentioned(item, text, threat_actors)
        if not actor:
            if logger:
                logger.debug(f"No actor hit: {item.feed_name} | {item.title}")
            return None
        
        # Check must_also keywords if configured
        if must_also:
            blob = " ".join([item.title, strip_html(item.summary), text]).lower()
            if not any(k.lower() in blob for k in must_also):
                if logger:
                    logger.debug(f"Missing required keywords: {item.title}")
                return None
        
        # OpenAI validation
        story = openai_validate_story(
            client=client,
            model=model,
            max_output_tokens=max_output_tokens,
            threat_actors=threat_actors,
            item=item,
            article_text=text,
            logger=logger,
        )
        
        if story and story.is_substantive:
            if logger:
                logger.info(f"Validated: {item.title} (Actor: {story.actor})")
            return story
        
        return None
    
    except Exception as e:
        if logger:
            logger.error(f"Error processing item {item.title}: {e}")
        return None


def process_candidates_concurrent(
    candidate_items: List[FeedItem],
    threat_actors: List[str],
    must_also: List[str],
    client: OpenAI,
    model: str,
    max_output_tokens: int,
    logger: logging.Logger,
    max_workers: int = 5,
    use_cache: bool = True,
    feed_headers_by_name: Optional[Dict[str, Dict[str, str]]] = None,
) -> Tuple[List[ValidatedStory], int]:
    """Process candidates concurrently with progress tracking.
    
    Returns:
        Tuple of (validated stories list, validation failure count)
    """
    validated: List[ValidatedStory] = []
    failure_count = 0
    
    logger.info(f"Processing {len(candidate_items)} candidate items with {max_workers} workers")
    
    with ThreadPoolExecutor(max_workers=max_workers) as executor:
        # Submit all tasks
        future_to_item = {
            executor.submit(
                process_item,
                item,
                threat_actors,
                must_also,
                client,
                model,
                max_output_tokens,
                logger,
                use_cache,
                (feed_headers_by_name or {}).get(item.feed_name)
            ): item
            for item in candidate_items
        }
        
        # Process results with progress bar
        with tqdm(total=len(candidate_items), desc="Validating articles") as pbar:
            for future in as_completed(future_to_item):
                try:
                    story = future.result()
                    if story:
                        validated.append(story)
                    else:
                        failure_count += 1
                except Exception as e:
                    item = future_to_item[future]
                    logger.error(f"Error processing {item.title}: {e}")
                    failure_count += 1
                finally:
                    pbar.update(1)
    
    if failure_count > 0:
        logger.warning(f"Validation failures: {failure_count}/{len(candidate_items)} items failed to validate")
    
    return validated, failure_count


# ----------------------------
# Output formatting
# ----------------------------

def render_markdown(org: str, day: str, clusters: List[DedupedStory]) -> str:
    lines = []
    lines.append(f"# Daily Threat Intel Findings — {day}")
    lines.append("")
    lines.append(f"Org: **{org}**")
    lines.append("Human review recommended before sharing to threat hunting.")
    lines.append("")
    if not clusters:
        lines.append("_No substantive threat-actor articles found in the last window._")
        return "\n".join(lines)

    for i, c in enumerate(clusters, 1):
        # Add warning indicator for low confidence
        warning_flag = " ⚠️" if c.confidence < 0.7 else ""
        lines.append(f"## {i}. {c.cluster_title}{warning_flag}")
        lines.append("")
        
        # Format confidence with warning if low
        confidence_display = f"{c.confidence:.2f}"
        if c.confidence < 0.7:
            confidence_display = f"**{confidence_display} ⚠️ LOW - Requires manual review**"
        lines.append(f"- **Actor:** {c.actor or 'Unspecified'}")
        lines.append(f"- **Confidence:** {confidence_display}")
        lines.append("")
        lines.append("**Campaign summary**")
        lines.append("")
        lines.append(c.campaign_summary.strip())
        lines.append("")
        if c.ttps:
            lines.append("**TTPs (high level)**")
            for t in c.ttps:
                lines.append(f"- {t}")
            lines.append("")
        if c.hunting_guidance:
            lines.append("**Hunting guidance**")
            for h in c.hunting_guidance:
                lines.append(f"- {h}")
            lines.append("")
        lines.append("**Sources**")
        for s in c.sources:
            pub = s.get("published") or ""
            # Handle case where "None" is returned as string instead of null
            if pub in ("None", "null"):
                pub = ""
            lines.append(f"- [{s['title']}]({s['link']}) — {s['feed_name']}" + (f" ({pub})" if pub else ""))
        lines.append("")

    return "\n".join(lines).strip() + "\n"


def render_html_from_markdown(md: str) -> str:
    # Minimal "nice email" HTML without extra deps
    safe = html.escape(md)
    safe = safe.replace("\n\n", "</p><p>").replace("\n", "<br/>")
    return f"""<!doctype html>
<html>
<head>
 <meta charset="utf-8"/>
 <title>Daily Threat Intel Findings</title>
</head>
<body style="font-family: Arial, sans-serif; line-height: 1.4;">
 <p>{safe}</p>
</body>
</html>
"""


def generate_stix_bundle(
    clusters: List[DedupedStory],
    generated_at: str,
    org: str,
    logger: Optional[logging.Logger] = None,
) -> Optional[str]:
    """
    Convert threat intel clusters to STIX 2.1 bundle.
    
    Creates the following STIX objects:
    - ThreatActor for each unique actor
    - AttackPattern for each TTP
    - Report for each cluster
    - Relationship objects linking actors to TTPs
    
    Returns serialized STIX bundle JSON, or None if stix2 is not available.
    """
    if not STIX_AVAILABLE:
        if logger:
            logger.warning("stix2 library not installed. Skipping STIX output. Install with: pip install stix2")
        return None
    
    if not clusters:
        if logger:
            logger.info("No clusters to convert to STIX format")
        return None
    
    stix_objects = []
    actor_cache = {}  # Cache actors to avoid duplicates
    ttp_cache = {}    # Cache TTPs to avoid duplicates
    
    # Namespace for deterministic UUIDs (using org name for consistency)
    namespace = uuid.uuid5(uuid.NAMESPACE_DNS, f"threat-intel.{org.lower().replace(' ', '-')}")
    
    for cluster in clusters:
        cluster_refs = []  # Track objects for this cluster's report
        
        # Create or retrieve ThreatActor
        actor_name = cluster.actor or "Unknown"
        if actor_name not in actor_cache:
            actor_uuid = uuid.uuid5(namespace, f"threat-actor-{actor_name}")
            
            # Build external references from sources
            ext_refs = []
            for src in cluster.sources:
                ext_refs.append(ExternalReference(
                    source_name=src.get("feed_name", "Unknown"),
                    url=src.get("link", ""),
                    description=src.get("title", "")
                ))
            
            threat_actor = ThreatActor(
                id=f"threat-actor--{actor_uuid}",
                name=actor_name,
                confidence=int(cluster.confidence * 100),
                description=f"Threat actor identified in automated threat intelligence gathering.",
                external_references=ext_refs if ext_refs else None,
                allow_custom=True
            )
            actor_cache[actor_name] = threat_actor
            stix_objects.append(threat_actor)
        
        actor_obj = actor_cache[actor_name]
        cluster_refs.append(actor_obj.id)
        
        # Create AttackPatterns for each TTP
        for ttp in cluster.ttps:
            if ttp not in ttp_cache:
                ttp_uuid = uuid.uuid5(namespace, f"attack-pattern-{ttp}")
                
                # Truncate name if too long (STIX best practice)
                ttp_name = ttp[:250] if len(ttp) > 250 else ttp
                
                attack_pattern = AttackPattern(
                    id=f"attack-pattern--{ttp_uuid}",
                    name=ttp_name,
                    description=ttp,
                    allow_custom=True
                )
                ttp_cache[ttp] = attack_pattern
                stix_objects.append(attack_pattern)
            
            ttp_obj = ttp_cache[ttp]
            cluster_refs.append(ttp_obj.id)
            
            # Create relationship: actor "uses" attack-pattern
            rel_uuid = uuid.uuid5(namespace, f"relationship-{actor_obj.id}-uses-{ttp_obj.id}")
            relationship = Relationship(
                id=f"relationship--{rel_uuid}",
                source_ref=actor_obj.id,
                relationship_type="uses",
                target_ref=ttp_obj.id,
                description=f"{actor_name} uses this technique",
                allow_custom=True
            )
            stix_objects.append(relationship)
            cluster_refs.append(relationship.id)
        
        # Create Report for the cluster (UUID based on content for dedup in MISP/OpenCTI)
        source_links = sorted([s.get("link", "") for s in cluster.sources])
        content_hash = hashlib.sha256(
            f"{cluster.cluster_title}|{cluster.actor}|{'|'.join(source_links)}".encode()
        ).hexdigest()[:16]
        report_uuid = uuid.uuid5(namespace, f"report-{content_hash}")
        
        # Build external references for the report
        report_ext_refs = []
        for src in cluster.sources:
            report_ext_refs.append(ExternalReference(
                source_name=src.get("feed_name", "Unknown"),
                url=src.get("link", ""),
                description=src.get("title", "")
            ))
        
        # Parse the generated_at timestamp
        try:
            published_dt = dt.datetime.fromisoformat(generated_at.replace('Z', '+00:00'))
        except (ValueError, AttributeError):
            published_dt = dt.datetime.now(dt.timezone.utc)
        
        report = Report(
            id=f"report--{report_uuid}",
            name=cluster.cluster_title,
            description=cluster.campaign_summary,
            published=published_dt,
            object_refs=cluster_refs,
            external_references=report_ext_refs if report_ext_refs else None,
            confidence=int(cluster.confidence * 100),
            allow_custom=True
        )
        stix_objects.append(report)
    
    # Create and serialize the bundle
    bundle = Bundle(objects=stix_objects, allow_custom=True)
    
    if logger:
        logger.info(f"Generated STIX bundle with {len(stix_objects)} objects "
                   f"({len(actor_cache)} actors, {len(ttp_cache)} attack patterns, "
                   f"{len(clusters)} reports)")
    
    return bundle.serialize(pretty=True)  # type: ignore[no-any-return]


def generate_summary_stats(
    candidate_items: List[FeedItem],
    validated: List[ValidatedStory],
    clusters: List[DedupedStory],
    processing_time: float,
    validation_failures: int = 0,
) -> Dict[str, Any]:
    """Generate processing statistics."""
    total_attempted = len(candidate_items)
    return {
        "total_items_fetched": total_attempted,
        "items_validated": len(validated),
        "validation_failures": validation_failures,
        "validation_success_rate": round((len(validated) / total_attempted * 100), 1) if total_attempted > 0 else 0,
        "substantive_stories": len([v for v in validated if v.is_substantive]),
        "final_clusters": len(clusters),
        "actors_found": list(set(c.actor for c in clusters if c.actor)),
        "feeds_processed": len(set(item.feed_name for item in candidate_items)),
        "processing_time_seconds": round(processing_time, 2),
    }


# ----------------------------
# Helper Functions
# ----------------------------

def create_individual_cluster(story: ValidatedStory) -> DedupedStory:
    """Create a cluster from a single validated story."""
    return DedupedStory(
        cluster_title=story.title,
        actor=story.actor,
        campaign_summary=story.why_relevant or "Individual story requiring review.",
        ttps=story.ttps,
        hunting_guidance=story.hunting_guidance,
        sources=[{
            "title": story.title,
            "link": story.link,
            "feed_name": story.feed_name,
            "published": story.published or "",
        }],
        confidence=story.confidence,
    )


# ----------------------------
# Main
# ----------------------------

def main() -> int:
    ap = argparse.ArgumentParser(
        description="Enhanced Threat Hunting Script with concurrent processing and caching"
    )
    ap.add_argument(
        "--config",
        default="config.yaml",
        help="Path to config.yaml (default: ./config.yaml)"
    )
    ap.add_argument(
        "--verbose", "-v",
        action="store_true",
        help="Verbose logging"
    )
    ap.add_argument(
        "--dry-run",
        action="store_true",
        help="Run without calling OpenAI (for testing)"
    )
    ap.add_argument(
        "--max-items",
        type=int,
        help="Limit number of items to process (for testing)"
    )
    ap.add_argument(
        "--max-workers",
        type=int,
        default=5,
        help="Number of concurrent workers (default: 5)"
    )
    ap.add_argument(
        "--no-cache",
        action="store_true",
        help="Disable article caching"
    )
    ap.add_argument(
        "--flag-low-confidence",
        type=float,
        default=0.7,
        help="Flag stories below this confidence score for review (default: 0.7)"
    )
    ap.add_argument(
        "--rate-limit",
        type=int,
        default=None,
        help="OpenAI API requests per minute (default: from config or 60)"
    )
    ap.add_argument(
        "--resume",
        action="store_true",
        help="Resume from last checkpoint if available"
    )
    ap.add_argument(
        "--checkpoint-dir",
        type=str,
        default=".checkpoints",
        help="Directory for checkpoint files (default: .checkpoints)"
    )

    args = ap.parse_args()
    start_time = time.time()

    # Load configuration
    try:
        cfg = load_config(args.config)
    except Exception as e:
        print(f"Error loading config: {e}", file=sys.stderr)
        return 2

    # Validate configuration
    errors, warnings = validate_config(cfg)
    if warnings:
        print("Configuration warnings:", file=sys.stderr)
        for warn in warnings:
            print(f"  ⚠ {warn}", file=sys.stderr)
    if errors:
        print("Configuration errors:", file=sys.stderr)
        for err in errors:
            print(f"  ✗ {err}", file=sys.stderr)
        return 2

    # Extract config values
    org = cfg.get("project", {}).get("org_name", "Org")
    window_hours = int(cfg.get("window_hours", 24))
    threat_actors = list(cfg.get("threat_actors", []) or [])
    feeds = list(cfg.get("feeds", []) or [])
    global_prefilter = cfg.get("prefilter", {}) or {}
    must_also = list(cfg.get("must_also_contain_any", []) or [])

    out_dir = cfg.get("output", {}).get("out_dir", "./out")
    prefix = cfg.get("output", {}).get("file_prefix", "daily_threat_intel")

    model = cfg.get("openai", {}).get("model", "gpt-4.1-mini")
    max_output_tokens = int(cfg.get("openai", {}).get("max_output_tokens", 5000))
    
    # Initialize rate limiter
    rate_limit = args.rate_limit or cfg.get("openai", {}).get("requests_per_minute", DEFAULT_REQUESTS_PER_MINUTE)
    set_rate_limiter(rate_limit)
    
    # Configure user agent
    user_agent = cfg.get("http", {}).get("user_agent", DEFAULT_USER_AGENT)
    set_user_agent(user_agent)
    
    # Initialize cache manager (unless disabled)
    if not args.no_cache:
        cache_config = cfg.get("cache", {})
        cache_dir = cache_config.get("directory", ".cache")
        cache_max_size_mb = cache_config.get("max_size_mb", 500)
        cache_max_age_hours = cache_config.get("max_age_hours", 24)
        cache_max_entries = cache_config.get("max_entries", 10000)
        set_cache_manager(cache_dir, cache_max_size_mb, cache_max_age_hours, cache_max_entries)

    # Setup logging
    now = utcnow()
    day = now.date().isoformat()
    ensure_dir(out_dir)
    logger = setup_logging(out_dir, day, args.verbose)

    logger.info("=" * 60)
    logger.info("Threat Hunting Script v2 - Starting")
    logger.info("=" * 60)
    logger.info(f"Organization: {org}")
    logger.info(f"Window: {window_hours} hours")
    logger.info(f"Threat actors: {len(threat_actors)}")
    logger.info(f"Feeds: {len(feeds)}")
    logger.info(f"Concurrent workers: {args.max_workers}")
    logger.info(f"Cache enabled: {not args.no_cache}")
    logger.info(f"Low confidence threshold: {args.flag_low_confidence}")
    logger.info(f"API rate limit: {rate_limit} requests/minute")

    # Check API key
    if not args.dry_run:
        api_key = os.getenv("OPENAI_API_KEY")
        if not api_key:
            logger.error("Missing OPENAI_API_KEY env var")
            return 2
        client = OpenAI()
    else:
        logger.info("DRY RUN MODE - OpenAI calls disabled")
        client = None

    # 1) Pull & prefilter feed items within window
    logger.info("Fetching feeds...")
    candidate_items: List[FeedItem] = []
    feed_headers_by_name: Dict[str, Dict[str, str]] = {}
    
    for f in tqdm(feeds, desc="Loading feeds"):
        name = f.get("name", f.get("url", "feed"))
        url = f["url"]
        
        try:
            headers_extra: Dict[str, str] = {}
            auth_header = f.get("auth_header")
            auth_env_var = f.get("auth_env_var")
            auth_scheme = f.get("auth_scheme")
            if auth_header and auth_env_var:
                key = os.getenv(auth_env_var)
                if key:
                    headers_extra[auth_header] = (
                        f"{auth_scheme} {key}".strip() if auth_scheme else key
                    )
                else:
                    logger.error(f"Missing {auth_env_var} for feed {name}")

            feed_headers_by_name[name] = headers_extra
            feed_items = load_feed_items(name, url, logger, headers_extra, f)

            for item in feed_items:
                if not within_window(item.published, window_hours, now):
                    continue
                if should_drop_item(item, global_prefilter, f):
                    continue
                candidate_items.append(item)
        except Exception as e:
            logger.error(f"Failed to load feed {name}: {e}")
            continue

    logger.info(f"Found {len(candidate_items)} candidate items after filtering")
    
    # Log breakdown by feed
    if candidate_items:
        feed_counts = Counter(item.feed_name for item in candidate_items)
        logger.info("Candidate breakdown by feed:")
        for feed_name, count in feed_counts.most_common():
            logger.info(f"  - {feed_name}: {count} items")

    # Apply max items limit if specified
    if args.max_items:
        candidate_items = candidate_items[:args.max_items]
        logger.info(f"Limited to {len(candidate_items)} items for testing")

    validation_failures = 0  # Track failed validations
    
    if not candidate_items:
        logger.warning("No candidate items found")
        validated: List[ValidatedStory] = []
        clusters: List[DedupedStory] = []
    elif args.dry_run:
        logger.info("Skipping validation (dry run)")
        validated = []
        clusters = []
    else:
        # 2) Process candidates concurrently
        if client is None:
            raise ValueError("Client not initialized - cannot process candidates")
        
        validated, validation_failures = process_candidates_concurrent(
            candidate_items=candidate_items,
            threat_actors=threat_actors,
            must_also=must_also,
            client=client,
            model=model,
            max_output_tokens=max_output_tokens,
            logger=logger,
            max_workers=args.max_workers,
            use_cache=not args.no_cache,
            feed_headers_by_name=feed_headers_by_name,
        )

        logger.info(f"Validated {len(validated)} substantive stories")

        # Flag low confidence stories for review
        low_confidence_count = 0
        for story in validated:
            if story.confidence < args.flag_low_confidence:
                low_confidence_count += 1
                warning_msg = f"⚠️ Low confidence ({story.confidence:.2f}) - Requires manual review"
                story.notes = warning_msg if not story.notes else f"{story.notes}. {warning_msg}"
                logger.warning(f"Low confidence story: {story.title} ({story.confidence:.2f})")
        
        if low_confidence_count > 0:
            logger.info(f"Flagged {low_confidence_count} stories with confidence below {args.flag_low_confidence}")

        # 3) Dedup clusters
        clusters = []
        if validated:
            # Skip dedup if we only have 1-2 stories (unlikely to be duplicates)
            if len(validated) <= 2:
                logger.info(f"Only {len(validated)} stories - creating individual clusters without deduplication")
                clusters = [
                    DedupedStory(
                        cluster_title=story.title,
                        actor=story.actor,
                        campaign_summary=story.why_relevant or "Individual story - no deduplication needed",
                        ttps=story.ttps,
                        hunting_guidance=story.hunting_guidance,
                        sources=[{
                            "title": story.title,
                            "link": story.link,
                            "feed_name": story.feed_name,
                            "published": story.published or ""
                        }],
                        confidence=story.confidence
                    )
                    for story in validated
                ]
            else:
                logger.info("Deduplicating stories...")
                if client is None:
                    raise ValueError("Client not initialized - cannot deduplicate stories")
                
                clusters = openai_dedup_stories(
                    client=client,
                    model=model,
                    max_output_tokens=max_output_tokens,
                    validated=validated,
                    logger=logger,
                )
                logger.info(f"Created {len(clusters)} deduplicated clusters")
                
                # Validate we didn't lose any stories
                clustered_ids = set()
                for cluster in clusters:
                    for source in cluster.sources:
                        # Match by link
                        matching = [v for v in validated if v.link == source['link']]
                        if matching:
                            clustered_ids.add(matching[0].id)
                
                # Find missing stories
                missing_stories = [v for v in validated if v.id not in clustered_ids]
                
                if missing_stories:
                    logger.warning(f"Found {len(missing_stories)} stories missing from clusters after deduplication")
                    # Create individual clusters for missing stories
                    for story in missing_stories:
                        logger.info(f"Creating individual cluster for missing story: {story.title}")
                        clusters.append(create_individual_cluster(story))
                    logger.info(f"Total clusters after recovery: {len(clusters)}")

    # 4) Generate statistics
    processing_time = time.time() - start_time
    stats = generate_summary_stats(candidate_items, validated, clusters, processing_time, validation_failures)

    logger.info("=" * 60)
    logger.info("Processing Summary:")
    logger.info(f"  Total items: {stats['total_items_fetched']}")
    logger.info(f"  Validated stories: {stats['items_validated']}")
    if stats['validation_failures'] > 0:
        logger.info(f"  Validation failures: {stats['validation_failures']} ({stats['validation_success_rate']}% success rate)")
    logger.info(f"  Final clusters: {stats['final_clusters']}")
    logger.info(f"  Actors found: {', '.join(stats['actors_found']) if stats['actors_found'] else 'None'}")
    logger.info(f"  Processing time: {stats['processing_time_seconds']}s")
    logger.info("=" * 60)

    # 5) Output files for analyst review
    md = render_markdown(org=org, day=day, clusters=clusters)
    html_doc = render_html_from_markdown(md)

    md_path = os.path.join(out_dir, f"{prefix}_{day}.md")
    html_path = os.path.join(out_dir, f"{prefix}_{day}.html")
    json_path = os.path.join(out_dir, f"{prefix}_{day}.json")
    stix_path = os.path.join(out_dir, f"{prefix}_{day}.stix.json")

    with open(md_path, "w", encoding="utf-8") as f:
        f.write(md)
    with open(html_path, "w", encoding="utf-8") as f:
        f.write(html_doc)
    with open(json_path, "w", encoding="utf-8") as f:
        json.dump(
            {
                "generated_at": now.isoformat(),
                "window_hours": window_hours,
                "validated_count": len(validated),
                "cluster_count": len(clusters),
                "clusters": [dataclasses.asdict(c) for c in clusters],
                "validated_stories_raw": [dataclasses.asdict(v) for v in validated],
                "stats": stats,
            },
            f,
            indent=2,
            ensure_ascii=False,
        )
    
    # Generate STIX 2.1 bundle
    stix_bundle = generate_stix_bundle(
        clusters=clusters,
        generated_at=now.isoformat(),
        org=org,
        logger=logger,
    )
    if stix_bundle:
        with open(stix_path, "w", encoding="utf-8") as f:
            f.write(stix_bundle)

    logger.info(f"Output files written:")
    logger.info(f"  - {md_path}")
    logger.info(f"  - {html_path}")
    logger.info(f"  - {json_path}")
    if stix_bundle:
        logger.info(f"  - {stix_path}")
    
    # Log cache statistics
    cache_mgr = get_cache_manager()
    if cache_mgr:
        cache_stats = cache_mgr.get_stats()
        logger.info(f"Cache stats: {cache_stats['entries']} entries, "
                   f"{cache_stats['size_mb']} MB, "
                   f"oldest: {cache_stats['oldest_age_hours']:.1f}h")
    
    logger.info("Complete!")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())

