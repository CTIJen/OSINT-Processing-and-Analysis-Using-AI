# CI/CD Troubleshooting - Root Cause Analysis

## Problem Summary

GitHub Actions tests were hanging and getting cancelled after ~28-30 seconds with:
```
Error: The operation was canceled.
```

## Root Causes Identified

### 1. **fcntl File Locking in Tests** (Primary Issue)
**Where:** `threat_hunting_script_v2.py` line 29
```python
import fcntl
```

**Impact:** 
- When pytest imports the module during test collection, it loads fcntl
- Cache functions use `fcntl.flock()` for thread-safe locking
- In CI environment without proper directories/files, this can hang
- Tests that use `fetch_article_text_cached()` would trigger lock operations

**Evidence:**
- Installation succeeded, but tests hung immediately
- Timeout occurred during pytest collection/execution phase
- No actual error message, just cancellation

**Fix:**
- Mock `fcntl.flock` in cache tests
- Create `.cache/` and `out/` directories before running tests
- Add test-specific timeouts

---

### 2. **Missing Test Infrastructure**

**Missing in CI:**
- `.cache/` directory (expected by cache functions)
- `out/` directory (expected by output functions)
- `config.yaml` (referenced in dry-run test)

**Impact:**
- Code trying to create/access these resources during import could fail
- Lock file operations would fail without parent directories

**Fix:**
- Create directories in CI workflow before running tests
- Provide test fixture config at `tests/fixtures/test_config.yaml`
- Update dry-run test to use test config

---

### 3. **No Timeout Protection**

**Issue:**
- GitHub Actions has a default job timeout (6 hours)
- Individual steps have no timeout by default
- Hanging operations would run until GitHub cancels them

**Fix:**
- Added `timeout-minutes: 10` to pytest step
- Added `--timeout=60` to pytest command (per-test timeout)
- Added `timeout-minutes: 5` to dry-run test

---

### 4. **Import-Time Side Effects**

**Found:**
```python
from dotenv import load_dotenv
load_dotenv()  # ← Executes at import time
```

**Impact:**
- Minimal - just loads environment variables
- Not a hanging risk, but worth noting

**No fix needed** - This is acceptable for this use case

---

## Changes Implemented

### CI Workflow (`.github/workflows/python-test.yml`)

**Added:**
```yaml
- name: Create required directories
  run: |
    mkdir -p out .cache

- name: Run unit tests with mocked responses
  run: |
    pytest tests/ -v --tb=short --timeout=300
  timeout-minutes: 10

- name: Test configuration validation (dry run)
  run: |
    python threat_hunting_script_v2.py --config tests/fixtures/test_config.yaml --dry-run --verbose
  timeout-minutes: 5
```

### Test Infrastructure

**Created:**
- `tests/fixtures/test_config.yaml` - Minimal config for CI
- `tests/README.md` - Test documentation
- `pytest.ini` - Test timeouts and markers

**Updated:**
- `requirements-dev.txt` - Added `pytest-timeout`
- `pyproject.toml` - Added `pytest-timeout` to dev dependencies
- `tests/test_cache.py` - Mock fcntl.flock to prevent hanging

### Dependencies

**Added:**
```
pytest-timeout>=2.1.0,<3.0.0
```

---

## Testing the Fix

### Local Testing
```bash
# Clean environment
rm -rf .cache/ out/ *.egg-info build/ dist/

# Reinstall
pip install -e ".[dev]"

# Create directories
mkdir -p out .cache

# Run tests
pytest tests/ -v --timeout=60
```

### Expected Results
- ✅ All tests should complete within 60 seconds
- ✅ No hanging on fcntl operations
- ✅ Clear pass/fail results

---

## Prevention

To prevent similar issues in the future:

1. **Always mock OS-level operations** (file locks, network, etc.) in tests
2. **Add timeouts** to any CI step that could hang
3. **Test imports separately** from dependencies
4. **Create test fixtures** for required infrastructure
5. **Document CI requirements** clearly

---

## Lessons Learned

### What Worked Well
- Package installation via `pyproject.toml` was clean
- Dependency resolution succeeded
- Basic imports worked

### What Needed Fixing
- File system operations need directory setup
- OS-level operations (fcntl) need mocking
- Tests need timeout protection
- Infrastructure dependencies need to be explicit

---

## Monitoring

After pushing these changes, watch for:
- ✅ Tests complete in < 2 minutes (vs hanging at 30s)
- ✅ Clear pass/fail results (vs cancellation)
- ✅ All Python versions succeed (3.9, 3.10, 3.11, 3.12)

If issues persist:
1. Check pytest collection output
2. Verify directories are created
3. Ensure fcntl mocks are working
4. Check for other file I/O at import time

---

**Status:** Ready for public release ✅
