# Test Suite for Threat Hunting Script v2

## Running Tests

### Run all tests
```bash
pytest tests/ -v
```

### Run specific test file
```bash
pytest tests/test_config.py -v
```

### Run with coverage
```bash
pytest tests/ --cov=threat_hunting_script_v2 --cov-report=html
```

### Run without slow tests
```bash
pytest tests/ -v -m "not slow"
```

## Test Structure

```
tests/
├── conftest.py           # Shared fixtures and test configuration
├── fixtures/             # Test data and configurations
│   └── test_config.yaml  # Minimal config for CI/CD testing
├── test_cache.py         # Cache functionality tests
├── test_config.py        # Configuration validation tests
├── test_validate_story.py # Story validation tests
└── test_dedup_stories.py # Deduplication logic tests
```

## Fixtures

The test suite includes several fixtures defined in `conftest.py`:

- `mock_openai_client` - Mocked OpenAI client for testing without API calls
- `sample_feed_item` - Example RSS feed item
- `sample_validated_story` - Example validated story
- `sample_config` - Valid configuration dictionary
- `empty_config` - Empty configuration for testing validation
- `invalid_config` - Invalid configuration for testing error handling

## Writing New Tests

When adding new tests:

1. Import using the try/except pattern for compatibility:
   ```python
   try:
       from threat_hunting_script_v2 import your_function
   except ImportError:
       import sys
       from pathlib import Path
       sys.path.insert(0, str(Path(__file__).parent.parent))
       from threat_hunting_script_v2 import your_function
   ```

2. Mock external dependencies (OpenAI API, file I/O, network requests)

3. Use descriptive test names: `test_function_does_what_when_condition`

4. Add markers for slow or integration tests:
   ```python
   @pytest.mark.slow
   def test_expensive_operation():
       ...
   ```

## CI/CD

Tests run automatically on:
- Push to main/master branches
- Pull requests to main/master branches
- Python versions: 3.9, 3.10, 3.11, 3.12

The CI environment:
- Has `OPENAI_API_KEY` set to a dummy value
- Uses the test config from `tests/fixtures/test_config.yaml`
- Creates `out/` and `.cache/` directories
- Has a 10-minute timeout on test execution
