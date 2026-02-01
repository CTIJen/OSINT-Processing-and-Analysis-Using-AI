# Threat Intelligence Package

This package provides a modular structure for the threat intelligence monitoring and analysis system.

## Structure

```
threat_intel/
├── __init__.py              # Package initialization, exports main classes
├── models.py                # Data models (FeedItem, ValidatedStory, etc.)
├── config.py               # Configuration loading and validation (TODO)
├── utils/                  # Utility modules
│   ├── __init__.py
│   ├── rate_limiter.py    # API rate limiting
│   ├── cache.py           # File-based caching with LRU eviction
│   └── http.py            # HTTP utilities (TODO)
├── processing/            # Processing pipeline modules
│   ├── __init__.py
│   ├── feeds.py          # Feed parsing and filtering (TODO)
│   ├── validation.py     # AI-based validation (TODO)
│   └── deduplication.py  # Story clustering (TODO)
└── output/               # Output generation
    ├── __init__.py
    ├── markdown.py       # Markdown reports (TODO)
    ├── html.py          # HTML reports (TODO)
    └── stix.py          # STIX 2.1 bundles (TODO)
```

## Usage

### As a Library

```python
from threat_intel import (
    FeedItem,
    ValidatedStory,
    DedupedStory,
    ProcessingContext,
    RateLimiter,
    CacheManager
)

# Create processing context
context = ProcessingContext.from_config(config, logger=my_logger)

# Use rate limiter
context.rate_limiter.acquire()
# ... make API call ...

# Use cache
cached_content = context.cache_manager.get(url, logger)
if cached_content is None:
    content = fetch_content(url)
    context.cache_manager.set(url, content, logger)
```

### Legacy Script

The original `threat_hunting_script_v2.py` remains as a backwards-compatible entry point that uses this modular package.

## Migration Guide

This modular structure enables:

1. **Better Testing**: Each module can be tested independently
2. **Easier Maintenance**: Clear separation of concerns
3. **Reusability**: Components can be used in other projects
4. **Type Safety**: Better IDE support and type checking
5. **Documentation**: Each module has focused documentation

## Future Work

- [ ] Migrate feed parsing logic to `processing/feeds.py`
- [ ] Migrate validation logic to `processing/validation.py`
- [ ] Migrate deduplication logic to `processing/deduplication.py`
- [ ] Migrate output generation to `output/` modules
- [ ] Add comprehensive tests for each module
- [ ] Add API documentation with Sphinx
