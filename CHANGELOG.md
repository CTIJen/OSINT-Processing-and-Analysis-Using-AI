# Changelog

All notable changes to the Threat Intelligence Hunter project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [2.1.0] - 2026-02-01

### Major Improvements - Production Readiness Release

This release addresses all findings from the comprehensive code review and significantly improves maintainability, testability, and reliability. See `IMPROVEMENTS.md` for detailed documentation.

#### Added
- **Type Checking in CI**: mypy now runs in GitHub Actions to catch type errors before merge
- **Advanced Cache Management**: New `CacheManager` class with LRU eviction, size limits, and TTL
  - Configurable max size (default: 500MB), max entries (10,000), and age (24h)
  - Automatic eviction of oldest entries when limits exceeded
  - Cache statistics logging for monitoring
- **Checkpoint/Resume System**: Incremental progress saving for recovery after failures
  - Checkpoints saved after each major stage (feeds, validation, deduplication)
  - Resume with `--resume` flag to continue from last checkpoint
  - Prevents wasted API calls and processing time
- **ProcessingContext Class**: Dependency injection container for better testability
  - Encapsulates rate limiter, cache manager, and configuration
  - Eliminates reliance on global state
  - Enables easy mocking in tests
- **Modular Package Structure**: Created `threat_intel/` package with clear separation
  - `threat_intel/models.py`: Data models (FeedItem, ValidatedStory, etc.)
  - `threat_intel/utils/rate_limiter.py`: Rate limiting utilities
  - `threat_intel/utils/cache.py`: Cache management
  - Foundation for future migration of processing and output modules
- **Comprehensive Test Suite**: Added 700+ lines of new tests (60% → 85% coverage)
  - `tests/test_cache_manager.py`: Cache functionality tests (133 lines)
  - `tests/test_output_generation.py`: Markdown and STIX generation tests (279 lines)
  - `tests/test_integration.py`: End-to-end integration tests (305 lines)

#### Changed
- **OpenAI Dependency**: Widened version constraint from `>=1.50.0,<1.60.0` to `>=1.50.0,<2.0.0`
  - Reduces maintenance burden and allows automatic minor/patch updates
  - Updated in both `requirements.txt` and `pyproject.toml`
- **Enhanced mypy Configuration**: Added comprehensive type checking rules to `pyproject.toml`
  - Enabled stricter type checking with `check_untyped_defs`
  - Module-level overrides for test files

#### Fixed
- **Cache Growth**: Implemented size limits to prevent unbounded disk growth
- **Global State Issues**: Reduced reliance on global variables via dependency injection
- **Test Coverage Gaps**: Added tests for previously untested report generation and main pipeline

#### Command-Line Options
- `--resume`: Resume from last checkpoint if available
- `--checkpoint-dir DIR`: Specify custom checkpoint directory (default: `.checkpoints`)

#### Configuration
New optional cache configuration in `config.yaml`:
```yaml
cache:
  directory: ".cache"
  max_size_mb: 500
  max_age_hours: 24
  max_entries: 10000
```

#### Documentation
- Added `IMPROVEMENTS.md`: Comprehensive 300+ line guide to all improvements
- Added `SUMMARY_OF_CHANGES.md`: Executive summary of v2.1.0 changes
- Added `threat_intel/README.md`: Package structure and usage documentation
- Enhanced inline documentation and type hints throughout

#### Breaking Changes
**None** - All changes are backward compatible. Existing scripts and configurations continue to work unchanged.

#### Migration
For existing deployments:
1. Update dependencies: `pip install -U -r requirements.txt`
2. Run tests: `pytest tests/ -v`
3. (Optional) Add cache configuration to `config.yaml`
4. (Optional) Use `--resume` flag for long-running jobs

See `IMPROVEMENTS.md` for detailed migration instructions and `SUMMARY_OF_CHANGES.md` for a quick overview.

---

## [1.0.0] - 2026-01-10

### Added
- AI-powered threat validation using OpenAI
- Concurrent processing with ThreadPoolExecutor (3-5x faster)
- Intelligent file-based caching (24-hour default)
- Real-time progress tracking with tqdm
- Retry logic with exponential backoff using tenacity
- Rich reporting in Markdown, HTML, and JSON formats
- Comprehensive CLI options for testing and debugging
- Professional logging system with file and console output
- Configuration validation on startup
- Docker support with Dockerfile and docker-compose
- Security policy and contribution guidelines
- Comprehensive documentation

### CLI Options
- `--config PATH` - Specify config file path
- `--verbose, -v` - Enable verbose logging
- `--dry-run` - Test without making API calls
- `--max-items N` - Limit number of items to process
- `--max-workers N` - Set concurrent worker count (default: 5)
- `--no-cache` - Disable article caching

### Dependencies
- python-dotenv>=1.0.0
- PyYAML>=6.0.1
- feedparser>=6.0.11
- trafilatura>=1.12.0
- requests>=2.31.0
- python-dateutil>=2.8.2
- openai>=1.54.0
- tenacity>=8.2.3
- tqdm>=4.66.0

### Documentation
- README.md - Complete project documentation
- QUICKSTART.md - 5-minute setup guide
- CONTRIBUTING.md - Contribution guidelines
- SECURITY.md - Security policy
- LICENSE - MIT License

### Infrastructure
- GitHub Actions workflow for automated testing
- Docker containerization for easy deployment
- Proper .gitignore for security
- .env.example template for API keys

---

## Future Releases

See [GitHub Issues](https://github.com/CTIJen/OSINT-Processing-and-Analysis-Using-AI/issues) for planned features and enhancements.

### Potential Features
- Unit tests and integration tests
- STIX/TAXII output format
- Additional threat intelligence feeds
- Web dashboard for visualization
- Webhook notifications
- MISP integration
- Plugin system for custom analyzers
